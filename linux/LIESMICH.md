# NexusSpace für Linux

NexusSpace läuft als eigenes App-Fenster in Chromium (oder Chrome, Brave, Vivaldi, Edge).
Ein kleiner Dienst nur auf `127.0.0.1` übernimmt Speichern, Backups und Anhänge. Nur Python 3 nötig, keine weiteren Pakete.
Ohne Chromium-Browser öffnet sich NexusSpace als Tab im Standard-Browser.

## AppImage (alle Distributionen)

```bash
chmod +x NexusSpace-*-x86_64.AppImage
./NexusSpace-*-x86_64.AppImage
```

## install.sh (Eintrag im Startmenü, Hyprland)

```bash
unzip NexusSpace-*-Linux.zip && cd NexusSpace-*-Linux
./install.sh                # App für deinen Benutzer installieren (fehlende Pakete per pacman)
./install.sh --hyprland     # zusätzlich Hyprland: Super+N öffnen, Super+Umschalt+N als Scratchpad
./install.sh --ollama       # zusätzlich Ollama (lokale KI, Testphase), wählt CUDA/ROCm automatisch
./install.sh --remove       # entfernen – deine Daten in ~/NexusSpace bleiben
```

Außerhalb von Arch nennt `install.sh` fehlende Pakete, installieren musst du sie selbst.

## Daten

- `~/NexusSpace/Daten/nexusspace.json` (+ `Backups/`), `~/NexusSpace/Anhaenge/`, `~/NexusSpace/Exporte/`
- Nur für deinen Benutzer lesbar. Anderer Ort: `NEXUS_DATA=/pfad nexusspace`
- Verschlüsselung: Einstellungen → Daten → Verschlüsselung

## Optionen

| Variable | Wirkung |
|---|---|
| `NEXUS_DATA` | Datenordner (Standard `~/NexusSpace`) |
| `NEXUS_PORT` | Port des lokalen Dienstes (Standard 47811) |
| `NEXUS_BROWSER` | bestimmten Chromium-Browser verwenden |
| `NEXUS_SKIN` | Start-Look erzwingen: `spectrum`, `obsidian`, `paper` oder `hud` |

## Hyprland

`./install.sh --hyprland` legt `~/.config/hypr/nexusspace.conf` an und bindet sie in `hyprland.conf` ein (vorher wird eine Sicherung angelegt). Belegte Tastenkürzel werden erkannt und durch freie ersetzt. `nexusspace --class` zeigt, wie Hyprland das Fenster nennt.
