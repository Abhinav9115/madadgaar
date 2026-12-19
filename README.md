# Madadgaar · मददगार

**Your Rights. Your Voice. Your Privacy.**

Madadgaar is a single-user Indian legal information assistant. This early release supports cited text lookup, constrained local AI selection, continuous voice, a small public library and separate private document tools. The starter set has **11 extracts from 7 texts**. It does not establish the law applicable to your situation. Neither the explanations nor the translations have had professional legal review.

## Start on this Windows computer

1. Extract the complete ZIP into a private local folder. Keep the subfolders together. If you are already in the project workspace, use that copy directly.
2. Double-click **Start-Madadgaar.cmd**. The launcher uses a project virtual environment when present, then the standard user Anaconda installation or Python on PATH. It opens [Madadgaar](http://127.0.0.1:8765) after startup. Leave the console open. Press Ctrl+C in the console to stop.
3. Open **Set up Madadgaar**. Check the detected hardware and local model names, choose a language, and review the history switches. You can use the library immediately.
4. Ask “What does Article 14 protect?” and select the citation. Try “Explain it in Hindi” next. A first model request can take appreciably longer than the next one.
5. To talk, choose **Live voice → Start voice session**, grant microphone permission, then ask “Explain Article fourteen of the Constitution.” Pause for the end of the turn. Speak during the reply to interrupt. Try headphones or push to talk if you hear echo. Use the red phone button to end capture.

The tested computer already had Python 3.12, local GGUF files, a compatible llama-server, multilingual Whisper Tiny and Base checkpoints, and Microsoft Zira. The ZIP does not include these third-party components. The tested inference path on this computer is managed llama.cpp with Gemma 4 E2B, NumPy Whisper Tiny on CPU and Windows SAPI. English speech was tested with synthetic input. Hindi audio requires a locally installed Hindi voice. Automatic recognition chooses between English and Hindi on the NumPy path. Use manual language selection when names, numbers or code-switching are misheard.

## Clean installation

The compiled frontend is included in the release ZIP. Python 3.12 is recommended. Use a modern browser with microphone and AudioWorklet support. Node 22 or 24 and npm are only needed to build the frontend from source or run frontend tests. Install software only when you intend to use the internet. The setup scripts install software, never model weights or new legal sources.

| System | Install from the project root | Launch |
| --- | --- | --- |
| Windows PowerShell | `./scripts/setup.ps1` | `./Start-Madadgaar.cmd` |
| Linux or macOS | `sh scripts/setup.sh` | `.venv/bin/python run.py` |
| Existing compatible environment | No install required | `python run.py` |

If PowerShell scripts are restricted, run these normal Python commands in the extracted directory. No policy change is needed.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

The Python pins target a fresh installation. The local test environment used preinstalled packages listed in THIRD_PARTY.md. Fresh package resolution, Linux, macOS and Docker were not tested in the restricted workspace. Preserve a wheelhouse on an internet-connected installation machine for later installs using pip's --no-index and --find-links options. A missing wheel or unavailable release requires a compatible pin for that platform.

## Models and speech

- **Managed GGUF.** Put a trusted local text model in `models/llm/` and a compatible [llama.cpp](https://github.com/ggml-org/llama.cpp) server on PATH, or set MADAD_LLAMA_SERVER to its full executable path. The runner also checks the standard LM Studio model cache and compatible Windows server extensions. The auto choice uses the smallest discovered GGUF when there is no opted-in Ollama model. A model with a different chat template or unsupported server flags can fail to load. Select Source lookup only to use the library without a model.
- **Ollama.** Optional. Start your own trusted Ollama daemon with OLLAMA_NO_CLOUD=1 and a loopback listener after installing a local model. Explicitly set MADAD_LOCAL_OLLAMA=1 in the app environment to enable the adapter. In this mode auto selection prefers an installed local Ollama entry. No automatic pulls. Do not enable this option for a proxy or a daemon that may use remote inference. See the [local-only configuration](https://docs.ollama.com/faq).
- **Recognition.** The default CPU decoder supports floating-point multilingual Whisper Tiny or Base in the pinned CTranslate2 v6 format. It discovers cached Systran checkpoints and `models/asr/tiny` or `models/asr/base`. Run `python -m scripts.download_models tiny` to see the size. Add `--approve-download` only if you want the public model files fetched. The checker compares sizes and SHA-256 values against configs/whisper.json, derived from the on-device cache. It does not run repository code. A separately installed faster-whisper package takes priority and is restricted to local files.
- **Output.** Windows uses available desktop SAPI voices. For Linux or macOS, or an additional Hindi voice on Windows, install eSpeak NG locally and put the executable on PATH. Use `espeak-ng --voices` to inspect available languages. A missing voice leaves captions available if another voice allowed the session to start. Hinglish uses an English voice with variable pronunciation.
- **Resources.** CPU is the default. Select Tiny and a small quantized GGUF for a low-memory system. The server checks estimated free RAM before loading. Set MADAD_GPU_LAYERS to a supported integer for a compatible GPU backend. If it fails, switch back to 0. The managed GGUF unloads after roughly five idle minutes or on request. The speech model stays in memory until changed or the process exits. Dedicated GPU memory and real-time performance are not inferred from the profile.

## What the answers mean

The model chooses an answer from retrieved, bounded evidence cards or abstains. It does not freely draft legal conclusions. Each card contains a short original excerpt, a source link and editorial explanations in three languages. A digest and second read bind the explanation to the approved record. That check cannot judge whether the editor interpreted a law correctly. Research and Professional modes add source text and version information. Follow-ups use the last delivered reference. For an exact reference the app may provide source lookup even when the AI did not select an answer. The interface labels that path.

The library lets you search more public material after offline import. Judgment search has no decisions until you import them. The document tool extracts matching clauses from text PDFs, DOCX and UTF-8 TXT. It does not grade legal risk. Drafts are editable templates. Neither the templates nor excerpts are a substitute for professional review. Keep your own copy of a draft before navigating away.

## Installation boundaries and diagnostics

- The shipped app does not retrieve missing laws or model weights on its own. See [public data](docs/data_sources.md) and [privacy](PRIVACY.md).
- A startup error mentioning a missing Python module means that the selected environment needs installation. If the GUI is missing, run `npm install --ignore-scripts --no-audit --no-fund` and `npm run build` inside frontend. Return to the project root before starting Python.
- If the browser times out, confirm that the launcher says it is ready, the process is still running, and both browser and server run on the same computer outside any isolated preview. Do not expose the server on a public interface. To test the real HTTP and WebSocket listeners with the app stopped run `python -m scripts.check_server`.
- If a voice session disconnects, check site microphone permissions, choose a connected microphone before starting, and verify the checkpoint and voice inventory. Audio output selection depends on the browser. Raw microphone samples are not recorded. See [voice protocol](docs/voice.md).
- Optional Docker deployment uses `docker compose up --build app`. Only the app port is published to host loopback. The private network is internal. This image includes the CPU Whisper reader and eSpeak NG, and needs a compatible local Linux llama-server plus its dependencies mounted inside the image for GGUF inference. For this Windows machine use native startup.

## Checks

Run in the Python environment from the project root. Tests isolate the private database.

```text
python -m pytest -q tests
python -m evaluations.evaluate
python -m scripts.ui_test
python -m scripts.check_server
python -m scripts.verify_offline
```

The UI test needs installed frontend dependencies. The offline test uses installed models and speech, injects synthetic English PCM, rejects non-loopback Python socket connections and does not request a microphone. It is not an OS-wide network audit. See [measured results](docs/results.md), [API](docs/api.md), [architecture](docs/architecture.md) and [implementation checklist](CHECKLIST.md).
