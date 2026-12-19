# Voice protocol v1

A deliberate start action requests a browser microphone. An AudioWorklet converts mono capture to 16 kHz signed 16-bit little-endian samples, one 20 ms frame per binary input packet. Browser echo cancellation and noise suppression are requested. Incoming socket frames are bounded. Browser backlog over 64 KiB closes the session. The server uses 240 ms of preroll, four consecutive frames to start a normal turn, seven during playback and about 620 ms of silence to end it. Per-turn audio is capped near 25 seconds. Push to talk bypasses automatic start and end detection within that cap.

The recognizer attempts progressive transcription. A final decode can correct an earlier guess. The answer stage uses the same grounding checks as text. A validated explanation is split into sentences for speech. Each response.audio.chunk JSON header describes exactly one following binary PCM packet with rate, index, end and total sentence count. Headers and raw data are sent under one send lock. The browser schedules audio against its local clock and reports playback.started followed by playback.ack for each finished sentence. A fully delivered answer can become follow-up context. Interrupted speech remains visibly incomplete.

POST a one-use ticket, open the matching local socket with a same-origin Origin header and wait for session.ready. Every outbound JSON event includes v, event, session, turn, seq and timestamp. State events also carry state. Turn IDs increase on a new question, configuration change, repeat or cancellation. The browser stops scheduled nodes, discards stale blocks and continues capturing after genuine new speech. A synchronous decoder already running can finish on its worker before memory is released. Its stale output is discarded.

| Direction | Events |
| --- | --- |
| Client | session.mute with muted, session.pause, session.resume, session.configure with language, speed, voice or ptt, ptt.start, ptt.end, response.repeat, response.cancel, session.end |
| Server | session.ready, speech.started, speech.ended, transcript.partial, transcript.final, transcript.empty, retrieval.started, response.started, retrieval.completed, response.citations, response.text.delta, response.synthesis, response.audio.chunk, response.completed, interruption.detected, error |
| Playback | Client sends playback.started, playback.ack with turn and index, or playback.stopped with ms. Server reports playback.complete after all sentence acknowledgments. |

Audio input and output can overlap. Mute disables the capture track, pause also stops output, and end closes the audio context, disconnects the worklet, stops tracks and clears queues. A socket close, device loss, navigation away from the call or page exit also triggers cleanup. Capture permission and browser device behavior still require a real-device check. Headphones are recommended. Energy detection does not guarantee accurate interruption in a noisy room.
