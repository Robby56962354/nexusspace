# NexusSpace im Web (selbst hosten)

Die Web-Version ist eine statische Seite: `index.html` (Englisch), `de.html` (Deutsch, wird nur geladen, wenn gewählt) plus Icons, Manifest und Service-Worker.
Notizen werden **im Browser** des jeweiligen Geräts gespeichert, nicht auf dem Server.
Auf dem iPad: Seite in Safari öffnen → Teilen → „Zum Home-Bildschirm“.

> Die Seiten werden aus `app/src/NexusSpace.html` gebaut: `python3 tools/build.py`

## Möglichkeit 1: Netlify

1. Ordner `web` per Drag & Drop auf https://app.netlify.com/drop ziehen – oder das Repository verbinden mit *Base directory* `web`, *Publish directory* `web`, ohne Build-Befehl.
2. Zugang mit Name + Passwort: geht bei Netlify nur in bezahlten Plänen (siehe `_headers`).

Netlify ist ein Hoster, kein eigener Server: Netlify sieht IP-Adressen und Aufrufe, aber keine Notizen.

## Möglichkeit 2: eigener Server (empfohlen für Name + Passwort)

- **Caddy** (https automatisch): `deploy/Caddyfile`
- **nginx**: `deploy/nginx.conf` plus `deploy/nexusspace-headers.conf` (Sicherheits-Header, nach `/etc/nginx/snippets/` kopieren)

Beide Beispiele schützen die Seite mit Name + Passwort (HTTP Basic Auth über https) und schalten Zugriffsprotokolle ab.
Läuft z. B. auf einem Raspberry Pi oder NAS. Ohne `https://` funktioniert die Verschlüsselung im Browser nicht (außer über `localhost`).

## Name, Passwort, Schlüssel

| Was | Wo | Wer legt es fest |
|---|---|---|
| Name + Passwort | Server (Basic Auth) | Betreiber des Servers |
| Schlüssel für die Notizen | App → Einstellungen → Daten → Verschlüsselung | jeder Nutzer selbst, wird nie an den Server geschickt |

## KI mit Ollama im Browser (Testphase)

Der Browser darf nur mit Ollama auf **demselben Gerät** sprechen. Ollama muss die Seite erlauben:

```bash
OLLAMA_ORIGINS=https://notizen.example.de ollama serve
```

Safari (iPad) blockiert das in der Regel. Dann einfach ohne KI nutzen.

## Rechtliches bei öffentlichem Betrieb

Nutzt du die Web-Version nur selbst (z. B. hinter Name + Passwort), reicht das so. Stellst du sie **öffentlich für andere** bereit, bist du Betreiber der Seite: In Deutschland/der EU brauchst du dann in der Regel eine eigene **Datenschutzerklärung** (dein Hoster verarbeitet IP-Adressen) und je nach Zweck ein **Impressum**. Beides ist nicht Teil von NexusSpace und muss von dir ergänzt werden.
