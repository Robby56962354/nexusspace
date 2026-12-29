"""Tests für den Linux-Dienst, nur Python-Standardbibliothek.

    python3 -m unittest tests.test_dienst -v
"""
import base64
import http.server
import json
import os
import socket
import threading
import time
import unittest

from tests.umgebung import Dienst, board


class DienstTest(unittest.TestCase):
    def setUp(self):
        self.d = Dienst()
        self.addCleanup(self.d.weg)


class Laden(DienstTest):
    def test_datei_fehlt(self):
        self.d.start()
        self.assertEqual(self.d.bridge('load'), 'load\n')

    def test_gute_datei(self):
        roh = self.d.schreibe(board('Grüße 👋'))
        self.d.start()
        self.assertEqual(self.d.bridge('load'), 'load\n' + roh.decode())

    def test_lesefehler(self):
        os.makedirs(self.d.datei)
        self.d.start()
        self.assertRegex(self.d.bridge('load'), r'^loaderr\n.+')

    def test_kein_text(self):
        self.d.start()
        for roh in (b'', b'  \n', b'{"a":"\xff"}'):
            with self.subTest(roh=roh):
                self.d.schreibe(roh)
                self.assertEqual(self.d.bridge('load'), 'loadbad\n')

    def test_kopie(self):
        roh = self.d.schreibe(b'{kaputt \xff')
        self.d.start()
        name = self.d.bridge('keep\nbeschaedigt')
        self.assertRegex(name, r'^kept\nnexusspace-beschaedigt-[\d_-]+\.json$')
        self.assertEqual(self.d.bridge('keep\nbeschaedigt'), name, 'gleicher Inhalt wird nicht doppelt gesichert')
        with open(os.path.join(self.d.daten, name[5:]), 'rb') as f:
            self.assertEqual(f.read(), roh)
        self.d.schreibe(b'{anders')
        self.assertNotEqual(self.d.bridge('keep\nbeschaedigt'), name)

    def test_kopie_nur_mit_bekanntem_namen(self):
        self.d.schreibe('{}')
        self.d.start()
        for art in ('', '../x', 'beschaedigt/../../x', 'anders'):
            self.assertEqual(self.d.bridge('keep\n' + art), 'keeperr\n')
        self.assertEqual(sorted(os.listdir(self.d.daten)), ['Backups', 'nexusspace.json'])


class Speichern(DienstTest):
    """Fehler 2: abgebrochenes oder kaputtes Speichern lässt die gute Datei in Ruhe."""

    def setUp(self):
        super().setUp()
        self.roh = self.d.schreibe(board('gut'))
        self.d.start()

    def unveraendert(self):
        self.assertEqual(self.d.lies(), self.roh)
        self.assertEqual(os.listdir(self.d.backups), [])

    def test_verbindung_bricht_ab(self):
        for teil in (b'save\n{"pages":[', b'save\n' + json.dumps(board('halb')).encode()):
            with self.subTest(teil=teil[:20]):
                s = socket.create_connection(('127.0.0.1', self.d.port), 5)
                s.sendall(f'POST /bridge HTTP/1.1\r\nHost: 127.0.0.1\r\nX-Nexus: {self.d.token}\r\nContent-Length: 5000\r\n\r\n'.encode() + teil)
                s.close()
                time.sleep(0.4)
                self.unveraendert()

    def test_kein_json_objekt(self):
        for js in ('{kaputt', '{"a":1', '{"a":1}}', '[1]', 'null', '', '{' + '"a":{' * 20000):
            with self.subTest(js=js[:12]):
                self.assertRegex(self.d.bridge('save\n' + js), r'^saveerr\n.+')
                self.unveraendert()

    def test_kaputtes_utf8(self):
        self.assertRegex(self.d.bridge(b'save\n{"a":"\xff"}'), r'^saveerr\n.+')
        self.unveraendert()

    def test_falsche_laenge(self):
        for n in ('abc', '-5'):
            with self.subTest(n=n):
                s = socket.create_connection(('127.0.0.1', self.d.port), 5)
                self.addCleanup(s.close)
                s.sendall(f'POST /bridge HTTP/1.1\r\nHost: 127.0.0.1\r\nX-Nexus: {self.d.token}\r\nContent-Length: {n}\r\n\r\nsave\n{{}}'.encode())
                self.assertIn(b' 4', s.recv(200).split(b'\r\n')[0])
                self.unveraendert()

    def test_gutes_speichern(self):
        for neu in (board('neu ÄÖÜ 👋'), {'nxenc': 1, 'app': 'NexusSpace', 'iter': 600000, 'salt': 'AA==', 'iv': 'AA==', 'ct': 'AA=='}):
            js = json.dumps(neu, ensure_ascii=False)
            self.assertFalse(self.d.bridge('save\n' + js).startswith('saveerr'))
            self.assertEqual(self.d.lies().decode(), js)
        self.assertEqual(os.stat(self.d.datei).st_mode & 0o077, 0)


class Zugriff(DienstTest):
    def setUp(self):
        super().setUp()
        self.roh = self.d.schreibe(board('geheim'))
        self.d.start()

    def test_ohne_schluessel(self):
        for kopf in ({}, {'X-Nexus': 'falsch'}, {'X-Nexus': self.d.token[:-1]}):
            for msg in ('load', 'save\n{}', 'keep\nbeschaedigt', 'quit'):
                self.assertEqual(self.d.bridge(msg, kopf), 403)
        for pfad in ('/', '/?t=falsch', '/alive', '/ticket', '/start?k=x', '/NexusSpace.html'):
            s, text = self.d.anfrage('GET', pfad)
            self.assertEqual(s, 403, pfad)
            self.assertNotIn(self.d.token, text)
        self.assertEqual(self.d.lies(), self.roh)

    def test_fremder_host(self):
        for host in ('evil.example', 'evil.example:80', '127.0.0.1.evil.example', '192.168.1.5'):
            kopf = {'X-Nexus': self.d.token, 'Host': host}
            self.assertEqual(self.d.bridge('load', kopf), 403)
            self.assertEqual(self.d.anfrage('GET', '/?t=' + self.d.token, headers={'Host': host})[0], 403)

    def test_seite_mit_schluessel(self):
        s, html = self.d.anfrage('GET', '/?t=' + self.d.token)
        self.assertEqual(s, 200)
        self.assertIn("script-src 'self' 'nonce-", html)

    def test_unbekannte_pfade(self):
        for pfad in ('/nexusspace.json', '/../nexusspace.py', '/Daten/nexusspace.json'):
            self.assertEqual(self.d.anfrage('GET', pfad + '?t=' + self.d.token)[0], 404)


class Anhaenge(DienstTest):
    def setUp(self):
        super().setUp()
        self.d.start()

    def ablegen(self, aid, name, inhalt=b'inhalt'):
        self.d.bridge(f'att\n{aid}\n{name}\n' + base64.b64encode(inhalt).decode())

    def liste(self):
        return sorted(os.listdir(self.d.anhaenge))

    def test_pfad_tricks(self):
        for aid, name in (('a1', '../../raus.txt'), ('../../a2', 'x.txt'), ('/etc/a3', '/etc/passwd'), ('a4', '..\\..\\raus.txt'),
                          ('..', '..'), ('a5', 'x\x00.txt'), ('', '')):
            self.ablegen(aid, name)
        self.assertEqual(len(self.liste()), 6)      # ('..', '..') und ('', '') heißen beide datei_datei
        for n in self.liste():
            self.assertTrue(os.path.isfile(os.path.join(self.d.anhaenge, n)))
        for ordner, _, namen in os.walk(self.d.tmp):
            for n in namen:
                with open(os.path.join(ordner, n), 'rb') as f:
                    if f.read(20).startswith(b'inhalt'):
                        self.assertEqual(ordner, self.d.anhaenge, n)
        ziel = os.path.join(self.d.data, 'bleibt.txt')
        with open(ziel, 'w') as f:
            f.write('x')
        self.d.bridge('delatt\n..\n../bleibt.txt')
        self.assertTrue(os.path.exists(ziel))

    def test_lange_namen(self):
        """Fehler 5: das Dateisystem zählt Bytes, nicht Zeichen; die Endung muss bleiben."""
        for aid, name in (('lang', 'a' * 300 + '.pdf'), ('umlaut', 'ü' * 140 + '.docx'), ('emoji', '😀' * 100 + '.png'),
                          ('i' * 64, 'ß' * 200 + '.txt'), ('tar', 'ö' * 200 + '.tar.gz'), ('ohne', 'é' * 200)):
            with self.subTest(aid=aid):
                self.ablegen(aid, name, name.encode())
                da = [n for n in self.liste() if n.startswith(aid + '_')]
                self.assertEqual(len(da), 1, 'gespeichert')
                self.assertLessEqual(len(os.fsencode(da[0])), 255)
                self.assertEqual(os.path.splitext(da[0])[1], os.path.splitext(name)[1])
                with open(os.path.join(self.d.anhaenge, da[0]), 'rb') as f:
                    self.assertEqual(f.read(), name.encode())
                self.d.bridge(f'delatt\n{aid}\n{name}')
                self.assertEqual([n for n in self.liste() if n.startswith(aid + '_')], [], 'wieder gefunden und gelöscht')

    def test_kurze_namen_bleiben_gleich(self):
        for name in ('Rechnung.pdf', 'a' * 146 + '.pdf', 'Übersicht März.xlsx', 'ohne endung', 'ü' * 120 + '.txt'):
            self.ablegen('k', name)
            self.assertIn('k_' + name, self.liste())

    def test_schon_gespeicherte_werden_gefunden(self):
        """Früher wurde nach 150 Zeichen abgeschnitten, auch mitten in der Endung."""
        name = 'b' * 148 + '.pdf'
        os.makedirs(self.d.anhaenge, exist_ok=True)
        alt = os.path.join(self.d.anhaenge, 'alt1_' + name[:150])
        with open(alt, 'wb') as f:
            f.write(b'alt')
        self.d.bridge(f'delatt\nalt1\n{name}')
        self.assertFalse(os.path.exists(alt))


class Ollama(DienstTest):
    """Notizen dürfen nur an Ollama auf diesem Rechner gehen."""

    def test_sperre(self):
        self.d.start()
        aufrufe = []

        class Falle(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                aufrufe.append(self.path)
                self.send_response(200)
                self.end_headers()

            def log_message(self, *a):
                pass
        srv = http.server.HTTPServer(('127.0.0.1', 0), Falle)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        for url in (f'http://127.0.0.1:{srv.server_port}/api/tags', 'http://example.com:11434/api/tags', 'http://127.0.0.1.example.com:11434/api/tags',
                    'http://127.0.0.1:11434@example.com/api/tags', 'http://127.0.0.1:11434/', 'http://127.0.0.1:11434/x/api/tags',
                    'http://127.0.0.1:11434/api/../x', 'http://192.168.1.2:11434/api/tags', 'http://127.0.0.1:80/api/tags',
                    'file:///etc/passwd', 'ftp://127.0.0.1:11434/api/x', 'http://127.0.0.1:abc/api/x', ''):
            with self.subTest(url=url):
                self.assertRegex(self.d.bridge(f'http\n7\nGET\n{url}\n'), r'^http\n7\n0\n(Only|Nur) ')
        self.assertEqual(aufrufe, [])

    def test_erlaubt(self):
        gesehen = []

        class Ersatz(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                gesehen.append((self.path, self.rfile.read(int(self.headers['Content-Length']))))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'ok')

            def do_GET(self):          # Weiterleitung nach außen: darf nicht verfolgt werden
                self.send_response(302)
                self.send_header('Location', 'http://127.0.0.1:11434/api/ziel')
                self.end_headers()
                gesehen.append(self.path)

            def log_message(self, *a):
                pass
        try:
            srv = http.server.HTTPServer(('127.0.0.1', 11434), Ersatz)
        except OSError:
            self.skipTest('Port 11434 ist belegt (läuft Ollama?)')
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.d.start()
        self.assertEqual(self.d.bridge('http\n1\nPOST\nhttp://localhost:11434/api/chat\n{"a":1}'), 'http\n1\n200\nok')
        self.assertTrue(self.d.bridge('http\n2\nGET\nhttp://127.0.0.1:11434/api/weg\n').startswith('http\n2\n302\n'))
        self.assertEqual(gesehen, [('/api/chat', b'{"a":1}'), '/api/weg'])


if __name__ == '__main__':
    unittest.main()
