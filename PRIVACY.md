# Privacy and data security

As of version 1.6.8

## What NexusSpace does **not** do

- No accounts, no third-party sign-in, no ads, no telemetry, no crash reports.
- No fonts, scripts or images from the internet. Everything is contained in the app file.
- The app itself does not connect to the internet. The optional AI via Ollama is only allowed to reach **your own computer** (`127.0.0.1` / `localhost`, port 11434). Other addresses are rejected.

Exceptions where data does go over the network:
- **Links** in notes (only `http`, `https`, `mailto`) open in your normal browser or mail program when clicked. From then on, their rules apply.
- The **web version** loads the app from the server where you host it (on first visit and for updates via the service worker `sw.js`). Notes are not transferred in the process.
- `linux/install.sh --ollama` downloads Ollama and the AI model from the internet (only if you choose this option).

## Where your data is stored

| System | Notes + backups | Attachments | Other |
|---|---|---|---|
| Windows | chosen folder, default `%APPDATA%\NexusSpace\Daten` | `…\NexusSpace\Anhänge` | app browser storage in `%LOCALAPPDATA%\NexusSpace\WebView2`, storage location in `%APPDATA%\NexusSpace\speicherort.txt` |
| Linux | `~/NexusSpace/Daten` (change with `NEXUS_DATA`) | `~/NexusSpace/Anhaenge` | browser profile in `~/.local/share/nexusspace/browser`, access key in `~/.local/share/nexusspace` |
| Web | in the browser (localStorage, IndexedDB) of the respective device | in the browser (IndexedDB) | The server only delivers the app and stores no notes. |

On all systems the app also uses its browser storage: localStorage (notes, settings, custom background image `nx-bg-img`) and IndexedDB (attachments as `att:<id>`, backups with metadata such as number of notes/pages and a checksum).

On Linux, the launcher sets the permissions in `~/.local/share/nexusspace` to 700 (folders) and 600 (files) on every start, so only your user can read them. New note and attachment files are also created with 600.

**Cloud folders:** If the storage location (or a `.nx` file) is in a synced folder such as OneDrive, iCloud, Dropbox, Google Drive or Nextcloud, the notes are also stored with that provider. Windows points this out when you select a known cloud folder. If you don't want this, choose a local folder or turn on encryption.

## Encryption (optional)

Settings → Encryption → Turn on. You choose the password yourself (at least 8 characters).

- Method: AES-GCM with 256 bits, key derived from the password with PBKDF2-SHA256, 600,000 iterations and a random salt. Implemented with the Web Crypto API of the browser or WebView2.
- Encrypted: the notes file, all new backups (content), the notes in browser storage (localStorage), `.nx` files (including the attachments they contain) and the JSON export.
- The password is **never stored anywhere**. NexusSpace asks for it at startup. **Forgotten password = data lost.**
- When you turn encryption on, the backups inside the program are re-encrypted. You can have old backup files in the data folder deleted at the same time.

Not encrypted:
- **Attachments** as individual files in the `Anhänge` folder and in browser storage (IndexedDB, `att:<id>`). They are meant to be opened with normal programs.
- A custom **background image** (localStorage, `nx-bg-img`).
- **Backup metadata** (time, number of notes/pages, checksum) in IndexedDB – not the content.
- Exports as PDF, PNG or Markdown (you create these deliberately to share them).
- Settings (skin, Ollama address, etc.).
- Copies created before encryption was turned on (e.g. older exports or copies in a cloud).

While NexusSpace is running, the notes are of course unencrypted in memory.

## Web version on your own server

- The page itself is static. Anyone who knows the address can open the app, but only sees **their own** (empty) data in their own browser.
- To restrict access, set up a username and password on the server (examples in `web/deploy/`).
- The host can technically see IP addresses and access times. The example configurations disable or discard access logs.
- In the browser, encryption only works over `https://` or `localhost`.
- If you run the web version publicly for others, you usually need your own privacy policy and possibly a legal notice/imprint (see `web/README.md`).

## Linux service

The launcher `nexusspace.py` opens a small service **on 127.0.0.1 only**. Every request needs a random key that is generated anew on every start (file readable only by your user, not visible in the process list). Foreign host names are rejected. Attachments are only opened directly if their file type is on an allowlist (images, PDF, text, Office, audio/video). Attachment file names are sanitized so that nothing can be written outside the attachment folder.

## Reporting issues

See [SECURITY.md](SECURITY.md).
