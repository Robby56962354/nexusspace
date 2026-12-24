# NexusSpace

Unendliches Whiteboard für Notizen, verbundene Aufgaben, Gedanken-Blasen und A4-Mappen.
Läuft **lokal** auf Windows und Linux oder als **Web-App auf deinem eigenen Server**. Keine Cloud, kein Konto, keine Telemetrie.

![NexusSpace im Standard-Look Obsidian-Glas](docs/screenshot.png)

## Funktionen

- Notizen, Kategorien, verbundene Aufgaben (Start → 1. → 2. → Ende), Fristen und Wichtigkeit
- A4-Mappen mit Markdown, Ordner-Fach, Suche über alle Seiten, Zeitlinie
- Zeichnen, Buchstaben-Stift, Sticker, Anhänge, E-Mails (.eml) aufs Board ziehen
- Export als PDF, PNG, Markdown oder JSON; `.nx`-Datei zum Abgleich zwischen Geräten
- Drei Looks: **Obsidian-Glas** (Standard), Papier und HUD – unter Einstellungen → Skin
- **Optionale Verschlüsselung** mit eigenem Passwort (AES-256)
- KI-Hilfe über [Ollama](https://ollama.com) – nur auf dem eigenen Rechner (Testphase)

## Installieren

Es gibt noch kein Release. Bis dahin gilt der Quellcode in diesem Repository. Fertige Pakete kommen später unter **Releases**.

| System | Paket | Kurz |
|---|---|---|
| **Windows 10/11** (Standard) | `NexusSpace-<Version>-Windows.zip` | Entpacken, `Installieren.bat` doppelklicken. Braucht die WebView2-Runtime (bei Windows 11 dabei). |
| **Linux (Arch)** | `NexusSpace-<Version>-Linux.zip` | Entpacken, `./install.sh`. Mit Hyprland: `./install.sh --hyprland`. Siehe [linux/LIESMICH.md](linux/LIESMICH.md). |
| **Web / iPad** | `NexusSpace-<Version>-Web.zip` oder Ordner `web/` | Auf einem eigenen Server oder Netlify veröffentlichen. Siehe [web/LIESMICH.md](web/LIESMICH.md). |

**Download prüfen:** Sobald es ein Release gibt, gehört `SHA256SUMS.txt` dazu. Vergleiche die Prüfsumme deiner ZIP-Datei damit:
Windows `certutil -hashfile NexusSpace-<Version>-Windows.zip SHA256`, Linux `sha256sum -c SHA256SUMS.txt --ignore-missing`.

Windows meldet bei unbekannten Programmen evtl. SmartScreen („Weitere Informationen“ → „Trotzdem ausführen“), weil die `.exe` nicht signiert ist. Wer der Datei nicht traut, baut sie selbst (siehe unten).

## Datenschutz in Kürze

- Deine Notizen bleiben auf deinem Gerät. Die App lädt keine fremden Inhalte nach und sendet keine Notizen ins Internet. Ausnahmen: Links öffnen sich im Browser, die Web-Version lädt die App von deinem eigenen Server, und `install.sh --ollama` lädt Ollama herunter. Details in [DATENSCHUTZ.md](DATENSCHUTZ.md).
- Windows fragt beim ersten Start nach dem Speicherort (Standard: `%APPDATA%\NexusSpace`).
- Verschlüsselung einschalten: Einstellungen → Verschlüsselung. Ohne Passwort sind die Daten nicht wiederherstellbar.
- Details: [DATENSCHUTZ.md](DATENSCHUTZ.md)

## Aufbau des Repositorys

```
app/NexusSpace.html     die App (eine Datei: HTML, CSS, JavaScript) – Quelle für alle Systeme
windows/                C#-Programm (WebView2-Fenster, Speichern, Anhänge, Ollama-Brücke)
linux/                  Python-Starter (lokaler Dienst nur auf 127.0.0.1) + install.sh (+ Hyprland)
web/                    Web-Version (wird aus app/ gebaut) + Beispiele für Netlify, Caddy, nginx
tools/build.py          baut web/index.html und die Release-ZIPs
```

## Selbst bauen

```bash
# Web-Version erzeugen (nach jeder Änderung an app/NexusSpace.html)
python3 tools/build.py

# Windows-Programm (Windows, Linux oder macOS mit .NET SDK 8)
dotnet build windows -c Release

# alle Release-ZIPs + dist/SHA256SUMS.txt
python3 tools/build.py --release
```

## Lizenz

MIT – siehe [LICENSE](LICENSE). Fremde Bestandteile: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
