# Privacy and local data

The native app serves its own scripts, CSS, graphics and audio worklet from loopback. It uses installed fonts. It does not add analytics, remote speech APIs, tracking pixels, third-party authentication or background downloads. Official links leave the app only when opened. Model downloads and public PDF acquisition have separate explicit commands.

| Data | Location and retention |
| --- | --- |
| Chats and preferences | storage/private.sqlite. Chats save by default. The clock control starts a temporary chat. |
| Uploads | Extracted text, original name and digest stay in the same private database. The upload parser can use OS temporary files. Original files on your disk are unaffected. |
| Voice | PCM in RAM during turns. No recording feature. Voice captions stay in the page unless completed voice turns are explicitly included in chat. |
| Legal records | Separate public SQLite file. Private uploads never enter it. |
| Measurements | Up to 100 timings per category in RAM. No speech or questions in the metrics. |
| Downloaded exports | Ordinary unencrypted files in your browser's download location. Delete separately. |

The Privacy centre exports all local records or erases them. Individual conversations and documents have separate delete buttons. SQLite secure deletion is enabled. Deletion does not remove exports, operating-system snapshots, browser caches or backups. Stop the app before backing up or restoring the storage directory. Keep any backup encrypted and outside synced or public folders. Deleting the private database after stopping the app resets the private store. Never replace a live database. Rebuild public indexes separately.

There is no built-in storage encryption, user authentication or sandbox around the host OS. Use a dedicated account with disk encryption and restricted directory permissions. Local software, malware, third-party keyboards, browser extensions, other people using the computer, or insecure backups can expose data. A local assistant does not create an advocate-client relationship or legal privilege. The application cannot audit other processes or all network connections. For strict isolation, install trusted dependencies and models first, then disconnect networking or enforce an OS-level outbound policy. Use a dedicated isolated container for online ingestion.

The launcher disables access logs. Avoid debug logs and sensitive filenames. Do not provide personal identifiers when a general question is sufficient. An OS or runtime crash may still leave diagnostic data.
