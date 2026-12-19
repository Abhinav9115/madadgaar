# Security boundaries

Run the application as a normal local user. Keep the native server on loopback. The Docker port must stay bound to host loopback. Do not reverse proxy the app or expose it on a LAN. It has no multi-user authentication. Avoid shared, synced or world-readable project directories.

The service checks request origins and hosts, requires a custom header on writes, disables access logs, and serves a restrictive content policy. React renders text as text. Citation URLs must pass the official domain checks. Imported documents and user uploads cannot add instructions to the assistant or activate tools. The model can select only an existing approved response. Local code, the model executable, installed weights and the starter file are trusted inputs. Source digests detect accidental changes. They are not signatures against a local attacker.

PDFs and DOCX files are untrusted. Limits reduce risk but parsers still run on this machine. Avoid opening suspicious files and use a dedicated isolated environment for risky input. Only use known model repositories and verify release hashes. Never enable arbitrary model repository code. Update dependencies after testing and review their notices before redistribution.

Report problems privately to the project maintainer with a minimal synthetic input. Remove chat logs, document text, identifiers, private paths and recordings. No public reporting address or remote repository has been configured.
