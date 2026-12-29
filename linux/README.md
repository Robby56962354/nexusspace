# NexusSpace for Linux

NexusSpace runs in its own app window in Chromium (or Chrome, Brave, Vivaldi, Edge).
A small service on `127.0.0.1` only handles saving, backups and attachments. Needs only Python 3, no extra packages.
Without a Chromium browser, NexusSpace opens as a tab in your default browser.

## AppImage (any distribution)

```bash
chmod +x NexusSpace-*-x86_64.AppImage
./NexusSpace-*-x86_64.AppImage
```

## install.sh (app menu entry, Hyprland)

```bash
unzip NexusSpace-*-Linux.zip && cd NexusSpace-*-Linux
./install.sh                # install for your user (on Arch, missing packages via pacman)
./install.sh --hyprland     # also Hyprland: Super+N opens, Super+Shift+N as scratchpad
./install.sh --ollama       # also Ollama (local AI, test phase, Arch only), picks CUDA/ROCm automatically
./install.sh --remove       # remove – your data in ~/NexusSpace stays
```

## Data

- `~/NexusSpace/Daten/nexusspace.json` (+ `Backups/`), `~/NexusSpace/Anhaenge/` (attachments), `~/NexusSpace/Exporte/` (exports)
- Readable by your user only. Other location: `NEXUS_DATA=/path nexusspace`
- Encryption: Settings → Data → Encryption

## Options

| Variable | Effect |
|---|---|
| `NEXUS_DATA` | data folder (default `~/NexusSpace`) |
| `NEXUS_PORT` | port of the local service (default 47811) |
| `NEXUS_BROWSER` | use a specific Chromium browser |
| `NEXUS_SKIN` | force the start look: `spectrum`, `obsidian`, `paper` or `hud` |

## Hyprland

`./install.sh --hyprland` creates `~/.config/hypr/nexusspace.conf` and includes it in `hyprland.conf` (after a backup). Shortcuts already in use are replaced by free ones. `nexusspace --class` shows how Hyprland names the window.
