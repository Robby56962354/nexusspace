# Changelog

## 1.6.8
- Optional encryption with your own password (AES-256-GCM, PBKDF2) for notes, backups, browser storage, `.nx` files and JSON export.
- Windows: asks for the storage location on first start, default `%APPDATA%\NexusSpace`. Existing data from the desktop is copied over. The storage location can be changed later in the settings; warning for OneDrive.
- Ollama is only allowed on your own computer (checked by the app, the Windows program and the Linux service). Ollama is detected automatically.
- Obsidian Glass is the default look again; the storage tip no longer covers the top bar.
- Linux: Hyprland setup is now optional (`./install.sh --hyprland`), files are readable only by your own user.
- Windows program as source code in the repository (C#, .NET Framework 4.6.2, WebView2).
- Web version with examples for Netlify, Caddy and nginx including access protection.

### Security review (before publication)
- Imports and loaded files are checked before they are applied (types, IDs, colors, numbers). All values from files are safely escaped when displayed. An import no longer applies settings; a backup is created automatically beforehand.
- Attachments are only opened directly if their file type is on an allowlist (Windows, Linux). Only attachments that a note actually uses are stored.
- Links only open `http`, `https` and `mailto`, without access to the app (`noopener`).
- Content Security Policy without `unsafe-inline` for scripts (hashes, plus a nonce on Linux).
- Linux: new access key on every start, no longer visible in the process list; check whether NexusSpace is really running on the port; host check for all requests; permissions 700/600 at startup.
- Ollama bridge (Windows, Linux): only port 11434 and `/api/`, no redirects, no proxy.
- Storage errors are shown instead of being swallowed. Unreadable data at startup is kept instead of being overwritten.
- When encryption is turned on: option to delete old unencrypted backups (and on Windows the old desktop copy).
- Windows: warning for all known cloud folders. `Install.bat` only copies the program files.
- Linux: `install.sh` with `umask 077`, packages only after confirmation.
- Web examples (Netlify, Caddy, nginx): security headers including CSP `frame-ancestors 'none'` on all pages.
- Build: Actions pinned to fixed commits, NuGet lock file, `SHA256SUMS.txt` for every release.
- Documentation: complete information on what remains unencrypted and when network connections do occur; full OFL license text for Rajdhani.

### Follow-up fixes
- Content is never truncated anymore when loading/importing (text, HTML, folders, strokes, attachments, links). Unknown fields are kept. If invalid entries are skipped, the app warns and saves the unchanged original. JSON export warns if attachments over 60 MB do not fit.
- Windows: the old desktop copy is only offered for removal if every file is verifiably present in the new storage location, and is then moved to the recycle bin. Never if the storage location is inside the old folder. Migration now also copies `Exporte`. Attachment IDs as in the app (`A–Z a–z 0–9 _ -`).
- Linux/Hyprland: fixed start file so the window rule works under Wayland (verified: app ID `chrome-…nexusspace-start.html-Default`).
- Windows: a file only counts as migrated if it exists in the current storage location. If Windows cannot move the old desktop copy to the recycle bin, it asks before deleting it permanently.
- Saved originals in browser storage are encrypted as well when encryption is turned on, and the app offers to delete them.
- An extra `nxenc` field in a file no longer locks the app.
- The “Storage full” warning stays visible until you tap it.
