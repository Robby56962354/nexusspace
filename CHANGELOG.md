# Änderungen

## 1.6.8
- Optionale Verschlüsselung mit eigenem Passwort (AES-256-GCM, PBKDF2) für Notizen, Backups, Browser-Speicher, `.nx`-Dateien und JSON-Export.
- Windows: Speicherort wird beim ersten Start abgefragt, Standard `%APPDATA%\NexusSpace`. Bisherige Daten vom Desktop werden kopiert. Speicherort später in den Einstellungen änderbar, Warnung bei OneDrive.
- Ollama nur noch auf dem eigenen Rechner erlaubt (App, Windows-Programm und Linux-Dienst prüfen das). Ollama wird automatisch gesucht.
- Obsidian-Glas ist wieder der Standard-Look; der Speicher-Tipp verdeckt die obere Leiste nicht mehr.
- Linux: Hyprland-Einrichtung jetzt optional (`./install.sh --hyprland`), Dateien nur für den eigenen Benutzer lesbar.
- Windows-Programm als Quellcode im Repository (C#, .NET Framework 4.6.2, WebView2).
- Web-Version mit Beispielen für Netlify, Caddy und nginx inkl. Zugangsschutz.

### Sicherheitsprüfung (vor der Veröffentlichung)
- Import und geladene Dateien werden vor der Übernahme geprüft (Typen, IDs, Farben, Zahlen). Alle Werte aus Dateien werden beim Anzeigen sicher maskiert. Ein Import übernimmt keine Einstellungen mehr; vorher wird automatisch ein Backup angelegt.
- Anhänge werden nur direkt geöffnet, wenn der Dateityp auf einer Erlaubtliste steht (Windows, Linux). Nur Anhänge, die eine Notiz wirklich verwendet, werden gespeichert.
- Links öffnen nur noch `http`, `https` und `mailto`, ohne Zugriff auf die App (`noopener`).
- Content-Security-Policy ohne `unsafe-inline` für Skripte (Prüfsummen, unter Linux zusätzlich Nonce).
- Linux: neuer Zugangsschlüssel bei jedem Start, nicht mehr in der Prozessliste; Prüfung, ob wirklich NexusSpace auf dem Port läuft; Host-Prüfung bei allen Anfragen; Rechte 700/600 beim Start.
- Ollama-Brücke (Windows, Linux): nur Port 11434 und `/api/`, keine Weiterleitungen, kein Proxy.
- Speicherfehler werden angezeigt statt verschluckt. Unlesbare Daten beim Start werden aufgehoben statt überschrieben.
- Beim Einschalten der Verschlüsselung: Angebot, alte unverschlüsselte Backups (und unter Windows die alte Desktop-Kopie) zu löschen.
- Windows: Warnung bei allen bekannten Cloud-Ordnern. `Installieren.bat` kopiert nur die Programmdateien.
- Linux: `install.sh` mit `umask 077`, Pakete nur nach Bestätigung.
- Web-Beispiele (Netlify, Caddy, nginx): Sicherheits-Header inkl. CSP `frame-ancestors 'none'` auf allen Seiten.
- Build: Actions auf feste Commits, NuGet-Lock-Datei, Dependabot, `SHA256SUMS.txt` zu jedem Release.
- Dokumentation: vollständige Angaben, was unverschlüsselt bleibt und wann doch Netzverbindungen entstehen; vollständiger OFL-Lizenztext für Rajdhani.

### Nachbesserung
- Inhalte werden beim Laden/Import nie mehr gekürzt (Text, HTML, Mappen, Striche, Anhänge, Verknüpfungen). Unbekannte Felder bleiben erhalten. Werden ungültige Einträge übersprungen, warnt die App und sichert das unveränderte Original. JSON-Export warnt, wenn Anhänge über 60 MB nicht hineinpassen.
- Windows: Alte Desktop-Kopie wird nur noch angeboten, wenn jede Datei nachweislich im neuen Speicherort liegt, und dann in den Papierkorb verschoben. Nie, wenn der Speicherort im alten Ordner liegt. Übernahme kopiert jetzt auch `Exporte`. Anhang-IDs wie in der App (`A–Z a–z 0–9 _ -`).
- Linux/Hyprland: feste Startdatei, damit die Fensterregel unter Wayland greift (geprüft: App-ID `chrome-…nexusspace-start.html-Default`).
- Windows: Eine Datei gilt nur noch als übernommen, wenn sie im aktuellen Speicherort vorhanden ist. Kann Windows die alte Desktop-Kopie nicht in den Papierkorb legen, fragt Windows vor dem endgültigen Löschen.
- Gesicherte Originale im Browser-Speicher werden beim Einschalten der Verschlüsselung mitverschlüsselt und zum Löschen angeboten.
- Ein Zusatzfeld `nxenc` in einer Datei sperrt die App nicht mehr.
- Die Warnung „Speicher voll“ bleibt stehen, bis man sie antippt.
