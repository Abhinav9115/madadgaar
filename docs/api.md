# Local API

The base is http://127.0.0.1:8765/api/v1. The matching localhost origin is also accepted. Use JSON and the header X-Madadgaar with value 1 on mutations. The server checks Host, Origin and browser fetch metadata. A browser on another origin cannot invoke these endpoints. Keep local processes trusted. HTTP request bodies are bounded. Chat stream responses use newline-delimited JSON.

| Method | Relative path | Purpose |
| --- | --- | --- |
| GET | /health, /system/status, /system/hardware | App, model, speech, public coverage and hardware inventory |
| POST | /chat, /chat/stream | Required question. Optional language auto/en/hi/mix, mode citizen/research/professional, context passage ID, ISO when and state |
| GET, POST | /conversations | Titles, or save title and messages array |
| GET, PATCH, DELETE | /conversations/{id} | Read, edit or remove stored history |
| GET | /legal/search, /legal/acts, /legal/provisions/{id} | Passage search with q, kind, when and state. Read a source by ID |
| GET | /legal/judgments, /legal/judgments/{id} | Search imported judgments by q, court and decision date when |
| GET | /models, /models/status, /knowledge-base/status | Local inventory and indexed counts |
| POST | /models/select, /models/unload | Select model from inventory or stop the managed runtime |
| GET | /voice/capabilities, /voice/voices | Installed speech options |
| POST, DELETE | /voice/sessions, /voice/sessions/{id} | Get a 60-second single-use ticket or end it |
| WS | /voice/ws/{id} | See voice.md |
| GET, POST, DELETE | /documents, /documents/upload, /documents/analyse, /documents/{id} | List, upload multipart file, find text by id and optional query, or delete |
| GET, PATCH | /settings | Read or update preferences |
| GET, DELETE | /privacy/status, /privacy/export, /privacy/data | Inspect counts, export records, erase local private records |

No download, ingestion or job-execution endpoints are exposed to the private browser application. Those operations use separate commands to limit network exposure. The client explicitly persists completed conversations. Calling chat alone does not write history.
