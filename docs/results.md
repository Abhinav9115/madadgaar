# Verification record · 19 December 2026

Local Windows x64 run with 22 logical processors, 31.4 GiB RAM and Intel Arc graphics. The managed model used CPU inference. No new model downloads. The test questions are public examples.

| Check | Observed result |
| --- | --- |
| Python regression suite | 37 passed. One Starlette test client deprecation warning about httpx. |
| Strict TypeScript and Vite | Production build passed. |
| React component checks | All 13 top-level views rendered to HTML using a real server status response. |
| Worklet | 44.1 and 48 kHz sample inputs each produced 50 mono 320-sample frames per second at 16 kHz. |
| Server | Native Uvicorn configuration served HTML, static assets and the chat stream. A real loopback WebSocket passed ticket exchange, mute, pause, resume and close. The test client and server were in the same Python process. |
| Retrieval | 15 of 15 curated English, Hindi and Hinglish questions had the expected top passage. Recall@1 and MRR@3 were 1.0 on this small set. This measures lookup on known topics only. |
| Local AI | Gemma 4 E2B Q4_K_M returned the expected card for four questions. Latest run took 11.95 s cold and 1.33–1.66 s warm for those questions. |
| Speech | Two English turns with the same synthetic Zira utterance through automatic Tiny recognition, model inference and SAPI synthesis. Both final transcripts contained the correct Article 14. One partial transcript incorrectly suggested Article 4. Only final text was used. |
| Latency | Two samples only. Nearest-rank p50 and p95 were 950 and 1,818 ms for final decoding and 1,635 and 3,453 ms from detected turn end to first synthesized samples with the model warm. The latter excludes silence detection, network delivery and playback. |
| Interruption | A second utterance before playback acknowledgment triggered interruption.detected. Both turns emitted 274,240 bytes of PCM. The test client acknowledged the second turn. Physical playback stop latency was not measured. |
| Privacy | No non-loopback Python connect attempts in the synthetic test. No voice recording files, saved chats or active sessions remained in its temporary store. This does not inspect OS or subprocess network traffic. |

A browser in a separate execution context timed out reaching the test server. Headless launches did not produce usable screen images. No browser layout or physical microphone/speaker test is claimed. No 30-minute soak, noisy-room evaluation, Hindi speech evaluation, legal professional review, public PDF download, GPU benchmark, external Ollama test, clean dependency installation, Docker or cross-platform run was performed. The archive uses a built interface so native startup can reuse existing dependencies.

## Reproduction

Use the commands in README.md. The synthetic test needs a local LLM, an English output voice, and a Whisper checkpoint. Its speech and timing results vary with installed versions, the selected voice and machine load. For a manual browser check validate the three-panel chat on desktop, navigation drawer on mobile, both themes, headset interruption and removal of the microphone indicator on hang-up. With a second browser tab, verify that a new session cannot overlap a current call. Test with non-sensitive content.
