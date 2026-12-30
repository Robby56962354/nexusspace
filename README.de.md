<img src="docs/readme/nexusspace-de.gif" width="100%" alt="NexusSpace in Bewegung: Notizen, Kacheln, Mappen und Designs">

<h1 align="center">NexusSpace</h1>

<h3 align="center">Dein Kopf ist voll. Dein Board hat Platz.</h3>

<p align="center">NexusSpace ist ein endloses Whiteboard für Notizen, Aufgaben und lange Texte.<br>Du klickst doppelt, schreibst los und ziehst eine Linie zu dem, was dazugehört.<br>Alles bleibt auf deinem Rechner. Kein Konto, keine Cloud, keine Telemetrie.</p>

<div align="center">

[English](README.md) · **Deutsch**

</div>

<p align="center"><b>Neueste Version</b></p>

<p align="center">
<a href="https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Windows-Setup.exe"><img src="docs/readme/version-windows-de.svg" width="205" alt="Setup für Windows herunterladen"></a>
<a href="https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Linux-x86_64.AppImage"><img src="docs/readme/version-linux-de.svg" width="205" alt="AppImage für Linux herunterladen"></a>
<a href="https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Arch-Linux.zip"><img src="docs/readme/version-arch-de.svg" width="205" alt="Paket für Arch Linux herunterladen"></a>
<a href="https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Web.zip"><img src="docs/readme/version-web-de.svg" width="205" alt="Webversion herunterladen"></a>
</p>

<p align="center"><sub>Über diese Knöpfe bekommst du immer die neueste Version. Es gibt auch eine <a href="https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Windows-portable.zip">portable Version für Windows</a>, <a href="https://github.com/Robby56962354/nexusspace/releases/latest/download/SHA256SUMS.txt">Prüfsummen</a> und eine Liste mit <a href="CHANGELOG.md">allen Neuerungen</a>.</sub></p>

<img src="docs/readme/line.svg" width="100%" alt="">

## Auf Windows installieren

### Mit Doppelklick

<img src="docs/readme/windows-setup-en.gif" width="100%" alt="Setup unter Windows öffnen, zulassen, installieren und NexusSpace starten">

1. [Lade das Setup herunter](https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Windows-Setup.exe).
2. Öffne die Datei. Administratorrechte brauchst du nicht.
3. Folge den Schritten und starte NexusSpace.

### Mit PowerShell

<img src="docs/readme/windows-powershell-en.gif" width="100%" alt="Setup mit PowerShell herunterladen, prüfen und installieren">

Öffne PowerShell und füge diese Zeilen ein:

```powershell
# 1. Setup herunterladen
$setup = "$env:USERPROFILE\Downloads\NexusSpace-Setup.exe"
Invoke-WebRequest "https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Windows-Setup.exe" -OutFile $setup -UseBasicParsing

# 2. Prüfsumme anzeigen und mit SHA256SUMS.txt vergleichen
Get-FileHash $setup

# 3. Installation starten
Start-Process $setup
```

> [!NOTE]
> **Windows nennt die App vielleicht unsicher.** Das liegt daran, dass die Datei nicht signiert ist. Klicke auf „Weitere Informationen“ und dann auf „Trotzdem ausführen“. Wenn du Bedenken hast, lade die Datei vorher bei [VirusTotal](https://www.virustotal.com) hoch und sieh dir das Ergebnis an.

NexusSpace läuft auf Windows 10 und 11 und braucht die WebView2 Runtime, die bei Windows 11 schon dabei ist. Wenn du nichts installieren willst, nimm die [portable Version](https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Windows-portable.zip), entpacke sie und starte `NexusSpace.exe`.

<img src="docs/readme/line.svg" width="100%" alt="">

## Linux

Lade das [AppImage](https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Linux-x86_64.AppImage) herunter, mach es ausführbar und starte es. Es läuft auf jeder Distribution, braucht Python 3 und läuft am besten mit Chromium.

<img src="docs/readme/linux-de.gif" width="100%" alt="AppImage ausführbar machen, starten und NexusSpace einrichten">

```bash
chmod +x NexusSpace-Linux-x86_64.AppImage
./NexusSpace-Linux-x86_64.AppImage
```

## Arch Linux

Für Arch gibt es ein [eigenes Paket](https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Arch-Linux.zip) mit Eintrag im App Menü und auf Wunsch mit Tastenkürzeln für Hyprland.

<img src="docs/readme/arch-de.gif" width="100%" alt="Paket für Arch Linux entpacken, installieren und NexusSpace öffnen">

```bash
unzip NexusSpace-Arch-Linux.zip
cd NexusSpace-*-Linux
./install.sh             # mit Hyprland: ./install.sh --hyprland
```

Mehr dazu steht in [linux/LIESMICH.md](linux/LIESMICH.md).

## Updates

Ab Version 1.7.4 kann sich NexusSpace unter Windows und Linux selbst aktualisieren. Es fragt dich einmal, ob es nach Updates suchen darf. Stimmst du zu, sieht es höchstens einmal am Tag auf GitHub nach. „Jetzt aktualisieren“ sichert deine Notizen, installiert die neue Version und öffnet NexusSpace wieder. Die portable Version und die Webversion ersetzt du von Hand.

## Web

Die [Webversion](https://github.com/Robby56962354/nexusspace/releases/latest/download/NexusSpace-Web.zip) ist eine fertige Seite ohne Datenbank. So probierst du sie auf deinem eigenen Rechner aus:

<img src="docs/readme/web-de.gif" width="100%" alt="Webversion entpacken, starten und im Browser öffnen">

```bash
unzip NexusSpace-Web.zip
cd NexusSpace-*-Web
python3 -m http.server 8080 --bind 127.0.0.1
```

Öffne jetzt `http://localhost:8080` in deinem Browser.

**Du willst sie im Internet haben?** Entpacke die Datei und zieh den Ordner auf [Netlify Drop](https://app.netlify.com/drop). Kurz darauf bekommst du deine eigene Adresse. Wenn du einen eigenen Server hast, findest du fertige Beispiele für Caddy und nginx mit Name und Passwort in [web/LIESMICH.md](web/LIESMICH.md). Deine Notizen bleiben so oder so im Browser und kommen nie auf den Server.

<img src="docs/readme/line.svg" width="100%" alt="">

## Was es noch kann

* Fristen, Wichtigkeit und eine Zeitlinie über alle Seiten
* Zeichnen, Sticker, Anhänge und Mails, die du aufs Board ziehst
* Ausgabe als PDF, PNG, Markdown oder JSON
* Verschlüsselung mit eigenem Passwort (AES 256), wenn du willst
* Englisch und Deutsch
* Hilfe von [Ollama](https://ollama.com), nur auf deinem eigenen Rechner (Testphase)

## Deine Daten

Deine Notizen bleiben auf deinem Gerät, und Windows fragt dich beim ersten Start nach dem Speicherort. Wenn du die Verschlüsselung einschaltest, bewahre den Wiederherstellungscode gut auf. Damit legst du ein neues Passwort fest, falls du das alte vergisst. Ohne Passwort und Code kann niemand deine Notizen öffnen, auch ich nicht. Alles Weitere steht in [DATENSCHUTZ.md](DATENSCHUTZ.md).

<details>
<summary><b>Selbst bauen</b></summary>

<br>

Die ganze App steckt in `app/src/NexusSpace.html`. So werden daraus die fertigen Pakete:

```bash
# Beide Sprachen und die Webversion bauen
python3 tools/build.py

# Windows Programm, braucht das .NET SDK 8
dotnet build windows -c Release

# Alle Pakete und Prüfsummen, braucht makensis und appimagetool
python3 tools/build.py --release
```

</details>

<img src="docs/readme/line.svg" width="100%" alt="">

<a href="https://github.com/Robby56962354"><img src="docs/readme/developer-de.png" width="100%" alt="Eine App von Robby56962354"></a>

<p align="center"><sub><a href="LICENSE">MIT Lizenz</a> · <a href="DATENSCHUTZ.md">Datenschutz</a> · <a href="SECURITY.md">Sicherheit</a> · <a href="CHANGELOG.md">Änderungen</a> · <a href="THIRD-PARTY-NOTICES.md">Fremde Bestandteile</a></sub></p>
