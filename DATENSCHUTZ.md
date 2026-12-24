# Datenschutz und Datensicherheit

Stand: Version 1.6.8

## Was NexusSpace **nicht** tut

- Keine Konten, keine Anmeldung bei Dritten, keine Werbung, keine Telemetrie, keine Absturzberichte.
- Keine Schriften, Skripte oder Bilder aus dem Internet. Alles steckt in der App-Datei.
- Die App selbst baut keine Verbindung ins Internet auf. Die optionale KI über Ollama ist **nur zum eigenen Rechner** erlaubt (`127.0.0.1` / `localhost`, Port 11434). Andere Adressen werden abgelehnt.

Ausnahmen, bei denen doch Daten übers Netz gehen:
- **Links** in Notizen (nur `http`, `https`, `mailto`) öffnen sich auf Klick im normalen Browser bzw. Mailprogramm. Ab da gelten deren Regeln.
- Die **Web-Version** lädt die App von dem Server, auf dem du sie gehostet hast (beim ersten Aufruf und bei Updates über den Service Worker `sw.js`). Notizen werden dabei nicht übertragen.
- `linux/install.sh --ollama` lädt Ollama und das KI-Modell aus dem Internet herunter (nur wenn du diese Option wählst).

## Wo deine Daten liegen

| System | Notizen + Backups | Anhänge | Sonstiges |
|---|---|---|---|
| Windows | gewählter Ordner, Standard `%APPDATA%\NexusSpace\Daten` | `…\NexusSpace\Anhänge` | Browser-Speicher der App in `%LOCALAPPDATA%\NexusSpace\WebView2`, Speicherort in `%APPDATA%\NexusSpace\speicherort.txt` |
| Linux | `~/NexusSpace/Daten` (änderbar mit `NEXUS_DATA`) | `~/NexusSpace/Anhaenge` | Browser-Profil in `~/.local/share/nexusspace/browser`, Zugangsschlüssel in `~/.local/share/nexusspace` |
| Web | im Browser (localStorage, IndexedDB) des jeweiligen Geräts | im Browser (IndexedDB) | Der Server liefert nur die App aus und speichert keine Notizen. |

Auf allen Systemen nutzt die App zusätzlich ihren Browser-Speicher: localStorage (Notizen, Einstellungen, eigenes Hintergrundbild `nx-bg-img`) und IndexedDB (Anhänge als `att:<id>`, Backups mit Kennzahlen wie Anzahl Notizen/Seiten und Prüfsumme).

Unter Linux setzt der Starter bei jedem Start die Rechte im Ordner `~/.local/share/nexusspace` auf 700 (Ordner) bzw. 600 (Dateien), sodass nur dein Benutzer sie lesen kann. Neue Notiz- und Anhangdateien werden ebenfalls mit 600 angelegt.

**Cloud-Ordner:** Liegt der Speicherort (oder eine `.nx`-Datei) in einem synchronisierten Ordner wie OneDrive, iCloud, Dropbox, Google Drive oder Nextcloud, werden die Notizen auch beim jeweiligen Anbieter gespeichert. Windows weist beim Auswählen bekannter Cloud-Ordner darauf hin. Wenn du das nicht möchtest, wähle einen lokalen Ordner oder schalte die Verschlüsselung ein.

## Verschlüsselung (optional)

Einstellungen → Verschlüsselung → Einschalten. Du legst das Passwort selbst fest (mindestens 8 Zeichen).

- Verfahren: AES-GCM mit 256 Bit, Schlüssel aus dem Passwort per PBKDF2-SHA256 mit 600 000 Durchläufen und zufälligem Salt. Umgesetzt mit der Web-Crypto-Schnittstelle des Browsers bzw. von WebView2.
- Verschlüsselt werden: die Notizdatei, alle neuen Backups (Inhalt), die Notizen im Browser-Speicher (localStorage), `.nx`-Dateien (inkl. darin enthaltener Anhänge) und der JSON-Export.
- Das Passwort wird **nirgends gespeichert**. Beim Start fragt NexusSpace danach. **Passwort vergessen = Daten verloren.**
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

Der Starter `nexusspace.py` öffnet einen kleinen Dienst **nur auf 127.0.0.1**. Jede Anfrage braucht einen zufälligen Schlüssel, der bei jedem Start neu erzeugt wird (Datei nur für deinen Benutzer lesbar, nicht in der Prozessliste sichtbar). Fremde Host-Namen werden abgewiesen. Anhänge werden nur direkt geöffnet, wenn ihr Dateityp auf einer Erlaubtliste steht (Bilder, PDF, Text, Office, Audio/Video). Dateinamen von Anhängen werden bereinigt, damit nichts außerhalb des Anhang-Ordners geschrieben werden kann.

## Fehler melden

Siehe [SECURITY.md](SECURITY.md).
