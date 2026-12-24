# NexusSpace

An infinite whiteboard for notes, linked tasks, thought bubbles and A4 folders.
Runs **locally** on Windows and Linux or as a **web app on your own server**. No cloud, no account, no telemetry.

![NexusSpace in the default Obsidian Glass look](docs/screenshot.png)

## Download

- **Windows:** [NexusSpace-1.6.8-Windows.zip](https://github.com/Robby56962354/nexusspace/releases/download/v1.6.8/NexusSpace-1.6.8-Windows.zip)
- **Web:** [NexusSpace-1.6.8-Web.zip](https://github.com/Robby56962354/nexusspace/releases/download/v1.6.8/NexusSpace-1.6.8-Web.zip)
- **Arch Linux:** [NexusSpace-1.6.8-Linux.zip](https://github.com/Robby56962354/nexusspace/releases/download/v1.6.8/NexusSpace-1.6.8-Linux.zip)

## Features

- Notes, categories, linked tasks (Start → 1 → 2 → End), deadlines and importance
- A4 folders with Markdown, a folder shelf, search across all pages, timeline
- Drawing, handwriting pen, stickers, attachments; drag emails (.eml) onto the board
- Export as PDF, PNG, Markdown or JSON; `.nx` file to sync between devices
- Three looks: **Obsidian Glass** (default), Paper and HUD – under Settings → Skin
- **Optional encryption** with your own password (AES-256)
- AI assistance via [Ollama](https://ollama.com) – only on your own computer (beta)

## Installation

Ready-made packages are available under **Releases**.

| System | Package | Short version |
|---|---|---|
| **Windows 10/11** (default) | `NexusSpace-<version>-Windows.zip` | Unzip, double-click `Install.bat`. Requires the WebView2 Runtime (included in Windows 11). |
| **Linux (Arch)** | `NexusSpace-<version>-Linux.zip` | Unzip, run `./install.sh`. With Hyprland: `./install.sh --hyprland`. See [linux/README.md](linux/README.md). |
| **Web / iPad** | `NexusSpace-<version>-Web.zip` or the `web/` folder | Publish on your own server or on Netlify. See [web/README.md](web/README.md). |

**Verify your download:** Every release includes `SHA256SUMS.txt`. Compare the checksum of your ZIP file with it:
Windows `certutil -hashfile NexusSpace-<version>-Windows.zip SHA256`, Linux `sha256sum -c SHA256SUMS.txt --ignore-missing`.

Windows may show a SmartScreen warning for unknown programs (“More info” → “Run anyway”) because the `.exe` is not signed. If you don't trust the file, build it yourself (see below).

## Privacy at a glance

- Your notes stay on your device. The app does not load third-party content and does not send notes to the internet. Exceptions: links open in your browser, the web version loads the app from your own server, and `install.sh --ollama` downloads Ollama. Details in [PRIVACY.md](PRIVACY.md).
- On first start, Windows asks where to store your notes (default: `%APPDATA%\NexusSpace`).
- Turn on encryption: Settings → Encryption. Without the password, the data cannot be recovered.
- Details: [PRIVACY.md](PRIVACY.md)

## Repository layout

```
app/NexusSpace.html     the app (one file: HTML, CSS, JavaScript) – source for all platforms
windows/                C# program (WebView2 window, saving, attachments, Ollama bridge)
linux/                  Python launcher (local service on 127.0.0.1 only) + install.sh (+ Hyprland)
web/                    web version (built from app/) + examples for Netlify, Caddy, nginx
tools/build.py          builds web/index.html and the release ZIPs
```

## Building it yourself

```bash
# Generate the web version (after every change to app/NexusSpace.html)
python3 tools/build.py

# Windows program (Windows, Linux or macOS with .NET SDK 8)
dotnet build windows -c Release

# all release ZIPs + dist/SHA256SUMS.txt
python3 tools/build.py --release
```

## License

MIT – see [LICENSE](LICENSE). Third-party components: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
