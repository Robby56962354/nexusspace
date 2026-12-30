<img src="docs/readme/nexusspace-en.gif" width="100%" alt="NexusSpace in motion: notes, tiles, folders and looks">

<h1 align="center">NexusSpace</h1>

<h3 align="center">Your head is full. Your board has room.</h3>

<p align="center">NexusSpace is an endless whiteboard for notes, tasks and long texts.<br>Double click, start typing and draw a line to whatever belongs together.<br>Everything stays on your computer. No account, no cloud, no telemetry.</p>

<div align="center">

**English** · [Deutsch](README.de.md)

</div>

<p align="center"><b>Newest version</b></p>

<p align="center">
<a href="https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Windows-Setup.exe"><img src="docs/readme/version-windows-en.svg" width="205" alt="Download the setup for Windows"></a>
<a href="https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Linux-x86_64.AppImage"><img src="docs/readme/version-linux-en.svg" width="205" alt="Download the AppImage for Linux"></a>
<a href="https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Arch-Linux.zip"><img src="docs/readme/version-arch-en.svg" width="205" alt="Download the package for Arch Linux"></a>
<a href="https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Web.zip"><img src="docs/readme/version-web-en.svg" width="205" alt="Download the web version"></a>
</p>

<p align="center"><sub>These buttons always give you the newest version. There is also a <a href="https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Windows-portable.zip">portable version for Windows</a>, <a href="https://github.com/Robby56962354/nexusspace/releases/latest/download/SHA256SUMS.txt">checksums</a> and a list of <a href="CHANGELOG.md">what is new</a>.</sub></p>

<img src="docs/readme/line.svg" width="100%" alt="">

## Install on Windows

### With a double click

<img src="docs/readme/windows-setup-en.gif" width="100%" alt="Open the setup on Windows, allow it, install it and start NexusSpace">

1. [Download the setup](https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Windows-Setup.exe).
2. Open the file. You do not need administrator rights.
3. Follow the steps and start NexusSpace.

### With PowerShell

<img src="docs/readme/windows-powershell-en.gif" width="100%" alt="Download the setup with PowerShell, check it and install it">

Open PowerShell and paste these lines:

```powershell
# 1. Download the setup
$setup = "$env:USERPROFILE\Downloads\NexusSpace-Setup.exe"
Invoke-WebRequest "https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Windows-Setup.exe" -OutFile $setup -UseBasicParsing

# 2. Show the checksum and compare it with SHA256SUMS.txt
Get-FileHash $setup

# 3. Start the installation
Start-Process $setup
```

> [!NOTE]
> **Windows may call the app unsafe.** That happens because the file is not signed. Click “More info” and then “Run anyway”. If you have doubts, upload the file to [VirusTotal](https://www.virustotal.com) first and look at the result.

NexusSpace runs on Windows 10 and 11 and needs the WebView2 Runtime, which Windows 11 already includes. If you do not want to install anything, take the [portable version](https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Windows-portable.zip), unzip it and start `NexusSpace.exe`.

<img src="docs/readme/line.svg" width="100%" alt="">

## Linux

Download the [AppImage](https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Linux-x86_64.AppImage), make it executable and start it. It runs on any distribution, needs Python 3 and works best with Chromium.

<img src="docs/readme/linux-en.gif" width="100%" alt="Make the AppImage executable, start it and set up NexusSpace">

```bash
chmod +x NexusSpace-Linux-x86_64.AppImage
./NexusSpace-Linux-x86_64.AppImage
```

## Arch Linux

Arch has a [package of its own](https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Arch-Linux.zip) with an entry in your app menu and, if you like, shortcuts for Hyprland.

<img src="docs/readme/arch-en.gif" width="100%" alt="Unpack the package for Arch Linux, install it and open NexusSpace">

```bash
unzip NexusSpace-Arch-Linux.zip
cd NexusSpace-*-Linux
./install.sh             # with Hyprland: ./install.sh --hyprland
```

More about it in [linux/README.md](linux/README.md).

## Updates

From version 1.7.4 on, NexusSpace can update itself on Windows and Linux. It asks you once whether it may look for updates. If you agree, it looks on GitHub at most once a day. “Update now” backs up your notes, installs the new version and opens NexusSpace again. The portable version and the web version are replaced by hand.

## Web

The [web version](https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Web.zip) is a finished page without a database. This is how you try it on your own computer:

<img src="docs/readme/web-en.gif" width="100%" alt="Unpack the web version, start it and open it in the browser">

```bash
unzip NexusSpace-Web.zip
cd NexusSpace-*-Web
python3 -m http.server 8080 --bind 127.0.0.1
```

Now open `http://localhost:8080` in your browser.

**You want it on the internet?** Unpack the file and drag the folder onto [Netlify Drop](https://app.netlify.com/drop). After a moment you get your own address. If you run your own server, you will find ready examples for Caddy and nginx with name and password in [web/README.md](web/README.md). Your notes stay in the browser either way and never reach the server.

<img src="docs/readme/line.svg" width="100%" alt="">

## What else it can do

* Due dates, importance and a timeline across all pages
* Drawing, stickers, attachments and emails you drop onto the board
* Export as PDF, PNG, Markdown or JSON
* Encryption with your own password (AES 256), if you want it
* English and German
* Help from [Ollama](https://ollama.com), only on your own computer (test phase)

## Your data

Your notes stay on your device, and Windows asks on the first start where to keep them. If you turn on encryption, keep the recovery code safe. With it you can choose a new password if you forget the old one. Without password and code nobody can open your notes, not even me. All details are in [PRIVACY.md](PRIVACY.md).

<details>
<summary><b>Build it yourself</b></summary>

<br>

The whole app lives in `app/src/NexusSpace.html`. This is how it becomes the finished packages:

```bash
# Build both languages and the web version
python3 tools/build.py

# Windows program, needs the .NET SDK 8
dotnet build windows -c Release

# All packages and checksums, needs makensis and appimagetool
python3 tools/build.py --release
```

</details>

<img src="docs/readme/line.svg" width="100%" alt="">

<a href="https://github.com/Robby56962354"><img src="docs/readme/developer-en.png" width="100%" alt="An app by Robby56962354"></a>

<p align="center"><sub><a href="LICENSE">MIT license</a> · <a href="PRIVACY.md">Privacy</a> · <a href="SECURITY.md">Security</a> · <a href="CHANGELOG.md">Changes</a> · <a href="THIRD-PARTY-NOTICES.md">Third party parts</a></sub></p>
