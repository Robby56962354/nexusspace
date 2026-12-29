<img src="assets/logo.svg" width="96" alt="NexusSpace logo">

# NexusSpace

**English** · [Deutsch](README.de.md)

Infinite whiteboard for notes, connected tasks, thought bubbles and A4 folders.
Runs **locally** on Windows and Linux or as a **web app on your own server**. No cloud, no account, no telemetry.

![NexusSpace in the default look Spectrum](docs/screenshot.png)

## Features

- Notes, categories, connected tasks (Start → 1. → 2. → End), due dates and importance
- A4 folders with Markdown, folder shelf, search across all pages, timeline
- Drawing, letter pen, stickers, attachments, drop emails (.eml) onto the board
- Export as PDF, PNG, Markdown or JSON; `.nx` file to sync between devices
- Four looks: **Spectrum** (default), Obsidian glass, Paper and HUD – Settings → General
- **Optional encryption** with your own password (AES-256)
- Setup on first start: choose look, effects and tools yourself; a speed check names what slows the app down
- English and German – German is only loaded when you select it
- AI help through [Ollama](https://ollama.com) – only on your own computer (test phase)

## Install

Ready-made packages are under **Releases**.

| System | Package | How |
|---|---|---|
| **Windows 10/11** | `NexusSpace-<version>-Windows-Setup.exe` | Double-click. No administrator rights, with uninstaller. Needs the WebView2 Runtime (included in Windows 11). |
| Windows without installing | `NexusSpace-<version>-Windows-portable.zip` | Unzip, start `NexusSpace.exe`. |
| **Linux (any)** | `NexusSpace-<version>-x86_64.AppImage` | Make it executable, start it. Needs Python 3, works best with Chromium. |
| **Linux (Arch, Hyprland)** | `NexusSpace-<version>-Linux.zip` | Unzip, `./install.sh`. With Hyprland: `./install.sh --hyprland`. See [linux/README.md](linux/README.md). |
| **Web / iPad** | `NexusSpace-<version>-Web.zip` or the folder `web/` | Publish on your own server or Netlify. See [web/README.md](web/README.md). |

**Check the download:** every release includes `SHA256SUMS.txt`. Compare the checksum of your file:
Windows `certutil -hashfile NexusSpace-<version>-Windows-Setup.exe SHA256`, Linux `sha256sum -c SHA256SUMS.txt --ignore-missing`.

Windows may show SmartScreen (“More info” → “Run anyway”), because the files are not signed. If you do not trust them, build them yourself (see below).

## Privacy in short

- Your notes stay on your device. The app loads nothing from other servers and sends no notes to the internet. Exceptions: links open in your browser, the web version loads the app from your own server, and `install.sh --ollama` downloads Ollama.
- Windows asks for the storage location on first start (default: `%APPDATA%\NexusSpace`).
- Turn on encryption: Settings → Data → Encryption. Without the password the data cannot be recovered.
- Details: [PRIVACY.md](PRIVACY.md)

## Repository layout

```
app/src/NexusSpace.html the app (HTML, CSS, JavaScript) – source for all systems, texts as ⟦English¦Deutsch⟧
app/                    built: NexusSpace.html (English), NexusSpace.de.html (German)
windows/                C# program (WebView2 window, saving, attachments, Ollama bridge) + installer (NSIS)
linux/                  Python launcher (local service on 127.0.0.1 only) + install.sh (+ Hyprland) + AppImage
web/                    web version (built from app/) + examples for Netlify, Caddy, nginx
tools/build.py          builds both languages, the web version and the packages
```

## Build it yourself

```bash
# After every change to app/src/NexusSpace.html
python3 tools/build.py

# Windows program (Windows, Linux or macOS with .NET SDK 8)
dotnet build windows -c Release

# All packages + dist/SHA256SUMS.txt (installer needs makensis, AppImage needs appimagetool)
python3 tools/build.py --release
```

## License

MIT – see [LICENSE](LICENSE). Third-party parts: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
