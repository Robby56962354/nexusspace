# Datenschutz und Datensicherheit

[English](PRIVACY.md) · **Deutsch**

Stand: Version 1.7.4 Alpha

## Was NexusSpace **nicht** tut

- Keine Konten, keine Anmeldung bei Dritten, keine Werbung, keine Telemetrie, keine Absturzberichte.
- Keine Schriften, Skripte oder Bilder aus dem Internet. Alles steckt in der App-Datei.
- Die App baut von sich aus keine Verbindung ins Internet auf, außer für die Suche nach Updates, wenn du sie erlaubst (siehe unten). Die optionale KI über Ollama ist **nur zum eigenen Rechner** erlaubt (`127.0.0.1` / `localhost`, Port 11434). Andere Adressen werden abgelehnt.

Ausnahmen, bei denen doch Daten übers Netz gehen:
- **Suche nach Updates (Windows und Linux, nur wenn du Ja sagst):** Die App fragt beim Start einmal. Stimmst du zu, liest sie höchstens einmal am Tag eine kleine Datei von der Release-Seite auf GitHub, und wenn du auf „Jetzt suchen“ klickst. Klickst du auf „Jetzt aktualisieren“, lädt sie die neue Version von dort. GitHub sieht dabei wie bei jedem Download deine IP-Adresse und den Programmnamen „NexusSpace“. Notizen, Version oder eine Kennung werden nicht gesendet. Abschalten kannst du das in Einstellungen → Allgemein. Installiert werden nur Dateien mit der Unterschrift des Entwicklers.
- **Links** in Notizen (nur `http`, `https`, `mailto`) öffnen sich auf Klick im normalen Browser bzw. Mailprogramm. Ab da gelten deren Regeln.
- Die **Web-Version** lädt die App von dem Server, auf dem du sie gehostet hast (beim ersten Aufruf und bei Updates über den Service Worker `sw.js`). Notizen werden dabei nicht übertragen.
- Unter Windows zeichnet die **WebView2-Runtime** von Microsoft das Fenster, ein Bestandteil von Windows. Sie kann von sich aus Verbindung zu Microsoft aufnehmen, zum Beispiel für Updates und Sicherheitslisten. NexusSpace schickt dabei keine Notizen mit. Es gelten die Regeln von Microsoft.
- Fehlt unter Windows die WebView2-Runtime, bietet der Installer an, die Download-Seite von Microsoft zu öffnen.
- `linux/install.sh --ollama` lädt Ollama und das KI-Modell aus dem Internet herunter (nur wenn du diese Option wählst).
- **Fehler melden:** Wenn du selbst eine Meldung in der App vorbereitest und fortfährst, öffnet die App GitHub im Browser mit deinem eingegebenen Text (GitHub erhält ihn beim Öffnen der Seite). Version, Betriebssystem, Browser, Design und Fenstergröße kommen nur dazu, wenn die Option dafür an ist; du siehst sie vorher und kannst sie abschalten. Sehr lange Texte werden stattdessen in die Zwischenablage kopiert, damit du sie einfügst. Veröffentlicht wird erst, wenn du die Meldung auf GitHub absendest. Der Entwurf bleibt im Browser-Speicher der App (`nx-bug`).

## Kamera und Zwischenablage

- **Kamera:** wird nur benutzt, wenn du „Foto aufnehmen“ öffnest. Das Bild bleibt auf deinem Gerät; beim Schließen des Fensters geht die Kamera aus. Das Mikrofon fragt die App nie an.
- **Zwischenablage:** wird nur beim Einfügen gelesen (Strg+V oder „Einfügen“ im Menü) und beim Kopieren beschrieben.
- Im **Windows-Programm** sind Kamera und Lesen der Zwischenablage für die eigene Seite von NexusSpace ohne weitere Nachfrage erlaubt, ebenso mehrere Exporte (jeder fragt nach dem Speicherort). Alle anderen Berechtigungen, auch das Mikrofon, und alle fremden Seiten sind gesperrt. In der Linux- und Web-Version fragt der Browser um Erlaubnis.

## Wo deine Daten liegen

| System | Notizen + Backups | Anhänge | Sonstiges |
|---|---|---|---|
| Windows | gewählter Ordner, Standard `%APPDATA%\NexusSpace\Daten` | `…\NexusSpace\Anhänge` | Browser-Speicher der App in `%LOCALAPPDATA%\NexusSpace\WebView2`, Speicherort und Sprache in `%APPDATA%\NexusSpace` (`speicherort.txt`, `lang.txt`) |
| Linux | `~/NexusSpace/Daten` (änderbar mit `NEXUS_DATA`) | `~/NexusSpace/Anhaenge` | Browser-Profil in `~/.local/share/nexusspace/browser`, Zugangsschlüssel in `~/.local/share/nexusspace` |
| Web | im Browser (localStorage, IndexedDB) des jeweiligen Geräts | im Browser (IndexedDB) | Der Server liefert nur die App aus und speichert keine Notizen. |

Auf allen Systemen nutzt die App zusätzlich ihren Browser-Speicher: localStorage (Notizen, Einstellungen, eigenes Hintergrundbild `nx-bg-img`) und IndexedDB (Anhänge als `att:<id>`, Backups mit Kennzahlen wie Anzahl Notizen/Seiten und Prüfsumme).

Unter Linux setzt der Starter bei jedem Start die Rechte im Ordner `~/.local/share/nexusspace` auf 700 (Ordner) bzw. 600 (Dateien), sodass nur dein Benutzer sie lesen kann. Neue Notiz- und Anhangdateien werden ebenfalls mit 600 angelegt.

**Cloud-Ordner:** Liegt der Speicherort (oder eine `.nx`-Datei) in einem synchronisierten Ordner wie OneDrive, iCloud, Dropbox, Google Drive oder Nextcloud, werden die Notizen auch beim jeweiligen Anbieter gespeichert. Windows weist beim Auswählen bekannter Cloud-Ordner darauf hin. Wenn du das nicht möchtest, wähle einen lokalen Ordner oder schalte die Verschlüsselung ein.

## Verschlüsselung (optional)

Einstellungen → Daten → Verschlüsselung → Einschalten. Du legst das Passwort selbst fest (mindestens 8 Zeichen).

- Verfahren: AES-GCM mit 256 Bit, Schlüssel aus dem Passwort per PBKDF2-SHA256 mit 600 000 Durchläufen und zufälligem Salt. Umgesetzt mit der Web-Crypto-Schnittstelle des Browsers bzw. von WebView2.
- Verschlüsselt werden: die Notizdatei, alle neuen Backups (Inhalt), die Notizen im Browser-Speicher (localStorage), `.nx`-Dateien (inkl. darin enthaltener Anhänge) und der JSON-Export.
- Das Passwort wird **nirgends gespeichert**. Beim Start fragt NexusSpace danach. **Passwort vergessen und kein Wiederherstellungscode = Daten verloren.**
- **Wiederherstellungscode:** Beim Festlegen des Passworts zeigt die App einmal einen zufälligen Code (130 Bit). Er wird nicht gespeichert. In der Datei steht nur der Schlüssel noch einmal, verschlüsselt mit diesem Code (HKDF-SHA256, AES-GCM). So öffnest du deine Notizen mit dem Code und legst ein neues Passwort fest. Wer den Code und eine Datei von dir hat, kann deine Notizen lesen. Nach einem neuen Passwort oder neuen Code gilt der bisherige Code nicht mehr für neu gespeicherte Notizen, ältere Kopien öffnet er weiter.
- **Notfallblatt:** ein PDF oder Ausdruck mit dem Code. Es entsteht auf deinem Gerät und wird nirgendwohin gesendet.
- **Hinweis (freiwillig):** steht unverschlüsselt in der Notizdatei, in Backups, `.nx`-Dateien und im JSON-Export.
- Beim Einschalten werden die Backups im Programm neu verschlüsselt. Alte Backup-Dateien im Datenordner kannst du dabei löschen lassen.

Nicht verschlüsselt werden:
- **Anhänge** als einzelne Dateien im Ordner `Anhänge` und im Browser-Speicher (IndexedDB, `att:<id>`). Sie sollen sich mit normalen Programmen öffnen lassen.
- Ein eigenes **Hintergrundbild** (localStorage, `nx-bg-img`).
- **Kennzahlen der Backups** (Zeitpunkt, Anzahl Notizen/Seiten, Prüfsumme) in IndexedDB – nicht der Inhalt.
- Exporte als PDF, PNG oder Markdown (die erstellst du bewusst zum Weitergeben).
- Einstellungen (Skin, Ollama-Adresse usw.).
- Kopien, die vor dem Einschalten entstanden sind (z. B. ältere Exporte oder Kopien in einer Cloud).

Im Arbeitsspeicher liegen die Notizen natürlich unverschlüsselt, solange NexusSpace läuft.

## Web-Version auf eigenem Server

- Die Seite selbst ist statisch. Wer die Adresse kennt, kann die App öffnen, sieht aber **nur seine eigenen** (leeren) Daten im eigenen Browser.
- Wer den Zugang beschränken will, richtet am Server Name + Passwort ein (Beispiele in `web/deploy/`).
- Der Hoster sieht technisch IP-Adressen und Aufrufzeiten. Die Beispielkonfigurationen schalten Zugriffsprotokolle ab bzw. verwerfen sie.
- Verschlüsselung funktioniert im Browser nur über `https://` oder `localhost`.
- Wer die Web-Version öffentlich für andere betreibt, braucht in der Regel eine eigene Datenschutzerklärung und ggf. ein Impressum (siehe `web/LIESMICH.md`).

## Linux-Dienst

Der Starter `nexusspace.py` öffnet einen kleinen Dienst **nur auf 127.0.0.1**. Jede Anfrage braucht einen zufälligen Schlüssel, der bei jedem Start neu erzeugt wird (Datei nur für deinen Benutzer lesbar, nicht in der Prozessliste sichtbar). Browser, die diese Datei nicht lesen dürfen (Flatpak, Snap, Standard-Browser), bekommen stattdessen einen Einmal-Code, der nur einmal und höchstens 30 Sekunden gilt. Fremde Host-Namen werden abgewiesen. Anhänge werden nur direkt geöffnet, wenn ihr Dateityp auf einer Erlaubtliste steht (Bilder, PDF, Text, Office, Audio/Video). Dateinamen von Anhängen werden bereinigt, damit nichts außerhalb des Anhang-Ordners geschrieben werden kann.

## Fehler melden

Siehe [SECURITY.md](SECURITY.md).
