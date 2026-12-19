"""Small offline fallback for multilingual Whisper tiny/base CT2 v6 float checkpoints.

Uses a greedy decoder, no timestamps, and English or Hindi language prompts.
No model code is imported. Use faster-whisper when available for lower latency.
"""

from pathlib import Path
import json
import struct
import numpy as np


def read_weights(path: Path):
    with path.open("rb") as stream:

        def num(fmt="I"):
            return struct.unpack("<" + fmt, stream.read(struct.calcsize("<" + fmt)))[0]

        def label():
            return stream.read(num("H")).rstrip(b"\0").decode()

        if (num(), label(), num()) != (6, "WhisperSpec", 3):
            raise ValueError("Use faster-whisper for this format")
        weights = {}
        count = num()
        if count > 300 or path.stat().st_size > 330_000_000:
            raise ValueError("Only tiny or base is supported")
        for _ in range(count):
            key = label()
            shape = tuple(num() for _ in range(num("B")))
            dtype = {0: "<f4", 1: "i1", 2: "<i2", 3: "<i4", 4: "<f2"}[num("B")]
            size = num()
            if size > 160_000_000:
                raise ValueError("Unsupported tensor")
            weights[key] = (
                np.frombuffer(stream.read(size), dtype).reshape(shape).astype("f")
            )
        return weights


def mel(audio):
    # Slaney scale, 80 triangular filters, 25 ms periodic Hann, 10 ms stride.
    boundary = 15 + np.log(8) * 27 / np.log(6.4)
    m = np.linspace(0, boundary, 82)
    hz = np.where(m < 15, m * 200 / 3, 1000 * np.exp((m - 15) * np.log(6.4) / 27))
    ramp = hz[:, None] - np.arange(201) * 40
    d = np.diff(hz)[:, None]
    bank = np.maximum(0, np.minimum(-ramp[:-2] / d[:-1], ramp[2:] / d[1:]))
    bank *= 2 / (hz[2:] - hz[:-2])[:, None]
    padded = np.pad(audio[:480000], (0, max(0, 480000 - len(audio))))
    windows = np.lib.stride_tricks.sliding_window_view(
        np.pad(padded, 200, mode="reflect"), 400
    )
    spectrum = np.abs(np.fft.rfft(windows[:-1:160] * np.hanning(401)[:-1], axis=1)) ** 2
    log = np.log10(np.maximum(1e-10, spectrum @ bank.T))
    return ((np.maximum(log, log.max() - 8) + 4) / 4).astype("f")


def gelu(x):
    return 0.5 * x * (1 + np.tanh(0.79788456 * x * (1 + 0.044715 * x * x)))


def attention(q, k, v, causal=False):
    def heads(x):
        return x.reshape(len(x), -1, 64).transpose(1, 0, 2)

    q, k, v = map(heads, (q, k, v))
    # Bound the temporary attention matrix for the 1500-frame audio encoder.
    out = np.empty_like(q)
    for i in range(0, q.shape[1], 128):
        scores = (q[:, i : i + 128] @ k.transpose(0, 2, 1)) * 0.125
        if causal and q.shape[1] > 1:
            scores[:, *np.triu_indices(q.shape[1], k=1)] = -np.inf
        scores -= scores.max(axis=-1, keepdims=True)
        np.exp(scores, out=scores)
        scores /= scores.sum(axis=-1, keepdims=True)
        out[:, i : i + 128] = scores @ v
    return out.transpose(1, 0, 2).reshape(q.shape[1], -1)


class NumpyWhisper:
    def __init__(self, folder: Path):
        self.w = read_weights(folder / "model.bin")
        raw = json.loads((folder / "tokenizer.json").read_text(encoding="utf8"))
        self.vocab = {i: s for s, i in raw["model"]["vocab"].items()}
        self.special = {t["content"]: t["id"] for t in raw["added_tokens"]}
        normal = [*range(33, 127), *range(161, 173), *range(174, 256)]
        self.reverse = {chr(i): i for i in normal}
        self.reverse.update(
            {
                chr(i + 256): b
                for i, b in enumerate(sorted(set(range(256)) - set(normal)))
            }
        )
        self.layers = len(
            [
                k
                for k in self.w
                if k.startswith("encoder/") and k.endswith("ffn/linear_0/bias")
            ]
        )

    def norm(self, name, x):
        y = x - x.mean(-1, keepdims=True)
        return (
            y
            / np.sqrt((y * y).mean(-1, keepdims=True) + 1e-5)
            * self.w[name + "/gamma"]
            + self.w[name + "/beta"]
        )

    def linear(self, name, x):
        return x @ self.w[name + "/weight"].T + self.w[name + "/bias"]

    def blocks(self, x, side, cache, audio=None):
        for i in range(self.layers):
            prefix = f"{side}/layer_{i}/"
            p = prefix + "self_attention/"
            q, k, v = np.split(
                self.linear(p + "linear_0", self.norm(p + "layer_norm", x)), 3, axis=-1
            )
            if audio is not None:
                if p in cache:
                    k, v = (np.vstack([a, b]) for a, b in zip(cache[p], (k, v)))
                cache[p] = k, v
            x += self.linear(p + "linear_1", attention(q, k, v, audio is not None))
            if audio is not None:
                p = prefix + "attention/"
                q = self.linear(p + "linear_0", self.norm(p + "layer_norm", x))
                if p not in cache:
                    cache[p] = np.split(self.linear(p + "linear_1", audio), 2, axis=-1)
                x += self.linear(p + "linear_2", attention(q, *cache[p]))
            p = prefix + "ffn/"
            x += self.linear(
                p + "linear_1",
                gelu(self.linear(p + "linear_0", self.norm(p + "layer_norm", x))),
            )
        return self.norm(side + "/layer_norm", x)

    def transcribe(self, pcm: bytes, lang: str):
        x = mel(np.frombuffer(pcm, "<i2").astype("f") / 32768)
        for i in (1, 2):
            p = "encoder/conv" + str(i)
            frames = np.lib.stride_tricks.sliding_window_view(
                np.pad(x, ((1, 1), (0, 0))), 3, axis=0
            )[::i]
            weights = self.w[p + "/weight"]
            x = gelu(
                frames.reshape(len(frames), -1) @ weights.reshape(len(weights), -1).T
                + self.w[p + "/bias"]
            )
        encoded = self.blocks(
            x + self.w["encoder/position_encodings/encodings"], "encoder", {}
        )
        prompt = [
            "startoftranscript",
            "hi" if lang == "hi" else "en",
            "transcribe",
            "notimestamps",
        ]
        tokens = [self.special["<|" + t + "|>"] for t in prompt]
        emb = self.w["decoder/embeddings/weight"]
        pos = self.w["decoder/position_encodings/encodings"]
        if lang in ("auto", "mix"):
            # Compare only supported spoken languages, using the model's first-token scores.
            options = [self.special["<|en|>"], self.special["<|hi|>"]]
            start = self.blocks(emb[tokens[:1]] + pos[:1], "decoder", {}, encoded)[0]
            tokens[1] = options[int(np.argmax(emb[options] @ start))]
        result, cache, offset = [], {}, 0
        for _ in range(min(90, 12 + len(pcm) // 6000)):
            x = emb[tokens] + pos[offset : offset + len(tokens)]
            offset += len(tokens)
            state = self.blocks(x, "decoder", cache, encoded)[-1]
            logits = emb[:50258] @ state
            if not result:
                logits[[220, 50257]] = -np.inf
            word = int(np.argmax(logits))
            if word == 50257 or (len(result) >= 3 and result[-3:] == [word] * 3):
                break
            result.append(word)
            tokens = [word]
        raw = "".join(self.vocab.get(t, "") for t in result)
        return bytes(self.reverse[c] for c in raw).decode("utf8", "replace").strip()
