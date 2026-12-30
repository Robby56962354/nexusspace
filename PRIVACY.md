# Privacy and data security

**English** · [Deutsch](DATENSCHUTZ.md)

As of version 1.7.4 Alpha

## What NexusSpace does **not** do

- No accounts, no third-party sign-in, no ads, no telemetry, no crash reports.
- No fonts, scripts or images from the internet. Everything is inside the app file.
- The app does not connect to the internet on its own, except to look for updates if you allow it (see below). The optional AI through Ollama is **only allowed to your own computer** (`127.0.0.1` / `localhost`, port 11434). Other addresses are rejected.

Cases where data does travel over the network:
- **Looking for updates (Windows and Linux, only if you say yes):** the app asks once at the start. If you agree, it reads a small file from the release page on GitHub at most once a day, and when you click “Search now”. If you click “Update now”, it downloads the new version from there. GitHub sees your IP address and the program name “NexusSpace”, as with every download. No notes, no version and no identifier are sent. You can switch it off in Settings → General. The app only installs files that carry the developer's signature.
- **Links** in notes (only `http`, `https`, `mailto`) open in your normal browser or mail program when you click them. From there, their rules apply.
- The **web version** loads the app from the server you host it on (on the first visit and for updates through the service worker `sw.js`). No notes are transferred.
- On Windows the window is drawn by Microsoft's **WebView2 Runtime**, a part of Windows. It may contact Microsoft on its own, for example for updates and security lists. NexusSpace sends no notes there. Microsoft's privacy rules apply.
- If the WebView2 Runtime is missing on Windows, the installer offers to open Microsoft’s download page.
- `linux/install.sh --ollama` downloads Ollama and the AI model from the internet (only if you use this option).
- **Report a problem:** when you prepare a report in the app yourself and continue, the app opens GitHub in your browser with the text you entered (GitHub receives it when the page opens). Version, operating system, browser, look and window size are added only if the option for it is on; you see them beforehand and can switch them off. Very long texts are copied to the clipboard instead, for you to paste. Nothing is published until you submit the report on GitHub. The draft stays in the browser storage of the app (`nx-bug`).

## Camera and clipboard

- **Camera:** used only when you open “Take photo”. The picture stays on your device; the camera is switched off when you close the window. The app never asks for the microphone.
- **Clipboard:** read only when you paste (Ctrl+V or “Paste” in the menu), written when you copy.
- In the **Windows app**, camera and reading the clipboard are allowed for NexusSpace's own page without another question, and so is saving several exports (each one asks where to save). All other permissions, including the microphone, and all other pages are blocked. In the Linux and web versions your browser asks for permission.

## Where your data is stored

| System | Notes + backups | Attachments | Other |
|---|---|---|---|
| Windows | chosen folder, default `%APPDATA%\NexusSpace\Daten` | `…\NexusSpace\Anhänge` | browser storage of the app in `%LOCALAPPDATA%\NexusSpace\WebView2`, storage location and language in `%APPDATA%\NexusSpace` (`speicherort.txt`, `lang.txt`) |
| Linux | `~/NexusSpace/Daten` (change with `NEXUS_DATA`) | `~/NexusSpace/Anhaenge` | browser profile in `~/.local/share/nexusspace/browser`, access key in `~/.local/share/nexusspace` |
| Web | in the browser (localStorage, IndexedDB) of each device | in the browser (IndexedDB) | The server only delivers the app and stores no notes. |

On all systems the app also uses its browser storage: localStorage (notes, settings, own background image `nx-bg-img`) and IndexedDB (attachments as `att:<id>`, backups with figures such as number of notes/pages and checksum).

On Linux the launcher sets the permissions in `~/.local/share/nexusspace` to 700 (folders) and 600 (files) at every start, so only your user can read them. New note and attachment files are also created with 600.

**Cloud folders:** if the storage location (or a `.nx` file) is inside a synced folder such as OneDrive, iCloud, Dropbox, Google Drive or Nextcloud, the notes are also stored with that provider. Windows warns you when you choose a known cloud folder. If you do not want this, choose a local folder or turn on encryption.

## Encryption (optional)

Settings → Data → Encryption → Turn on. You choose the password (at least 8 characters).

- Method: AES-GCM with 256 bits, key derived from the password with PBKDF2-SHA256, 600,000 iterations and a random salt. Uses the Web Crypto interface of the browser or WebView2.
- Encrypted: the notes file, all new backups (content), the notes in browser storage (localStorage), `.nx` files (including attachments inside them) and the JSON export.
- The password is **not stored anywhere**. NexusSpace asks for it at start. **Forgotten password and no recovery code = lost data.**
- **Recovery code:** when you set a password, the app shows a random code once (130 bits). It is not stored. The file only holds the key once more, encrypted with this code (HKDF-SHA256, AES-GCM), so you can open your notes with the code and choose a new password. Anyone who has the code and a file of yours can read your notes. A new password or a new code makes the previous code useless for newly saved notes, older copies still open with it.
- **Emergency sheet:** a PDF or print with the code. It is created on your device and sent nowhere.
- **Hint (optional):** saved unencrypted in the notes file, in backups, `.nx` files and the JSON export.
- When you turn it on, the backups inside the app are encrypted again. You can have old backup files in the data folder deleted.

Not encrypted:
- **Attachments** as single files in the folder `Anhänge` and in browser storage (IndexedDB, `att:<id>`), so normal programs can open them.
- Your own **background image** (localStorage, `nx-bg-img`).
- **Backup figures** (time, number of notes/pages, checksum) in IndexedDB – not the content.
- Exports as PDF, PNG or Markdown (you create these to share them).
- Settings (look, Ollama address and so on).
- Copies made before you turned it on (for example older exports or cloud copies).

While NexusSpace is running, the notes are of course unencrypted in memory.

## Web version on your own server

- The page itself is static. Anyone who knows the address can open the app, but only sees **their own** (empty) data in their own browser.
- To limit access, set up name + password on the server (examples in `web/deploy/`).
- The host technically sees IP addresses and access times. The example configurations turn access logs off or discard them.
- Encryption in the browser only works over `https://` or `localhost`.
- If you run the web version publicly for others, you usually need your own privacy policy (see `web/README.md`).

## Linux service

The launcher `nexusspace.py` opens a small service **on 127.0.0.1 only**. Every request needs a random key that is created anew at each start (file readable by your user only, not visible in the process list). Browsers that may not read this file (Flatpak, Snap, default browser) get a one-time code instead, valid once and for at most 30 seconds. Foreign host names are rejected. Attachments are only opened directly if their file type is on an allow list (images, PDF, text, Office, audio/video). File names of attachments are cleaned so nothing can be written outside the attachments folder.

## Report a problem

See [SECURITY.md](SECURITY.md).
