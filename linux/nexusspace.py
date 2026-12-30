#!/usr/bin/env python3
"""NexusSpace for Linux

Starts a small local service (127.0.0.1 only) and opens NexusSpace in its own app window
(Chromium, Chrome, Brave, Edge, Vivaldi; otherwise a tab in the default browser).
Needs only the Python standard library.

  nexusspace            open (already running: bring the window to the front)
  nexusspace --toggle   show/hide as scratchpad (Hyprland, special:nexus)
  nexusspace --class    show how Hyprland names the window (for your own window rules)
"""
import base64, datetime, glob, hashlib, hmac, json, os, re, secrets, shutil, socket, subprocess, sys, tempfile, threading, time
import urllib.error, urllib.parse, urllib.request, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP_DIR = os.path.dirname(os.path.realpath(__file__))
PORT = int(os.environ.get('NEXUS_PORT', '47811'))
DATA = os.path.expanduser(os.environ.get('NEXUS_DATA', '~/NexusSpace'))
DATEN, ANHAENGE, EXPORTE = (os.path.join(DATA, d) for d in ('Daten', 'Anhaenge', 'Exporte'))
BACKUPS = os.path.join(DATEN, 'Backups')
STATE = os.path.join(os.environ.get('XDG_DATA_HOME', os.path.expanduser('~/.local/share')), 'nexusspace')
PROFILE = os.path.join(STATE, 'browser')
DATAFILE = os.path.join(DATEN, 'nexusspace.json')
LANG_FILE = os.path.join(STATE, 'lang')   # 'de' = Deutsch, sonst Englisch
BACKUP_EVERY = 30 * 60
BACKUP_KEEP = 40
HYPR = bool(os.environ.get('HYPRLAND_INSTANCE_SIGNATURE')) and bool(shutil.which('hyprctl'))
# Skin-Vorgabe nur per Umgebungsvariable (z. B. NEXUS_SKIN=hud); sonst gilt die Wahl in den Einstellungen
SKIN = os.environ.get('NEXUS_SKIN', '')
SCRATCH = os.environ.get('NEXUS_SCRATCH', 'nexus')
# Fensterklasse: --class=NexusSpace (X11), unter Wayland leitet Chromium sie aus der --app-Adresse ab
# (feste Startdatei …/nexusspace/nexusspace-start.html bzw. früher http://127.0.0.1:PORT/)
WIN_RE = re.compile(r'^(NexusSpace|nexusspace|.*127\.0\.0\.1__.*|.*nexusspace.start\.html.*)$')
BROWSERS = ['chromium', 'chromium-browser', 'google-chrome-stable', 'google-chrome', 'brave', 'brave-browser', 'microsoft-edge-stable',
            'microsoft-edge', 'vivaldi-stable', 'vivaldi', 'thorium-browser', 'ungoogled-chromium']
FLATPAKS = ['org.chromium.Chromium', 'com.google.Chrome', 'com.brave.Browser', 'com.microsoft.Edge', 'io.github.ungoogled_software.ungoogled_chromium']

# Updates: öffentlicher Schlüssel (RSA-Modul, base64). Leer = Suche nach Updates ist abgeschaltet. Gesetzt von tools/update.py
UPDATE_KEY = 'sAO24e+JMRhdUbcfOF4zQZuP9drxUDpAPZ9gyIYKy9sGucrnJ+Yc12xjDM+HxwxXcIbLIT3DSuG0FbmKTy4U6SSkGWPm3Xf2hDNooFcMdHKsDpN79UlsnPqyu95hDDOlIu19oi/8Vtp2v2iJdWuxaIPnevWBDxhxPSANJRz0vyO5BXxX97M4WFD/fiHgqP1DJ41IEJ5oPrHm/1VgGw1kbe+CIe4ZUJ2xApCN8p8L+ZXTtyKS04aZN5KP+W92NqQisIebpoR5NshgfUISmeFQ+RdotgHAHq+LzE1GN8VMvl3bZ+Zy0nNZduTVgxUVTxCMyx6O6TPH8gV2vIxdJ0C95r2pD3rtchbT21K0ygSuFPIQbd0mFRCCpAOCI2rOI1wtUNhnWfu6PlUBhDU3Yb3vXzQswI72GHcxLQkTcpY1jX0Sm7InFSSmzP5M1O0WyUndLrab3l+9x+qSz/1s3CYQcPK+JsWDbWITs0HJfTPd8I17GfVXe3AQ8Q9DN14opmHd'
RELEASES = 'https://github.com/Robby56962354/nexusspace/releases'
UPDATE_DIR = os.path.join(STATE, 'update')

os.umask(0o077)  # Notizen, Backups und Anhänge nur für deinen Benutzer lesbar
for d in (DATEN, ANHAENGE, EXPORTE, BACKUPS, STATE):
    os.makedirs(d, exist_ok=True)


def lang():
    try:
        with open(LANG_FILE, encoding='utf-8') as f:
            return 'de' if f.read().strip() == 'de' else 'en'
    except OSError:
        return 'en'


def T(en, de):
    return de if lang() == 'de' else en


def write_private(path, text):
    """Datei nur für den eigenen Benutzer (600) schreiben."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(text)


def tighten(path):
    """Rechte von STATE samt Chromium-Profil auf 700/600 setzen (auch für Dateien, die Chromium anlegt).
    Das installierte Programm liegt auch dort und muss ausführbar bleiben, sonst startet es nur einmal."""
    program = os.path.join(path, 'app', 'nexusspace.py')
    for dp, dirs, files in os.walk(path):
        for n in dirs:
            try:
                os.chmod(os.path.join(dp, n), 0o700, follow_symlinks=False)
            except (OSError, NotImplementedError):
                pass
        for n in files:
            try:
                f = os.path.join(dp, n)
                if not os.path.islink(f):
                    os.chmod(f, 0o700 if f == program else 0o600)
            except OSError:
                pass
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass


# Zugangsschlüssel: bei jedem Start neu, nie in der Befehlszeile. Die Datei (600) erlaubt einem
# zweiten Aufruf nur, den laufenden Dienst zu erkennen und ein weiteres Fenster zu öffnen.
TOKEN = secrets.token_hex(32)
TOKEN_FILE = os.path.join(STATE, 'token')
QUIT = threading.Event()
TICKETS = {}                    # Einmal-Codes für Browser, die die Startdatei nicht lesen dürfen (Flatpak, Snap, Standard-Browser)
_seen = [time.monotonic()]      # letztes Lebenszeichen der Seite (nur für den Standard-Browser gebraucht)
_save_lock = threading.Lock()
_last_backup = [0.0]


def hypr(*args, js=False):
    """hyprctl aufrufen; bei -j das Ergebnis als Python-Objekt."""
    try:
        out = subprocess.run(['hyprctl', *(['-j'] if js else []), *args], capture_output=True, text=True, timeout=3).stdout
        return json.loads(out) if js else out
    except Exception:
        return None


def hypr_window():
    """Das NexusSpace-Fenster in Hyprland finden (oder None)."""
    for c in hypr('clients', js=True) or []:
        names = (c.get('class', ''), c.get('initialClass', ''))
        if any(WIN_RE.match(n or '') for n in names) or c.get('initialTitle') == 'NexusSpace':
            return c
    return None


def notify(msg):
    print('NexusSpace:', msg, file=sys.stderr)

    def run():
        ok = False
        if shutil.which('notify-send'):
            try:  # ohne Benachrichtigungsdienst (mako/dunst/swaync) schlägt notify-send fehl
                ok = subprocess.run(['notify-send', '-a', 'NexusSpace', '-i', 'nexusspace', 'NexusSpace', msg],
                                    capture_output=True, timeout=5).returncode == 0
            except Exception:
                ok = False
        if not ok and HYPR:
            hypr('notify', '1', '6000', 'rgb(29b6f6)', 'NexusSpace: ' + msg)
    threading.Thread(target=run, daemon=True).start()
    time.sleep(0.05)


def open_path(p):
    for opener in ('xdg-open', 'gio', 'kde-open', 'exo-open'):
        if shutil.which(opener):
            args = [opener, 'open', p] if opener == 'gio' else [opener, p]
            subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return


def proof(token, challenge):
    return hmac.new(token.encode(), challenge.encode(), hashlib.sha256).hexdigest()


def launch_url(token):
    """Einmalige Startdatei (600) im privaten Ordner: leitet auf die Adresse mit Schlüssel weiter.
    So steht der Schlüssel nicht in der Prozessliste. Die Datei wird nach 30 Sekunden gelöscht."""
    for old in glob.glob(os.path.join(STATE, 'start-*.html')) + glob.glob(os.path.join(STATE, 'nexusspace-start.html')):
        try:
            if time.time() - os.path.getmtime(old) > 30:
                os.remove(old)
        except OSError:
            pass
    # fester Dateiname, damit der Fenstername unter Wayland (aus der --app-Adresse abgeleitet) gleich bleibt
    p = os.path.join(STATE, 'nexusspace-start.html')
    write_private(p, '<!doctype html><meta charset="utf-8"><title>NexusSpace</title>'
                     f'<meta http-equiv="refresh" content="0;url=http://127.0.0.1:{PORT}/?t={token}">')

    def drop():
        try:
            if time.time() - os.path.getmtime(p) >= 29:   # nicht die Datei eines neueren Starts löschen
                os.remove(p)
        except OSError:
            pass
    threading.Timer(30, drop).start()
    return 'file://' + p


def open_link(url):
    """Links aus Notizen im Standard-Browser des Systems öffnen (nicht im App-Profil)."""
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ('http', 'https', 'mailto') or any(c in url for c in '\r\n\x00'):
        return
    if shutil.which('xdg-open'):
        subprocess.Popen(['xdg-open', url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def clean_name(s):
    return re.sub(r'[\\/\x00-\x1f]', '_', s).strip().strip('.') or 'datei'


def safe_name(s, budget=255):
    """Höchstens 150 Zeichen und `budget` Bytes (das Dateisystem zählt UTF-8-Bytes); die Endung bleibt."""
    s = clean_name(s)
    if len(s) <= 150 and len(s.encode('utf-8', 'replace')) <= budget:
        return s
    m = re.search(r'\.[A-Za-z0-9]{1,15}$', s)
    ext = m.group() if m else ''
    stem = s[:len(s) - len(ext)][:150 - len(ext)]
    return stem.encode('utf-8', 'replace')[:budget - len(ext)].decode('utf-8', 'ignore') + ext


def write_atomic(path, data):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def do_save(js):
    try:     # nur ein vollständiges JSON-Objekt darf die gute Datei ersetzen (auch verschlüsselt ist es eins)
        ok = isinstance(json.loads(js), dict)
    except (ValueError, RecursionError):
        ok = False
    if not ok:
        raise ValueError(T('incomplete data, the previous file was kept', 'unvollständige Daten, die bisherige Datei bleibt erhalten'))
    with _save_lock:
        write_atomic(DATAFILE, js)
        now = time.time()
        if now - _last_backup[0] >= BACKUP_EVERY:
            _last_backup[0] = now
            name = 'nexusspace-' + datetime.datetime.now().strftime('%Y-%m-%d_%H-%M') + '.json'
            shutil.copy2(DATAFILE, os.path.join(BACKUPS, name))
            for old in sorted(glob.glob(os.path.join(BACKUPS, 'nexusspace-*.json')), reverse=True)[BACKUP_KEEP:]:
                try:
                    os.remove(old)
                except OSError:
                    pass


def load_data():
    """Antwort auf "load". Die App unterscheidet: Datei fehlt (load, leer), Lesefehler (loaderr), kein Text (loadbad)."""
    try:
        with open(DATAFILE, 'rb') as f:
            raw = f.read()
    except FileNotFoundError:
        return 'load\n'
    except OSError as e:
        return 'loaderr\n' + (e.strerror or str(e))
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        return 'loadbad\n'
    return 'load\n' + text if text.strip() else 'loadbad\n'   # leere Datei: es gab schon Notizen


def keep_copy(kind):
    """Die Notizdatei unverändert neben das Original kopieren, bevor die App sie ersetzt."""
    with _save_lock:
        with open(DATAFILE, 'rb') as f:
            raw = f.read()
        base = os.path.join(DATEN, 'nexusspace-' + kind + '-')
        for old in glob.glob(glob.escape(base) + '*.json'):
            with open(old, 'rb') as f:
                if f.read() == raw:
                    return os.path.basename(old)     # schon gesichert
        path, n = base + datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S'), 1
        while os.path.exists(path + (f'_{n}' if n > 1 else '') + '.json'):
            n += 1
        path += (f'_{n}' if n > 1 else '') + '.json'
        try:
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
        except OSError:
            try:
                os.remove(path)     # keine halbe Kopie liegen lassen
            except OSError:
                pass
            raise
        return os.path.basename(path)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kw):
        return None  # Weiterleitungen nicht folgen


NO_REDIRECT = urllib.request.build_opener(_NoRedirect, urllib.request.ProxyHandler({}))


def do_http(parts):
    """http\n<id>\n<METHOD>\n<url>\n<body>  ->  http\n<id>\n<status>\n<text>"""
    rid = parts[1] if len(parts) > 1 else '0'
    method = parts[2] if len(parts) > 2 else 'GET'
    url = parts[3] if len(parts) > 3 else ''
    body = parts[4] if len(parts) > 4 else ''
    if not re.match(r'^https?://', url):
        return f'http\n{rid}\n0\n' + T('Only http/https allowed', 'Nur http/https erlaubt')
    # Datenschutz: Notizen dürfen nur an Ollama auf diesem Rechner gehen
    u = urllib.parse.urlsplit(url)
    try:
        port = u.port or (443 if u.scheme == 'https' else 80)
    except ValueError:
        port = 0
    # Datenschutz: nur Ollama auf diesem Rechner (Port 11434, Pfade unter /api/), keine Weiterleitungen
    if (u.hostname or '').lower() not in ('127.0.0.1', 'localhost', '::1') or port != 11434 \
            or not u.path.startswith('/api/') or '..' in u.path:
        return f'http\n{rid}\n0\n' + T('Only Ollama on this device is allowed (127.0.0.1:11434/api/…)', 'Nur Ollama auf diesem Gerät erlaubt (127.0.0.1:11434/api/…)')
    url = urllib.parse.urlunsplit(('http', f'127.0.0.1:{port}', u.path, u.query, ''))
    req = urllib.request.Request(url, method='POST' if method == 'POST' else 'GET',
                                 data=body.encode('utf-8') if method == 'POST' else None,
                                 headers={'Content-Type': 'application/json'})
    try:
        with NO_REDIRECT.open(req, timeout=300) as r:
            return f'http\n{rid}\n{r.status}\n' + r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return f'http\n{rid}\n{e.code}\n' + e.read().decode('utf-8', 'replace')
    except Exception as e:  # keine Verbindung, Zeitüberschreitung …
        reason = getattr(e, 'reason', e)
        return f'http\n{rid}\n0\n{reason}'


# Nur diese Dateitypen werden direkt mit dem passenden Programm geöffnet (Bilder, PDF, Text, Office ohne Makros).
# Alles andere: nur der Ordner wird gezeigt.
ALLOWED = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.heic', '.heif', '.tif', '.tiff', '.pdf', '.txt', '.md',
           '.csv', '.rtf', '.docx', '.xlsx', '.pptx', '.odt', '.ods', '.odp', '.eml', '.mp3', '.m4a', '.wav', '.ogg',
           '.mp4', '.mov', '.webm'}


def att_path(aid, name):
    aid = safe_name(aid, 100)
    return os.path.join(ANHAENGE, aid + '_' + safe_name(name, 254 - len(aid.encode('utf-8', 'replace'))))


def find_att(aid, name):
    """Pfad eines gespeicherten Anhangs. Bis 1.7.0 wurden Namen nach 150 Zeichen abgeschnitten, auch in der Endung."""
    path = att_path(aid, name)
    old = os.path.join(ANHAENGE, clean_name(aid)[:150] + '_' + clean_name(name)[:150])
    return old if not os.path.lexists(path) and os.path.lexists(old) else path


# ---------- Updates ----------
# Nur auf Anweisung der App (dort muss die Suche erlaubt sein). GitHub bekommt eine normale Abfrage der Datei update.txt,
# sonst nichts. Installiert wird nur, was mit dem festen Schlüssel unterschrieben und neuer als diese Version ist.
_update_lock = threading.Lock()
_update = {}                    # geprüfte Beschreibung und geladene Datei
RESTART = []                    # Befehl für den Neustart nach dem Update


def own_version():
    with open(os.path.join(APP_DIR, 'NexusSpace.html'), encoding='utf-8') as f:
        m = re.search(r'<small>Version (\d+)\.(\d+)\.(\d+)', f.read())
    return tuple(map(int, m.groups()))


def update_kind():
    """'' = keine Suche, 'install' = kann sich selbst ersetzen, 'notify' = nur Hinweis mit Link."""
    if not UPDATE_KEY:
        return ''
    if appimage_file() or (installed() and os.access(APP_DIR, os.W_OK) and shutil.which('bash')):
        return 'install'
    return 'notify'


def appimage_file():
    p = os.path.realpath(os.environ.get('APPIMAGE') or '/')
    here = os.path.realpath(os.environ.get('APPDIR') or '/')
    ok = here != '/' and APP_DIR.startswith(here + os.sep) and os.path.isfile(p) and os.access(p, os.W_OK) and os.access(os.path.dirname(p), os.W_OK)
    return p if ok else ''


def installed():
    return APP_DIR == os.path.realpath(os.path.join(STATE, 'app'))


def signature_ok(data, sig, key):
    """RSA mit SHA-256 (PKCS#1 v1.5): die erwartete Nachricht vollständig aufbauen und vergleichen."""
    try:
        n = int.from_bytes(base64.b64decode(key, validate=True), 'big')
        raw = base64.b64decode(sig.strip(), validate=True)
    except ValueError:
        return False
    size = (n.bit_length() + 7) // 8
    if size < 256 or len(raw) != size or int.from_bytes(raw, 'big') >= n:
        return False
    tail = bytes.fromhex('3031300d060960864801650304020105000420') + hashlib.sha256(data).digest()
    want = b'\x00\x01' + b'\xff' * (size - len(tail) - 3) + b'\x00' + tail
    return hmac.compare_digest(pow(int.from_bytes(raw, 'big'), 65537, n).to_bytes(size, 'big'), want)


def fetch(url, limit, out=None):
    """Laden mit Obergrenze; mit `out` in eine Datei, dann ist das Ergebnis die Prüfsumme."""
    req = urllib.request.Request(url, headers={'User-Agent': 'NexusSpace'})
    h, got, parts = hashlib.sha256(), 0, []
    with urllib.request.urlopen(req, timeout=20) as r:
        while True:
            b = r.read(1 << 16)
            if not b:
                break
            got += len(b)
            if got > limit:
                raise ValueError('too large')
            h.update(b)
            out.write(b) if out else parts.append(b)
    return (got, h.hexdigest()) if out else b''.join(parts)


def parse_update(text):
    lines = text.split('\n')
    if lines[0] != 'nexusspace-update 1':
        raise ValueError('unknown format')
    u = {'files': {}}
    for line in lines[1:]:
        k, _, v = line.partition(' ')
        if k in ('version', 'name', 'tag'):
            u[k] = v
        elif k == 'file':
            name, size, sha = v.split(' ')
            if not re.fullmatch(r'NexusSpace-[A-Za-z0-9_.-]+', name) or not re.fullmatch(r'[0-9a-f]{64}', sha):
                raise ValueError('bad file line')
            u['files'][name] = (int(size), sha)
    if not re.fullmatch(r'\d+\.\d+\.\d+', u['version']) or not re.fullmatch(r'v[a-z0-9.-]+', u['tag']) or len(u['name']) > 40:
        raise ValueError('bad version')
    u['num'] = tuple(map(int, u['version'].split('.')))
    return u


def update_check():
    try:
        data = fetch(RELEASES + '/latest/download/update.txt', 20000)
        sig = fetch(RELEASES + '/latest/download/update.txt.sig', 4000)
    except urllib.error.HTTPError as e:
        if e.code == 404 and not e.url.endswith('.sig'):       # neueste Version ohne Beschreibung: nichts zu melden
            return {'state': 'none'}
        return {'state': 'error', 'msg': f'GitHub: {e.code}'}
    except (OSError, ValueError) as e:
        return {'state': 'error', 'msg': T('GitHub could not be reached', 'GitHub ist nicht erreichbar') + f' ({getattr(e, "reason", e)})'}
    if not signature_ok(data, sig, UPDATE_KEY):
        return {'state': 'error', 'msg': T('the signature of the update is not valid', 'die Unterschrift des Updates ist ungültig')}
    try:
        u = parse_update(data.decode('utf-8'))
    except (ValueError, KeyError):
        return {'state': 'error', 'msg': T('the update description is not valid', 'die Beschreibung des Updates ist ungültig')}
    if u['num'] <= own_version():
        return {'state': 'none'}
    _update.clear()
    _update.update(u)
    return {'state': 'new', 'name': u['name'], 'can': update_kind() == 'install'}


def update_load():
    """Paket laden und prüfen. Am Programm ändert sich dabei noch nichts."""
    name = 'NexusSpace-Linux-x86_64.AppImage' if appimage_file() else 'NexusSpace-Arch-Linux.zip'
    if update_kind() != 'install' or name not in _update.get('files', {}):
        raise ValueError(T('no package for this installation', 'kein Paket für diese Installation'))
    size, sha = _update['files'][name]
    shutil.rmtree(UPDATE_DIR, ignore_errors=True)
    os.makedirs(UPDATE_DIR)
    if appimage_file():         # gleicher Ordner, damit das Ersetzen ein einziger Schritt ist
        fd, path = tempfile.mkstemp(prefix='.nexusspace-', suffix='.part', dir=os.path.dirname(appimage_file()))
    else:
        path = os.path.join(UPDATE_DIR, 'paket.zip')
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, 'wb') as f:
            got = fetch(f"{RELEASES}/download/{_update['tag']}/{name}", size, f)
            f.flush()
            os.fsync(f.fileno())
        if got != (size, sha):
            raise ValueError(T('the downloaded file is damaged', 'die geladene Datei ist beschädigt'))
    except BaseException:
        os.remove(path)
        raise
    _update['path'] = path


def update_install():
    """Notizen sichern, Programm ersetzen. Klappt etwas nicht, bleibt die alte Version."""
    path = _update.pop('path')
    with _save_lock:
        if os.path.exists(DATAFILE):
            shutil.copy2(DATAFILE, os.path.join(BACKUPS, 'nexusspace-' + datetime.datetime.now().strftime('%Y-%m-%d_%H-%M') + '.json'))
    img = appimage_file()
    if img:
        try:
            os.chmod(path, os.stat(img).st_mode & 0o777 | 0o100)
            os.replace(path, img)
        except OSError:
            os.remove(path)
            raise
        return [img]
    old, new = os.path.join(UPDATE_DIR, 'alt'), os.path.join(UPDATE_DIR, 'neu')
    with zipfile.ZipFile(path) as z:
        z.extractall(new)
    script = glob.glob(os.path.join(glob.escape(new), '*', 'install.sh'))[0]
    shutil.copytree(APP_DIR, old)
    try:
        p = subprocess.run(['bash', script, '--update'], capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
        if p.returncode:
            raise ValueError((p.stderr or p.stdout).strip()[-200:])
    except BaseException:
        shutil.copytree(old, APP_DIR, dirs_exist_ok=True)
        raise
    shutil.rmtree(UPDATE_DIR, ignore_errors=True)
    return [os.path.join(APP_DIR, 'nexusspace.py')]


def do_update(what):
    if not UPDATE_KEY:
        return {'state': 'none'}
    if what == 'news':
        open_link(RELEASES + ('/tag/' + _update['tag'] if _update else '/latest'))
        return None
    if not _update_lock.acquire(blocking=False):
        return None             # läuft schon
    try:
        if what == 'check':
            return update_check()
        if what == 'load':
            update_load()
            return {'state': 'ready'}
        if what == 'restart' and _update.get('path'):
            RESTART[:] = update_install()
            QUIT.set()
            return {'state': 'restart'}
    except Exception as e:
        return {'state': 'failed', 'msg': str(getattr(e, 'reason', None) or getattr(e, 'strerror', None) or e)}
    finally:
        _update_lock.release()
    return None


def restart_if_updated(srv):
    if RESTART:
        srv.server_close()      # Port freigeben, bevor die neue Version startet
        env = {k: v for k, v in os.environ.items() if k not in ('APPIMAGE', 'APPDIR', 'ARGV0', 'OWD')}
        subprocess.Popen(RESTART, env=env, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def handle(msg):
    cmd, _, rest = msg.partition('\n')
    if cmd == 'save':
        try:
            do_save(rest)
        except (OSError, ValueError) as e:
            return 'saveerr\n' + (getattr(e, 'strerror', None) or str(e))
        return 'saved\n'
    elif cmd == 'load':
        return load_data()
    elif cmd == 'keep':
        if rest not in ('beschaedigt', 'vorher'):
            return 'keeperr\n'
        try:
            return 'kept\n' + keep_copy(rest)
        except OSError as e:
            return 'keeperr\n' + (e.strerror or str(e))
    elif cmd == 'http':
        return do_http(msg.split('\n', 4))
    elif cmd == 'att':
        p = rest.split('\n', 2)
        if len(p) == 3:
            with open(att_path(p[0], p[1]), 'wb') as f:
                f.write(base64.b64decode(p[2]))
    elif cmd == 'openatt':
        p = rest.split('\n', 1)
        stored = find_att(*p) if len(p) == 2 else ''
        if stored and os.path.isfile(stored) and not os.path.islink(stored):
            # Endung am tatsächlich gespeicherten Pfad prüfen, nur erlaubte Typen direkt öffnen
            if os.path.splitext(stored)[1].lower() in ALLOWED:
                open_path(stored)
            else:
                open_path(ANHAENGE)
                notify(T('For security reasons only the folder was opened: ', 'Aus Sicherheitsgründen nur den Ordner geöffnet: ') + os.path.basename(stored))
        else:
            notify(T('Attachment not found – is it still in ', 'Anhang nicht gefunden – liegt er noch in ') + ANHAENGE + '?')
    elif cmd == 'delatt':
        p = rest.split('\n', 1)
        if len(p) == 2:
            try:
                os.remove(find_att(*p))
            except OSError:
                pass
    elif cmd == 'lang':
        if rest.strip() in ('en', 'de'):
            write_private(LANG_FILE, rest.strip())
    elif cmd == 'folder':
        open_path(DATEN)
    elif cmd == 'link':
        open_link(rest.strip())
    elif cmd == 'purgebackups':  # nach dem Einschalten der Verschlüsselung
        for old in glob.glob(os.path.join(BACKUPS, 'nexusspace-*.json')):
            try:
                os.remove(old)
            except OSError:
                pass
        _last_backup[0] = 0.0
        return 'toast\n' + T('Old backups deleted', 'Alte Backups gelöscht')
    elif cmd == 'update':
        res = do_update(rest.strip())
        return 'update\n' + json.dumps(res) if res else ''
    elif cmd == 'quit':
        QUIT.set()
    return ''


def page(want):
    name = 'NexusSpace.de.html' if want == 'de' else 'NexusSpace.html'   # Deutsch wird nur geladen, wenn gewählt
    with open(os.path.join(APP_DIR, name), encoding='utf-8') as f:
        html = f.read()
    nonce = secrets.token_urlsafe(18)  # CSP: nur dieses Zusatzskript darf zusätzlich laufen
    shim = ('<script nonce="' + nonce + '">/* NexusSpace Linux-Brücke */(function(){var T=%s,L=[],pend=false;'
            'function emit(d){L.forEach(function(f){try{f({data:d})}catch(e){}})}'
            'function full(on){try{if(on&&!document.fullscreenElement)return document.documentElement.requestFullscreen();'
            'if(!on&&document.fullscreenElement)return document.exitFullscreen()}catch(e){}return Promise.resolve()}'
            'function later(){if(pend)return;pend=true;var go=function(){removeEventListener("pointerdown",go,true);removeEventListener("keydown",go,true);full(true)};'
            'addEventListener("pointerdown",go,true);addEventListener("keydown",go,true)}'
            'window.chrome=window.chrome||{};window.chrome.webview={postMessage:function(m){var i=m.indexOf("\\n"),c=i<0?m:m.slice(0,i);'
            'if(c==="full"){var on=m.slice(5)==="1";var p=full(on);if(on&&p&&p.catch)p.catch(later);return}'
            'var o={method:"POST",headers:{"X-Nexus":T},body:m};if(m.length<60000&&new Blob([m]).size<60000)o.keepalive=true;'
            'fetch("/bridge",o).then(function(r){if(!r.ok)throw 0;return r.text()}).then(function(t){if(t)emit(t);if(c==="quit")window.close()})'
            '.catch(function(){if(c==="http"){var p=m.split("\\n");emit("http\\n"+p[1]+"\\n0\\nNexusSpace service not reachable")}'
            'else if({save:1,load:1,keep:1}[c])emit((c==="keep"?"keeperr":c+"err")+"\\nNexusSpace service not reachable")})},'
            'addEventListener:function(t,f){if(t==="message")L.push(f)},removeEventListener:function(){}};'
            'window.NEXUS_LINUX={data:%s,skin:%s,hyprland:%s,update:%s};'
            'addEventListener("pagehide",function(){var s=window.nxSnap&&window.nxSnap();if(!s)return;try{navigator.sendBeacon("/bridge?t="+T,new Blob(["save\\n"+s]))}catch(e){}});'
            'setInterval(function(){fetch("/alive?t="+T).catch(function(){})},20000);'
            '})();</script>') % (json.dumps(TOKEN), json.dumps(DATA), json.dumps(SKIN), json.dumps(HYPR), json.dumps(update_kind()))
    html = html.replace("script-src 'self'", f"script-src 'self' 'nonce-{nonce}'", 1)
    return html.replace('<head>', '<head>\n' + shim, 1).encode('utf-8')


class H(BaseHTTPRequestHandler):
    server_version = 'NexusSpace'

    def log_message(self, *a):
        pass

    def _ok(self, body=b'', ctype='text/plain; charset=utf-8'):
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host', '').rsplit(':', 1)[0] not in ('127.0.0.1', 'localhost'):
            return self.send_error(403)
        path, _, query = self.path.partition('?')
        q = urllib.parse.parse_qs(query)
        if path in ('/', '/NexusSpace.html', '/NexusSpace.de.html'):
            if not hmac.compare_digest(q.get('t', [''])[0], TOKEN):
                return self.send_error(403)
            want = q.get('lang', [''])[0]
            return self._ok(page(want if want in ('en', 'de') else lang()), 'text/html; charset=utf-8')
        if path == '/start':  # Einmal-Code gegen die Adresse mit Schlüssel tauschen (30 Sekunden gültig)
            if TICKETS.pop(q.get('k', [''])[0], 0) < time.monotonic():
                return self.send_error(403)
            self.send_response(302)
            self.send_header('Location', '/?t=' + TOKEN)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Content-Length', '0')
            return self.end_headers()
        if path == '/ticket':  # nur für einen zweiten Aufruf, der den Schlüssel aus der privaten Datei kennt
            if not hmac.compare_digest(self.headers.get('X-Nexus', ''), TOKEN):
                return self.send_error(403)
            return self._ok(new_ticket().encode())
        if path == '/alive':
            if not hmac.compare_digest(q.get('t', [''])[0], TOKEN):
                return self.send_error(403)
            _seen[0] = time.monotonic()
            return self._ok()
        if path == '/ping':  # Nachweis für einen zweiten Aufruf: HMAC über eine Zufallszahl
            c = q.get('c', [''])[0]
            if not re.fullmatch(r'[0-9a-f]{32,128}', c):
                return self.send_error(400)
            return self._ok(proof(TOKEN, c).encode())
        self.send_error(404)

    def do_POST(self):
        if self.path.split('?')[0] != '/bridge':
            return self.send_error(404)
        q = urllib.parse.parse_qs(self.path.partition('?')[2])
        if not (hmac.compare_digest(self.headers.get('X-Nexus', ''), TOKEN) or hmac.compare_digest(q.get('t', [''])[0], TOKEN)):
            return self.send_error(403)
        if self.headers.get('Host', '').rsplit(':', 1)[0] not in ('127.0.0.1', 'localhost'):
            return self.send_error(403)
        length = self.headers.get('Content-Length') or '0'
        if not re.fullmatch(r'[0-9]{1,12}', length):
            return self.send_error(400)
        n = int(length)
        if n > 512 * 1024 * 1024:
            return self.send_error(413)
        raw = self.rfile.read(n)
        if len(raw) < n:       # Verbindung mittendrin getrennt: verwerfen, nichts schreiben
            self.close_connection = True
            return
        try:
            msg = raw.decode('utf-8')
        except UnicodeDecodeError:
            msg = raw.decode('utf-8', 'replace')
            if msg.startswith('save\n'):
                msg = 'save\n'   # ungültige Zeichen nicht still ersetzen: do_save lehnt ab
        try:
            out = handle(msg)
        except Exception as e:
            print('Error:', e, file=sys.stderr)
            out = ''
        self._ok(out.encode('utf-8'))


def new_ticket():
    k = secrets.token_urlsafe(24)
    TICKETS[k] = time.monotonic() + 30
    return k


def find_browser():
    """(Befehl, Art): Art 'native', 'snap', 'flatpak' oder 'default' (Tab im Standard-Browser). None = nichts gefunden."""
    b = os.environ.get('NEXUS_BROWSER')
    for name in ([b] if b else []) + BROWSERS:
        p = shutil.which(name)
        if p:
            # Ubuntu: chromium und chromium-browser starten das Snap; es darf nur in ~/snap/chromium schreiben
            snap = '/snap/' in p or os.path.realpath(p) == '/usr/bin/snap' or \
                (name.startswith('chromium') and os.path.exists('/snap/bin/chromium'))
            return [p], 'snap' if snap else 'native'
    if shutil.which('flatpak'):
        for app in FLATPAKS:
            if subprocess.run(['flatpak', 'info', app], capture_output=True).returncode == 0:
                return ['flatpak', 'run', app], 'flatpak'
    if shutil.which('xdg-open'):
        return ['xdg-open'], 'default'
    return None


def profile_dir(browser):
    cmd, kind = browser
    if kind == 'snap':
        return os.path.expanduser('~/snap/chromium/common/nexusspace')
    if kind == 'flatpak':
        return os.path.expanduser(f'~/.var/app/{cmd[-1]}/data/nexusspace')
    return PROFILE


def start_address(browser, token, ticket):
    """Native Browser lesen die private Startdatei, alle anderen bekommen einen Einmal-Code."""
    return launch_url(token) if browser[1] == 'native' else f'http://127.0.0.1:{PORT}/start?k={ticket()}'


def prepare_profile(profile):
    """Downloads/Exporte landen ohne Nachfrage in ~/NexusSpace/Exporte."""
    pref = os.path.join(profile, 'Default', 'Preferences')
    if os.path.exists(pref):
        return
    os.makedirs(os.path.dirname(pref), exist_ok=True)
    with open(pref, 'w') as f:
        json.dump({'download': {'default_directory': EXPORTE, 'prompt_for_download': False},
                   'savefile': {'default_directory': EXPORTE},
                   'browser': {'has_seen_welcome_page': True}, 'translate': {'enabled': False}}, f)


def browser_cmd(browser, url):
    cmd, kind = browser
    if kind == 'default':
        return cmd + [url]
    flags = [
        '--app=' + url, '--user-data-dir=' + profile_dir(browser), '--class=NexusSpace', '--name=NexusSpace',
        '--no-first-run', '--no-default-browser-check', '--password-store=basic', '--disable-sync',
        '--disable-features=Translate,MediaRouter,DialMediaRouteProvider',
        # flüssiges Zoomen/Verschieben über die GPU
        '--enable-gpu-rasterization', '--enable-zero-copy', '--ignore-gpu-blocklist', '--force-dark-mode',
    ]
    if HYPR:
        # Hyprland: immer nativ Wayland (scharf bei Skalierung), keine eigenen Fensterränder – Hyprland zeichnet sie,
        # Eingabemethoden (fcitx5/Umlaute per Compose) über text-input-v3, Kachel-Layout statt „maximiert“
        flags += ['--ozone-platform=wayland', '--enable-wayland-ime', '--wayland-text-input-version=3',
                  '--enable-features=TouchpadOverscrollHistoryNavigation']
    else:
        # Wayland (KDE/GNOME/Sway) und X11 automatisch
        flags += ['--ozone-platform-hint=auto', '--enable-features=WaylandWindowDecorations,TouchpadOverscrollHistoryNavigation',
                  '--start-maximized']
    return cmd + flags + os.environ.get('NEXUS_FLAGS', '').split()


def running_token(port):
    """Läuft NexusSpace schon? Der Dienst muss nachweisen, dass er den Schlüssel aus der privaten Datei kennt."""
    try:
        with open(TOKEN_FILE, encoding='utf-8') as f:
            tok = f.read().strip()
        c = secrets.token_hex(16)
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/ping?c={c}', timeout=1.5) as r:
            answer = r.read().decode('ascii', 'replace')
        return tok if hmac.compare_digest(answer, proof(tok, c)) else None
    except Exception:
        return None


def remote_ticket(tok):
    req = urllib.request.Request(f'http://127.0.0.1:{PORT}/ticket', headers={'X-Nexus': tok})
    with urllib.request.urlopen(req, timeout=3) as r:
        return r.read().decode('ascii')


def special_shown(name):
    return any(m.get('focused') and m.get('specialWorkspace', {}).get('name') == name for m in hypr('monitors', js=True) or [])


def focus_existing():
    """Läuft NexusSpace schon in Hyprland, das Fenster nach vorne holen statt ein zweites zu öffnen."""
    if not HYPR:
        return False
    w = hypr_window()
    if not w:
        return False
    ws = str(w.get('workspace', {}).get('name', ''))
    if ws.startswith('special:') and not special_shown(ws):
        hypr('dispatch', 'togglespecialworkspace', ws.split(':', 1)[1])
    hypr('dispatch', 'focuswindow', 'address:' + w['address'])
    return True


def wait_window(sec=15):
    end = time.time() + sec
    while time.time() < end:
        w = hypr_window()
        if w:
            return w
        time.sleep(0.25)
    return None


def toggle():
    """Scratchpad: NexusSpace auf special:nexus legen und ein-/ausblenden."""
    if not HYPR:
        print(T('--toggle only works in Hyprland.', '--toggle funktioniert nur unter Hyprland.'), file=sys.stderr)
        return main()
    w = hypr_window()
    if not w:
        subprocess.Popen([sys.executable, os.path.realpath(__file__)], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        w = wait_window()
        if not w:
            return
    if w.get('workspace', {}).get('name') != 'special:' + SCRATCH:
        hypr('dispatch', 'movetoworkspacesilent', f'special:{SCRATCH},address:' + w['address'])
        if special_shown('special:' + SCRATCH):
            return hypr('dispatch', 'focuswindow', 'address:' + w['address'])
    hypr('dispatch', 'togglespecialworkspace', SCRATCH)


def show_class():
    if not HYPR:
        return print(T('No Hyprland session found.', 'Keine Hyprland-Sitzung gefunden.'))
    w = hypr_window()
    if not w:
        return print(T('NexusSpace window not found – start it first, then run again: nexusspace --class',
                       'NexusSpace-Fenster nicht gefunden – erst starten, dann nochmal: nexusspace --class'))
    print(f"class:        {w.get('class')}\ninitialClass: {w.get('initialClass')}\ntitle:        {w.get('title')}\n"
          f"workspace:    {w.get('workspace', {}).get('name')}")


def main():
    browser = find_browser()
    nobrowser = os.environ.get('NEXUS_NOBROWSER') == '1'
    if not browser and not nobrowser:
        notify(T('No browser found. Please install Chromium with your package manager.',
                 'Kein Browser gefunden. Bitte Chromium über die Paketverwaltung installieren.'))
        sys.exit(1)
    try:
        srv = ThreadingHTTPServer(('127.0.0.1', PORT), H)
    except OSError:
        tok = running_token(PORT)
        if tok:  # läuft schon – Fenster nach vorne holen oder neu öffnen
            if focus_existing():
                return
            if browser:
                subprocess.Popen(browser_cmd(browser, start_address(browser, tok, lambda: remote_ticket(tok))), start_new_session=True)
            return
        notify(T(f'Port {PORT} is used by another program. Start with NEXUS_PORT=<other port> nexusspace.',
                 f'Port {PORT} ist von einem anderen Programm belegt. Mit NEXUS_PORT=<anderer Port> nexusspace starten.'))
        sys.exit(1)
    write_private(TOKEN_FILE, TOKEN)
    tighten(STATE)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(T('NexusSpace is running on', 'NexusSpace läuft auf') + f' http://127.0.0.1:{PORT}/\n' + T('Data: ', 'Daten: ') + DATA, file=sys.stderr)
    if nobrowser:
        QUIT.wait()
        srv.shutdown()
        return restart_if_updated(srv)
    if browser[1] == 'default':
        # Tab im Standard-Browser: der Dienst endet mit „Beenden“ oder 5 Minuten nach dem Schließen des Tabs
        notify(T('No Chromium found, opening in your default browser. With Chromium, NexusSpace gets its own window.',
                 'Kein Chromium gefunden, NexusSpace öffnet im Standard-Browser. Mit Chromium bekommt es ein eigenes Fenster.'))
        subprocess.Popen(browser_cmd(browser, start_address(browser, TOKEN, new_ticket)), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _seen[0] = time.monotonic()
        while not QUIT.wait(5) and time.monotonic() - _seen[0] < 300:
            pass
        time.sleep(0.5)
        srv.shutdown()
        return restart_if_updated(srv)
    prepare_profile(profile_dir(browser))
    proc = subprocess.Popen(browser_cmd(browser, start_address(browser, TOKEN, new_ticket)), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def watch():
        QUIT.wait()
        time.sleep(0.3)
        proc.terminate()
    threading.Thread(target=watch, daemon=True).start()
    try:
        proc.wait()
    except KeyboardInterrupt:
        proc.terminate()
    time.sleep(0.5)  # letzte Speicherung abwarten
    srv.shutdown()
    restart_if_updated(srv)


if __name__ == '__main__':
    arg = sys.argv[1] if len(sys.argv) > 1 else ''
    if arg in ('-h', '--help'):
        print(__doc__)
    elif arg == '--toggle':
        toggle()
    elif arg == '--class':
        show_class()
    else:
        main()
