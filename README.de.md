<img src="assets/logo.svg" width="96" alt="NexusSpace-Logo">

# NexusSpace

[English](README.md) · **Deutsch**

Unendliches Whiteboard für Notizen, verbundene Aufgaben, Gedanken-Blasen und A4-Mappen.
Läuft **lokal** auf Windows und Linux oder als **Web-App auf deinem eigenen Server**. Keine Cloud, kein Konto, keine Telemetrie.

![NexusSpace im Standard-Look Spektrum](docs/screenshot.png)

## Funktionen

- Notizen, Kategorien, verbundene Aufgaben (Start → 1. → 2. → Ende), Fristen und Wichtigkeit
- A4-Mappen mit Markdown, Ordner-Fach, Suche über alle Seiten, Zeitlinie
- Zeichnen, Buchstaben-Stift, Sticker, Anhänge, E-Mails (.eml) aufs Board ziehen
- Export als PDF, PNG, Markdown oder JSON; `.nx`-Datei zum Abgleich zwischen Geräten
- Vier Looks: **Spektrum** (Standard), Obsidian-Glas, Papier und HUD – unter Einstellungen → Allgemein
- **Optionale Verschlüsselung** mit eigenem Passwort (AES-256)
- Einrichtung beim ersten Start: Aussehen, Effekte und Werkzeuge selbst wählen; Leistungsprüfung nennt, was bremst
- Englisch und Deutsch – Deutsch wird nur geladen, wenn du es auswählst
- KI-Hilfe über [Ollama](https://ollama.com) – nur auf dem eigenen Rechner (Testphase)

## Installieren

Fertige Pakete gibt es unter **Releases**.

| System | Paket | Kurz |
|---|---|---|
| **Windows 10/11** | `NexusSpace-<Version>-Windows-Setup.exe` | Doppelklicken. Ohne Administratorrechte, mit Deinstallation. Braucht die WebView2-Runtime (bei Windows 11 dabei). |
| Windows ohne Installation | `NexusSpace-<Version>-Windows-portable.zip` | Entpacken, `NexusSpace.exe` starten. |
| **Linux (alle)** | `NexusSpace-<Version>-x86_64.AppImage` | Ausführbar machen, starten. Braucht Python 3, am besten mit Chromium. |
| **Linux (Arch, Hyprland)** | `NexusSpace-<Version>-Linux.zip` | Entpacken, `./install.sh`. Mit Hyprland: `./install.sh --hyprland`. Siehe [linux/LIESMICH.md](linux/LIESMICH.md). |
| **Web / iPad** | `NexusSpace-<Version>-Web.zip` oder Ordner `web/` | Auf einem eigenen Server oder Netlify veröffentlichen. Siehe [web/LIESMICH.md](web/LIESMICH.md). |

**Download prüfen:** Zu jedem Release gehört `SHA256SUMS.txt`. Vergleiche die Prüfsumme deiner Datei damit:
Windows `certutil -hashfile NexusSpace-<Version>-Windows-Setup.exe SHA256`, Linux `sha256sum -c SHA256SUMS.txt --ignore-missing`.

Windows meldet bei unbekannten Programmen evtl. SmartScreen („Weitere Informationen“ → „Trotzdem ausführen“), weil die `.exe` nicht signiert ist. Wer der Datei nicht traut, baut sie selbst (siehe unten).

## Datenschutz in Kürze

- Deine Notizen bleiben auf deinem Gerät. Die App lädt keine fremden Inhalte nach und sendet keine Notizen ins Internet. Ausnahmen: Links öffnen sich im Browser, die Web-Version lädt die App von deinem eigenen Server, und `install.sh --ollama` lädt Ollama herunter. Details in [DATENSCHUTZ.md](DATENSCHUTZ.md).
- Windows fragt beim ersten Start nach dem Speicherort (Standard: `%APPDATA%\NexusSpace`).
- Verschlüsselung einschalten: Einstellungen → Verschlüsselung. Ohne Passwort sind die Daten nicht wiederherstellbar.
- Details: [DATENSCHUTZ.md](DATENSCHUTZ.md)

## Aufbau des Repositorys

```
app/src/NexusSpace.html die App (HTML, CSS, JavaScript) – Quelle für alle Systeme, Texte als ⟦English¦Deutsch⟧
app/                    gebaut: NexusSpace.html (Englisch), NexusSpace.de.html (Deutsch)
windows/                C#-Programm (WebView2-Fenster, Speichern, Anhänge, Ollama-Brücke) + Installer (NSIS)
linux/                  Python-Starter (lokaler Dienst nur auf 127.0.0.1) + install.sh (+ Hyprland) + AppImage
web/                    Web-Version (wird aus app/ gebaut) + Beispiele für Netlify, Caddy, nginx
tools/build.py          baut beide Sprachen, die Web-Version und die Pakete
```

## Selbst bauen

```bash
# Web-Version erzeugen (nach jeder Änderung an app/src/NexusSpace.html)
python3 tools/build.py

# Windows-Programm (Windows, Linux oder macOS mit .NET SDK 8)
dotnet build windows -c Release

# alle Pakete + dist/SHA256SUMS.txt (Installer braucht makensis, AppImage braucht appimagetool)
python3 tools/build.py --release
```

## Lizenz

MIT – siehe [LICENSE](LICENSE). Fremde Bestandteile: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
