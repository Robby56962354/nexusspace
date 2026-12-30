"""Gemeinsame Hilfen: startet den Linux-Dienst in einem Temp-Ordner, nie mit echten Notizen."""
import atexit
import base64
import functools
import hashlib
import http.client
import http.server
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def freier_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def notiz(text, nid='n1'):
    return {'id': nid, 'type': 'note', 'x': 0, 'y': 0, 'w': 210, 'h': 56, 'text': text, 'color': '#c8c8d4'}


def board(*texte, **extra):
    """Ein kleines, gültiges Notizdokument."""
    return {'app': 'NexusSpace', 'version': 'test', 'cur': 'p1', 'archive': [],
            'pages': [{'id': 'p1', 'name': 'Page 1', 'items': [notiz(t, f'n{i}') for i, t in enumerate(texte)],
                       'conns': [], 'strokes': [], 'view': {'x': 100, 'y': 100, 'z': 1}}], **extra}


def texte(doc):
    return [i.get('text') for p in doc['pages'] for i in p['items']]


class Dienst:
    def __init__(self):
        self.tmp = tempfile.mkdtemp(prefix='nexus-test-')
        self.app = os.path.join(self.tmp, 'app')
        os.makedirs(self.app)
        shutil.copy(os.path.join(ROOT, 'linux', 'nexusspace.py'), self.app)
        for n in ('NexusSpace.html', 'NexusSpace.de.html'):
            shutil.copy(os.path.join(ROOT, 'app', n), self.app)
        self.data = os.path.join(self.tmp, 'notizen')
        self.daten = os.path.join(self.data, 'Daten')
        self.anhaenge = os.path.join(self.data, 'Anhaenge')
        self.backups = os.path.join(self.daten, 'Backups')
        self.datei = os.path.join(self.daten, 'nexusspace.json')
        self.port = freier_port()
        self.proc = None
        os.makedirs(self.daten)

    def umgebung(self):
        home = os.path.join(self.tmp, 'home')
        os.makedirs(home, exist_ok=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith(('NEXUS_', 'HYPRLAND'))}
        env.update(HOME=home, NEXUS_DATA=self.data, XDG_DATA_HOME=os.path.join(self.tmp, 'share'),
                   NEXUS_PORT=str(self.port), NEXUS_NOBROWSER='1')
        return env

    def start(self):
        tokenfile = os.path.join(self.tmp, 'share', 'nexusspace', 'token')
        if os.path.exists(tokenfile):
            os.remove(tokenfile)
        self.proc = subprocess.Popen([sys.executable, os.path.join(self.app, 'nexusspace.py')], env=self.umgebung(),
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(200):
            if os.path.exists(tokenfile):
                with open(tokenfile) as f:
                    self.token = f.read()
                try:
                    socket.create_connection(('127.0.0.1', self.port), 1).close()
                    if self.token:
                        return self
                except OSError:
                    pass
            time.sleep(0.05)
        raise RuntimeError('Dienst startet nicht')

    def stop(self):
        if self.proc:
            self.proc.terminate()
            self.proc.wait(10)
            self.proc = None

    def weg(self):
        self.stop()
        if not os.path.exists(self.tmp):
            return
        subprocess.run(['chmod', '-R', 'u+rwX', self.tmp], check=False)
        shutil.rmtree(self.tmp, ignore_errors=True)

    @property
    def url(self):
        return f'http://127.0.0.1:{self.port}/?t={self.token}'

    def anfrage(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        try:
            c.request(method, path, body, headers or {})
            r = c.getresponse()
            return r.status, r.read().decode('utf-8', 'replace')
        finally:
            c.close()

    def bridge(self, msg, headers=None):
        """Nachricht an den Dienst wie aus der App, mit gültigem Schlüssel."""
        s, t = self.anfrage('POST', '/bridge', msg.encode('utf-8') if isinstance(msg, str) else msg,
                            {'X-Nexus': self.token} if headers is None else headers)
        return t if s == 200 else s

    def schreibe(self, inhalt):
        roh = inhalt if isinstance(inhalt, bytes) else (inhalt if isinstance(inhalt, str) else json.dumps(inhalt)).encode('utf-8')
        with open(self.datei, 'wb') as f:
            f.write(roh)
        return roh

    def lies(self):
        with open(self.datei, 'rb') as f:
            return f.read()

    def doc(self):
        return json.loads(self.lies())


@functools.lru_cache(None)
def pruefschluessel():
    """Schlüsselpaar nur für die Tests: (Pfad zum privaten Schlüssel, RSA-Modul in base64)."""
    pfad = os.path.join(tempfile.mkdtemp(prefix='nexus-key-'), 'key.pem')
    atexit.register(shutil.rmtree, os.path.dirname(pfad), True)
    subprocess.run(['openssl', 'genrsa', '-out', pfad, '3072'], check=True, capture_output=True)
    mod = subprocess.run(['openssl', 'rsa', '-in', pfad, '-noout', '-modulus'], check=True, capture_output=True, text=True).stdout
    return pfad, base64.b64encode(bytes.fromhex(mod.strip().split('=')[1])).decode()


class Veroeffentlichung:
    """Kleiner lokaler Ersatz für die Release-Seite. Mit dem echten GitHub sprechen die Tests nie."""
    def __init__(self, version='9.9.9'):
        self.version, self.dateien, self.abrufe = version, {}, []
        aussen = self

        class Antwort(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                aussen.abrufe.append(self.path)
                raw = aussen.dateien.get(self.path.rsplit('/', 1)[1])
                self.send_response(200 if raw is not None else 404)
                self.end_headers()
                self.wfile.write(raw or b'')
        self.srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Antwort)
        self.url = f'http://127.0.0.1:{self.srv.server_address[1]}/releases'
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.paket()
        self.unterschreibe()

    def paket(self, installer=None):
        puffer = io.BytesIO()
        with zipfile.ZipFile(puffer, 'w') as z:
            for ordner, namen in (('linux', ('nexusspace.py', 'install.sh', 'nexusspace.png')), ('app', ('NexusSpace.html', 'NexusSpace.de.html')),
                                  ('', ('LICENSE', 'THIRD-PARTY-NOTICES.md', 'PRIVACY.md', 'DATENSCHUTZ.md'))):
                for n in namen:
                    with open(os.path.join(ROOT, ordner, n), 'rb') as f:
                        raw = f.read()
                    if n.endswith('.html'):
                        raw = re.sub(rb'<small>Version [\d.]+', b'<small>Version ' + self.version.encode(), raw)
                    if n == 'install.sh' and installer is not None:
                        raw = installer
                    z.writestr('NexusSpace-neu/' + n, raw)
        self.dateien['NexusSpace-Arch-Linux.zip'] = puffer.getvalue()

    def unterschreibe(self, schluessel=None):
        text = f'nexusspace-update 1\nversion {self.version}\nname {self.version} Alpha\ntag v{self.version}-alpha\n'
        for n, raw in self.dateien.items():
            if n.startswith('NexusSpace-'):
                text += f'file {n} {len(raw)} {hashlib.sha256(raw).hexdigest()}\n'
        sig = subprocess.run(['openssl', 'dgst', '-sha256', '-sign', schluessel or pruefschluessel()[0]], input=text.encode(), check=True, capture_output=True).stdout
        self.dateien.update({'update.txt': text.encode(), 'update.txt.sig': base64.b64encode(sig) + b'\n'})

    def stop(self):
        self.srv.shutdown()
        self.srv.server_close()


class DienstMitUpdates(Dienst):
    """Wie mit install.sh installiert, mit dem Schlüssel der Tests und der Release-Seite der Tests."""
    def __init__(self, seite, installiert=True):
        super().__init__()
        if installiert:
            ziel = os.path.join(self.tmp, 'share', 'nexusspace', 'app')
            shutil.copytree(self.app, ziel)
            self.app = ziel
        self.programm = os.path.join(self.app, 'nexusspace.py')
        with open(self.programm, encoding='utf-8') as f:
            s = f.read()
        s = re.sub(r"(?m)^UPDATE_KEY = '.*'$", f"UPDATE_KEY = '{pruefschluessel()[1]}'", s)
        s = re.sub(r"(?m)^RELEASES = '.*'$", f"RELEASES = '{seite.url}'", s)
        with open(self.programm, 'w', encoding='utf-8') as f:
            f.write(s)

    def update(self, was):
        antwort = self.bridge('update\n' + was)
        return json.loads(antwort[7:]) if antwort else None

    def version(self):
        with open(os.path.join(self.app, 'NexusSpace.html'), encoding='utf-8') as f:
            return re.search(r'<small>Version ([\d.]+)', f.read())[1]

    def neu_gestartet(self, sek=15):
        """Nach dem Update: der alte Dienst ist beendet, der neue hat einen neuen Schlüssel."""
        alt, ende = self.token, time.time() + sek
        while time.time() < ende:
            try:
                with open(os.path.join(self.tmp, 'share', 'nexusspace', 'token')) as f:
                    self.token = f.read()
                if self.token and self.token != alt and self.anfrage('GET', '/alive?t=' + self.token)[0] == 200:
                    self.extern = True
                    return True
            except OSError:
                pass
            time.sleep(0.1)
        return False

    def stop(self):
        if getattr(self, 'extern', False):       # vom alten Dienst gestartet, also höflich beenden
            self.extern = False
            try:
                self.bridge('quit')
            except OSError:
                pass
            time.sleep(0.5)
        super().stop()


class WebSeite:
    """Die gebaute Web-Version über einen kleinen lokalen Server; statt der Notizdatei zählt nur der Browser-Speicher."""
    def __init__(self):
        self.tmp = tempfile.mkdtemp(prefix='nexus-web-')
        self.proc = None

    def start(self):
        class Still(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        port = getattr(self, 'port', 0)      # nach einem Neustart gleiche Adresse, sonst wäre der Browser-Speicher leer
        self.proc = http.server.ThreadingHTTPServer(('127.0.0.1', port), functools.partial(Still, directory=os.path.join(ROOT, 'web')))
        self.port = self.proc.server_address[1]
        self.url = f'http://127.0.0.1:{self.port}/index.html'
        threading.Thread(target=self.proc.serve_forever, daemon=True).start()
        return self

    def stop(self):
        if self.proc:
            self.proc.shutdown()
            self.proc.server_close()
            self.proc = None

    def weg(self):
        self.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)
