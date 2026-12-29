"""Gemeinsame Hilfen: startet den Linux-Dienst in einem Temp-Ordner, nie mit echten Notizen."""
import functools
import http.client
import http.server
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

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
