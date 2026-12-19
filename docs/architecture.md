# Architecture and acceptance plan

The private process is a single loopback FastAPI service. It serves a bundled React client, uses a local SQLite private store and opens a separate public index read-only. A separate command builds public snapshots from reviewed records. Only an explicit public-data command may fetch official URLs. Model installation is separate from inference.

1. Prove a local CPU inference path, offline startup, and hardware discovery.
2. Index a small reviewed set of official provisions. Match explicit references before hybrid retrieval. Validate answers against the selected evidence. Abstain on unresolved references and dates.
3. Connect multilingual conversational search, source inspection, local history, document review and deletion.
4. Stream microphone frames to local voice activity detection and speech engines. Invalidate old turns on interruption. Track playback acknowledgments separately from generated text.
5. Exercise real providers, integration, privacy and browser tests. Record limits rather than inferring coverage from installed weights.

Provider failures must leave legal lookup available. No free-form model text is trusted as a legal assertion. Unreviewed imports can be searched independently. The public/private process boundary requires separate OS permissions or a container for online ingestion.
