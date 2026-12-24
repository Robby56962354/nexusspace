# NexusSpace for Linux (Arch)

NexusSpace runs as its own app window in Chromium (or Chrome, Brave, Vivaldi, Edge).
A small service on `127.0.0.1` only handles saving, backups and attachments. Python standard library only.

## Installation

```bash
unzip NexusSpace-*-Linux.zip && cd NexusSpace-*-Linux
./install.sh                # install the app for your user (missing packages via pacman)
./install.sh --hyprland     # additionally Hyprland: Super+N opens it, Super+Shift+N as scratchpad
./install.sh --ollama       # additionally Ollama (local AI, beta), picks CUDA/ROCm automatically
./install.sh --remove       # remove – your data in ~/NexusSpace is kept
```

Other distributions: `install.sh` uses `pacman`. Otherwise install `python3`, `chromium`, `xdg-utils` and `libnotify` yourself and start `./nexusspace.py`.

## Data

- `~/NexusSpace/Daten/nexusspace.json` (+ `Backups/`), `~/NexusSpace/Anhaenge/`, `~/NexusSpace/Exporte/`
- Readable only by your user. Different location: `NEXUS_DATA=/path nexusspace`
- Encryption: Settings → Encryption

## Options

| Variable | Effect |
|---|---|
| `NEXUS_DATA` | data folder (default `~/NexusSpace`) |
| `NEXUS_PORT` | port of the local service (default 47811) |
| `NEXUS_BROWSER` | use a specific Chromium browser |
| `NEXUS_SKIN` | force the starting look: `obsidian`, `paper` or `hud` |

## Hyprland

`./install.sh --hyprland` creates `~/.config/hypr/nexusspace.conf` and includes it in `hyprland.conf` (a backup is made first). Shortcuts that are already taken are detected and replaced with free ones. `nexusspace --class` shows how Hyprland names the window.
