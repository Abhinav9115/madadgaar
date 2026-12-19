import React, { useState as stateHook, useEffect, useRef } from "react";
import {
  AudioLines,
  Mic,
  MicOff,
  PhoneOff,
  Pause,
  Play,
  Repeat2,
  MessageCircle,
  Subtitles,
  Phone,
  ShieldCheck,
  Settings2,
  Square,
} from "lucide-react";
import {
  request,
  base,
  languages,
  type Info,
  type Pref,
  type Turn,
  type Lang,
  type Source,
} from "./api";
type Props = {
  info: Info;
  pref: Pref;
  context: string;
  back: () => void;
  complete: (t: Turn) => void;
  inspect: (s: Source) => void;
};
type Sink = AudioContext & { setSinkId?: (id: string) => Promise<void> };
type Header = {
  turn: number;
  rate: number;
  index: number;
  end: boolean;
  total: number;
};
const useState = stateHook;
export function Voice({ info, pref, context, back, complete, inspect }: Props) {
  const [active, setActive] = useState(false),
    [initial, setInitial] = useState(false),
    [status, setStatus] = useState("Ready for a call"),
    [error, fail] = useState("");
  const [muted, setMuted] = useState(false),
    [paused, setPaused] = useState(false),
    [captions, caption] = useState(true),
    [seconds, tick] = useState(0);
  const [turns, setTurns] = useState<Turn[]>([]),
    [partial, setPartial] = useState(""),
    [preferences, toggle] = useState(false);
  const [lang, setLang] = useState(pref.language),
    [asr, setAsr] = useState(info.voice.asr[0] || ""),
    [voice, setVoice] = useState(info.voice.voices[0]?.id || "");
  const [mic, setMic] = useState(""),
    [sink, setSink] = useState(""),
    [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [speed, setSpeed] = useState(1),
    [ptt, setPtt] = useState(info.hardware.profile === "Low resource");
  const ref = useRef<{
    ws?: WebSocket;
    stream?: MediaStream;
    ac?: Sink;
    worklet?: AudioWorkletNode;
    version: number;
    id?: string;
  }>({ version: 0 });
  const orb = useRef<HTMLDivElement>(null),
    bottom = useRef<HTMLDivElement>(null),
    done = useRef(complete);
  done.current = complete;
  const playing = useRef(new Set<AudioBufferSourceNode>()),
    next = useRef(0),
    callTurn = useRef(0);
  const pending = useRef<{ turn: number; t: Turn } | null>(null);
  const send = (event: string, data: object = {}) => {
    const ws = ref.current.ws;
    if (ws?.readyState === WebSocket.OPEN)
      ws.send(JSON.stringify({ event, ...data }));
  };
  const discard = useRef(-1);
  function stopAudio() {
    discard.current = callTurn.current;
    for (const src of playing.current) {
      src.onended = null;
      src.stop();
      src.disconnect();
    }
    playing.current.clear();
    next.current = 0;
    orb.current?.style.setProperty("--level", "0");
  }
  function stop() {
    const old = ref.current;
    send("session.end");
    ref.current = { version: old.version + 1 };
    old.stream?.getTracks().forEach((t) => {
      t.onended = null;
      t.stop();
    });
    old.worklet?.port.close();
    old.worklet?.disconnect();
    stopAudio();
    void old.ac?.close();
    if (old.ws) {
      old.ws.onclose = null;
      old.ws.onmessage = null;
      old.ws.close();
    }
    if (old.id && !old.ws)
      void request("/voice/sessions/" + old.id, "DELETE").catch(() => {});
    pending.current = null;
    setActive(false);
    setInitial(false);
    setPaused(false);
    setMuted(false);
    setPartial("");
    setStatus("Call ended");
  }
  useEffect(() => {
    const scan = () =>
      navigator.mediaDevices
        ?.enumerateDevices()
        .then(setDevices)
        .catch(() => {});
    scan();
    navigator.mediaDevices?.addEventListener("devicechange", scan);
    window.addEventListener("pagehide", stop);
    return () => {
      navigator.mediaDevices?.removeEventListener("devicechange", scan);
      window.removeEventListener("pagehide", stop);
      stop();
    };
  }, []);
  useEffect(() => {
    if (active) {
      const id = setInterval(() => tick((s) => s + 1), 1000);
      return () => clearInterval(id);
    }
  }, [active]);
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "nearest" });
  }, [turns, partial]);
  function configure(v: object) {
    if (active) {
      stopAudio();
      send("session.configure", v);
    }
  }
  async function start() {
    if (initial || active) return;
    fail("");
    setInitial(true);
    setStatus("Starting local audio");
    tick(0);
    setTurns([]);
    callTurn.current = 0;
    discard.current = -1;
    const R = ref.current;
    try {
      const ac = (R.ac = new AudioContext() as Sink);
      await ac.resume();
      if (sink && ac.setSinkId) await ac.setSinkId(sink);
      await ac.audioWorklet.addModule("/pcm.js");
      if (R !== ref.current) return;
      const stream = await navigator.mediaDevices.getUserMedia({
        video: false,
        audio: {
          deviceId: mic ? { exact: mic } : undefined,
          channelCount: 1,
          echoCancellation: true,
          autoGainControl: true,
          noiseSuppression: true,
        },
      });
      if (R !== ref.current) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      R.stream = stream;
      stream.getAudioTracks()[0].onended = () => {
        stop();
        fail("Microphone disconnected. Choose a device and restart.");
      };
      void navigator.mediaDevices.enumerateDevices().then(setDevices);
      const { id } = await request<{ id: string }>("/voice/sessions", "POST", {
        language: lang,
        context,
        mode: pref.mode,
        voice,
        asr,
        speed,
        ptt,
      });
      if (R !== ref.current) {
        void request("/voice/sessions/" + id, "DELETE").catch(() => {});
        return;
      }
      R.id = id;
      const ws = (R.ws = new WebSocket(
        "ws://" + location.host + base + "/voice/ws/" + id,
      ));
      ws.binaryType = "arraybuffer";
      const source = ac.createMediaStreamSource(stream);
      const worklet = (R.worklet = new AudioWorkletNode(ac, "madad-capture"));
      const silent = ac.createGain();
      silent.gain.value = 0;
      source.connect(worklet);
      worklet.connect(silent).connect(ac.destination);
      const analyser = ac.createAnalyser();
      analyser.fftSize = 256;
      analyser.connect(ac.destination);
      const samples = new Float32Array(256);
      let enabled = false,
        header: Header | undefined,
        started = -1;
      worklet.port.onmessage = ({ data }) => {
        if (!enabled || ws.readyState !== 1 || R !== ref.current) return;
        if (ws.bufferedAmount > 65536) {
          fail("Audio fell behind. Please try push to talk.");
          stop();
          return;
        }
        ws.send(data);
        const frame = new Int16Array(data);
        const volume = Math.sqrt(
          frame.reduce((s, n) => s + (n / 32768) ** 2, 0) / frame.length,
        );
        if (playing.current.size) {
          analyser.getFloatTimeDomainData(samples);
        }
        const sound = playing.current.size
          ? Math.sqrt(samples.reduce((s, n) => s + n * n, 0) / samples.length)
          : 0;
        orb.current?.style.setProperty(
          "--level",
          Math.min(1, Math.max(volume, sound) * 6).toFixed(3),
        );
      };
      ws.onclose = () => {
        if (R === ref.current) {
          stop();
          fail("Local voice session disconnected.");
        }
      };
      ws.onmessage = ({ data }) => {
        if (R !== ref.current) return;
        if (typeof data !== "string") {
          const h = header;
          header = undefined;
          if (!h || h.turn !== callTurn.current || h.turn === discard.current)
            return;
          const pcm = new Int16Array(data);
          const b = ac.createBuffer(1, pcm.length, h.rate);
          b.getChannelData(0).set(Float32Array.from(pcm, (v) => v / 32768));
          const src = ac.createBufferSource();
          src.buffer = b;
          src.connect(analyser);
          next.current = Math.max(ac.currentTime + 0.015, next.current);
          const at = next.current;
          next.current += b.duration;
          if (next.current - ac.currentTime > 45) {
            stopAudio();
            send("response.cancel");
            fail("Playback queue is full.");
            return;
          }
          playing.current.add(src);
          src.onended = () => {
            playing.current.delete(src);
            src.disconnect();
            if (h.end && callTurn.current === h.turn)
              send("playback.ack", { turn: h.turn, index: h.index });
          };
          src.start(at);
          if (started !== h.turn) {
            started = h.turn;
            send("playback.started", { turn: h.turn });
          }
          return;
        }
        const p = JSON.parse(data);
        if (p.turn < callTurn.current) return;
        callTurn.current = p.turn;
        if (p.event === "response.audio.chunk") {
          header = p;
          return;
        }
        if (p.state) setStatus(p.state.replaceAll("_", " ").toLowerCase());
        switch (p.event) {
          case "response.repeated":
            if (pending.current) pending.current.turn = p.turn;
            break;
          case "session.ready":
            enabled = true;
            setActive(true);
            setInitial(false);
            toggle(false);
            break;
          case "interruption.detected": {
            const t = performance.now();
            stopAudio();
            discard.current = p.previous;
            pending.current = null;
            send("playback.stopped", { ms: performance.now() - t });
            break;
          }
          case "speech.started":
            fail("");
            setPartial("");
            break;
          case "transcript.empty":
            setPartial("");
            break;
          case "transcript.partial":
          case "transcript.final":
            setPartial(p.text);
            break;
          case "response.text.delta": {
            setPartial("");
            const t = {
              question: p.question,
              answer: p.answer,
              voice: true,
              delivered: false,
            };
            pending.current = { turn: p.turn, t };
            setTurns((all) => [...all.slice(-29), t]);
            break;
          }
          case "playback.complete": {
            const last = pending.current;
            if (last && last.turn === p.turn) {
              const delivered = { ...last.t, delivered: true };
              done.current(delivered);
              setTurns((all) => [...all.slice(0, -1), delivered]);
              pending.current = null;
            }
            break;
          }
          case "error":
            fail(p.message);
            break;
        }
      };
    } catch (e) {
      if (R === ref.current) {
        stop();
        fail(
          e instanceof Error
            ? e.message
            : "Check microphone permission and audio settings.",
        );
      }
    }
  }
  function mute() {
    const m = !muted;
    setMuted(m);
    ref.current.stream?.getTracks().forEach((t) => (t.enabled = !m && !paused));
    send("session.mute", { muted: m });
  }
  function pause() {
    const p = !paused;
    setPaused(p);
    stopAudio();
    ref.current.stream?.getTracks().forEach((t) => (t.enabled = !p && !muted));
    send(p ? "session.pause" : "session.resume");
  }
  const missing =
    lang === "hi" && !info.voice.voices.some((v) => v.lang === "hi");
  return (
    <div className="call">
      <div className="flex between">
        <button
          className="link"
          onClick={() => {
            stop();
            back();
          }}
        >
          <MessageCircle />
          Back to chat
        </button>
        <button className="soft" onClick={() => toggle(!preferences)}>
          <Settings2 />
          Audio settings
        </button>
      </div>
      {(preferences || (!active && !initial)) && (
        <div className="grid settings">
          {preferences && (
            <>
              <label>
                Microphone
                <select
                  disabled={active || initial}
                  value={mic}
                  onChange={(e) => setMic(e.target.value)}
                >
                  <option value="">System default</option>
                  {devices
                    .filter((d) => d.kind === "audioinput" && d.deviceId)
                    .map((d, i) => (
                      <option value={d.deviceId} key={i}>
                        {d.label || "Mic " + (i + 1)}
                      </option>
                    ))}
                </select>
              </label>
              <label>
                Speaker
                <select
                  disabled={
                    active ||
                    initial ||
                    !("setSinkId" in AudioContext.prototype)
                  }
                  value={sink}
                  onChange={(e) => setSink(e.target.value)}
                >
                  <option value="">System default</option>
                  {devices
                    .filter((d) => d.kind === "audiooutput" && d.deviceId)
                    .map((d, i) => (
                      <option value={d.deviceId} key={i}>
                        {d.label || "Speaker " + (i + 1)}
                      </option>
                    ))}
                </select>
              </label>
              <label>
                Recognizer
                <select
                  value={asr}
                  disabled={active || initial}
                  onChange={(e) => setAsr(e.target.value)}
                >
                  {info.voice.asr.map((s) => (
                    <option key={s} value={s}>
                      Whisper {s}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Voice
                <select
                  value={voice}
                  onChange={(e) => {
                    setVoice(e.target.value);
                    configure({ voice: e.target.value });
                  }}
                >
                  {info.voice.voices.map((v) => (
                    <option value={v.id} key={v.id}>
                      {v.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Speaking speed · {speed}×
                <input
                  type="range"
                  min=".7"
                  max="1.5"
                  step=".1"
                  value={speed}
                  onChange={(e) => {
                    setSpeed(+e.target.value);
                    configure({ speed: +e.target.value });
                  }}
                />
              </label>
            </>
          )}
          <label>
            Language
            <select
              value={lang}
              onChange={(e) => {
                setLang(e.target.value as Lang);
                configure({ language: e.target.value });
              }}
            >
              {Object.entries(languages).map(([k, n]) => (
                <option key={k} value={k}>
                  {n}
                </option>
              ))}
            </select>
          </label>
          <label>
            Conversation
            <select
              value={ptt ? "press" : "live"}
              onChange={(e) => {
                const val = e.target.value === "press";
                setPtt(val);
                configure({ ptt: val });
              }}
            >
              <option value="live">Hands-free</option>
              <option value="press">Push to talk</option>
            </select>
          </label>
        </div>
      )}
      <div className="callcenter">
        <span className="eyebrow">
          <ShieldCheck /> Local AI · No audio saved
        </span>
        <div ref={orb} className="orb">
          <AudioLines size={62} />
        </div>
        <h2 aria-live="polite">{status}</h2>
        {active ? (
          <div className="small">
            {String(Math.floor(seconds / 60)).padStart(2, "0")}:
            {String(seconds % 60).padStart(2, "0")} ·{" "}
            {muted || paused ? "Microphone off" : "Microphone active"}
          </div>
        ) : (
          <p>
            Ask a question, pause for a reply, or speak to interrupt.
            <br />
            Headphones help prevent echoes.
          </p>
        )}
        {missing && (
          <p className="warning">
            Hindi captions only. Install an offline Hindi voice for speech.
          </p>
        )}
        {(!asr || !voice) && (
          <p>Install local speech models in Model manager to start.</p>
        )}
        {error && (
          <p className="warning" role="alert">
            {error}
          </p>
        )}
        {captions && (
          <div className="captions" aria-live="polite">
            {turns.map((t, i) => (
              <div key={i}>
                <b>You · {t.question}</b>
                <p>{t.answer.spoken}</p>
                {t.answer.citations.map((s) => (
                  <button
                    className="link"
                    key={s.id}
                    onClick={() => inspect(s)}
                  >
                    {s.ref}
                  </button>
                ))}
                {!t.delivered && <small> · Playback incomplete</small>}
              </div>
            ))}
            {partial && <b>{partial}</b>}
            <div ref={bottom} />
          </div>
        )}
        {active ? (
          <>
            <div className="controls">
              {[
                [muted ? "Unmute" : "Mute", muted ? <MicOff /> : <Mic />, mute],
                [
                  paused ? "Resume" : "Pause",
                  paused ? <Play /> : <Pause />,
                  pause,
                ],
                ["End call", <PhoneOff />, stop],
                ["Captions", <Subtitles />, () => caption(!captions)],
                [
                  "Repeat",
                  <Repeat2 />,
                  () => {
                    stopAudio();
                    send("response.repeat");
                  },
                ],
                [
                  "Stop reply",
                  <Square />,
                  () => {
                    stopAudio();
                    send("response.cancel");
                  },
                ],
              ].map(([n, i, fn]) => (
                <button
                  key={String(n)}
                  aria-label={String(n)}
                  title={String(n)}
                  className={n === "End call" ? "end" : ""}
                  onClick={fn as () => void}
                >
                  {i as React.ReactNode}
                </button>
              ))}
            </div>
            {ptt && (
              <button
                className="primary"
                disabled={paused || muted}
                onPointerDown={(e) => {
                  e.currentTarget.setPointerCapture(e.pointerId);
                  send("ptt.start");
                }}
                onLostPointerCapture={() => send("ptt.end")}
                onKeyDown={(e) => {
                  if (e.code === "Space" && !e.repeat) send("ptt.start");
                }}
                onKeyUp={() => send("ptt.end")}
              >
                Hold to talk
              </button>
            )}
          </>
        ) : initial ? (
          <button className="soft" onClick={stop}>
            Cancel
          </button>
        ) : (
          <button className="primary" disabled={!asr || !voice} onClick={start}>
            <Phone />
            Start voice session
          </button>
        )}
        <p className="small">
          {pref.keep_voice
            ? "Completed voice turns will join your chat."
            : "Captions are temporary. Only the last delivered reference carries over."}
        </p>
      </div>
    </div>
  );
}
