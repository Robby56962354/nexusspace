"""Tests für den Linux-Dienst, nur Python-Standardbibliothek.

    python3 -m unittest tests.test_dienst -v
"""
import base64
import http.server
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import unittest

from tests.umgebung import ROOT, Dienst, DienstMitUpdates, Veroeffentlichung, board, pruefschluessel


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


class Installation(DienstTest):
    """install.sh in einem eigenen HOME, danach wie über das App-Menü gestartet."""

    def setUp(self):
        super().setUp()
        self.env = self.d.umgebung()
        paket = os.path.join(self.d.tmp, 'paket')
        os.makedirs(paket)
        for ordner, namen in (('linux', ('install.sh', 'nexusspace.py', 'nexusspace.png')),
                              ('app', ('NexusSpace.html', 'NexusSpace.de.html')),
                              ('.', ('LICENSE', 'THIRD-PARTY-NOTICES.md', 'PRIVACY.md', 'DATENSCHUTZ.md'))):
            for n in namen:
                shutil.copy(os.path.join(ROOT, ordner, n), paket)
        # Ersatzbefehle, damit install.sh nichts nachinstallieren will
        stubs = os.path.join(self.d.tmp, 'bin')
        os.makedirs(stubs)
        for n in ('chromium', 'xdg-open', 'notify-send', 'sudo'):
            with open(os.path.join(stubs, n), 'w') as f:
                f.write('#!/bin/sh\nexit 0\n')
            os.chmod(os.path.join(stubs, n), 0o755)
        self.env['PATH'] = stubs + os.pathsep + self.env['PATH']
        subprocess.run(['bash', os.path.join(paket, 'install.sh')], env=self.env, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.state = os.path.join(self.d.tmp, 'share', 'nexusspace')
        self.programm = os.path.join(self.state, 'app', 'nexusspace.py')

    def einmal(self, befehl):
        token = os.path.join(self.state, 'token')
        if os.path.exists(token):
            os.remove(token)
        p = subprocess.Popen(befehl, env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(200):
                if os.path.exists(token):
                    try:
                        socket.create_connection(('127.0.0.1', self.d.port), 1).close()
                        return
                    except OSError:
                        pass
                self.assertIsNone(p.poll(), 'Programm hat sich beendet')
                time.sleep(0.05)
            self.fail('Programm startet nicht')
        finally:
            p.terminate()
            p.wait(10)

    def test_startet_mehrmals(self):
        for _ in range(3):
            self.einmal([self.programm])
        self.assertEqual(os.stat(self.programm).st_mode & 0o777, 0o700)

    def test_gesperrtes_programm_wird_repariert(self):
        """1.6.8 bis 1.7.1 nahmen dem Programm das Ausführrecht. Ein Start über python3 oder das AppImage gibt es zurück."""
        os.chmod(self.programm, 0o600)
        self.einmal([sys.executable, self.programm])
        self.einmal([self.programm])

    def test_andere_dateien_bleiben_privat(self):
        profil = os.path.join(self.state, 'chromium')
        os.makedirs(profil, exist_ok=True)
        geheim = os.path.join(profil, 'Cookies')
        with open(geheim, 'w') as f:
            f.write('x')
        os.chmod(geheim, 0o755)
        self.einmal([self.programm])
        self.assertEqual(os.stat(geheim).st_mode & 0o777, 0o600)
        self.assertEqual(os.stat(self.state).st_mode & 0o777, 0o700)


class Updates(unittest.TestCase):
    def setUp(self):
        self.seite = Veroeffentlichung()
        self.addCleanup(self.seite.stop)
        self.d = DienstMitUpdates(self.seite)
        self.addCleanup(self.d.weg)
        self.alt = self.d.version()

    def inhalt(self):
        r = {}
        for n in sorted(os.listdir(self.d.app)):
            if os.path.isfile(os.path.join(self.d.app, n)):
                with open(os.path.join(self.d.app, n), 'rb') as f:
                    r[n] = f.read()
        return r

    def test_ohne_schluessel_keine_verbindung(self):
        with open(self.d.programm, encoding='utf-8') as f:
            s = f.read()
        with open(self.d.programm, 'w', encoding='utf-8') as f:
            f.write(s.replace(pruefschluessel()[1], ''))
        self.d.start()
        for was in ('check', 'load', 'restart', 'news'):
            self.assertEqual(self.d.update(was), {'state': 'none'})
        self.assertEqual(self.seite.abrufe, [])

    def test_starten_fragt_nicht_bei_github(self):
        self.d.start()
        self.d.bridge('load')
        self.assertEqual(self.seite.abrufe, [])

    def test_neue_version_installieren(self):
        roh = self.d.schreibe(board('bleibt da'))
        self.d.start()
        self.assertEqual(self.d.update('check'), {'state': 'new', 'name': '9.9.9 Alpha', 'can': True})
        self.assertEqual(self.d.version(), self.alt)
        self.assertEqual(self.d.update('load'), {'state': 'ready'})
        self.assertEqual(self.d.version(), self.alt, 'laden ändert noch nichts')
        self.assertEqual(self.d.update('restart'), {'state': 'restart'})
        self.assertTrue(self.d.neu_gestartet(), 'die neue Version läuft')
        self.assertEqual(self.d.version(), '9.9.9')
        self.assertEqual(self.d.lies(), roh)
        self.assertTrue(os.access(self.d.programm, os.X_OK))
        kopien = os.listdir(self.d.backups)
        self.assertEqual(len(kopien), 1)
        with open(os.path.join(self.d.backups, kopien[0]), 'rb') as f:
            self.assertEqual(f.read(), roh)
        self.assertFalse(os.path.exists(os.path.join(self.d.tmp, 'share', 'nexusspace', 'update')))

    def test_gleiche_oder_aeltere_version(self):
        self.d.start()
        for v in (self.alt, '1.0.99'):
            self.seite.version = v
            self.seite.unterschreibe()
            self.assertEqual(self.d.update('check'), {'state': 'none'})

    def test_release_ohne_beschreibung(self):
        self.d.start()
        sig = self.seite.dateien.pop('update.txt.sig')
        self.assertEqual(self.d.update('check')['state'], 'error', 'Unterschrift fehlt')
        self.seite.dateien['update.txt.sig'] = sig
        del self.seite.dateien['update.txt']
        self.assertEqual(self.d.update('check'), {'state': 'none'})

    def test_falsche_unterschrift(self):
        self.d.start()
        fremd = os.path.join(self.d.tmp, 'fremd.pem')
        subprocess.run(['openssl', 'genrsa', '-out', fremd, '3072'], check=True, capture_output=True)
        self.seite.unterschreibe(fremd)
        self.assertEqual(self.d.update('check')['state'], 'error')
        self.seite.unterschreibe()
        gut = dict(self.seite.dateien)
        for name, raw in (('update.txt', gut['update.txt'].replace(b'9.9.9', b'9.9.8')), ('update.txt.sig', b''), ('update.txt.sig', b'AAAA'), ('update.txt.sig', b'\xff')):
            with self.subTest(name=name, raw=raw[:20]):
                self.seite.dateien = {**gut, name: raw}
                self.assertEqual(self.d.update('check')['state'], 'error')
        self.assertEqual(self.d.update('load')['state'], 'failed')
        self.assertIsNone(self.d.update('restart'))

    def test_beschaedigtes_paket(self):
        self.d.start()
        self.d.update('check')
        gut, vorher = self.seite.dateien['NexusSpace-Arch-Linux.zip'], self.inhalt()
        for raw in (gut[:-1], gut + b'x', gut[:-1] + bytes([gut[-1] ^ 1]), None):
            self.seite.dateien['NexusSpace-Arch-Linux.zip'] = raw
            self.assertEqual(self.d.update('load')['state'], 'failed')
            self.assertIsNone(self.d.update('restart'))
        self.assertEqual(self.inhalt(), vorher)

    def test_fehler_beim_installieren(self):
        self.seite.paket(b'echo kaputt > "$XDG_DATA_HOME/nexusspace/app/NexusSpace.html"; echo Platte voll >&2; exit 1\n')
        self.seite.unterschreibe()
        vorher = self.inhalt()
        self.d.start()
        self.d.update('check')
        self.d.update('load')
        self.assertEqual(self.d.update('restart'), {'state': 'failed', 'msg': 'Platte voll'})
        self.assertEqual(self.inhalt(), vorher, 'die alte Version ist wieder vollständig da')
        self.assertEqual(self.d.bridge('load'), 'load\n')

    def test_nur_hinweis_wenn_nicht_installiert(self):
        d = DienstMitUpdates(self.seite, installiert=False)
        self.addCleanup(d.weg)
        d.start()
        self.assertEqual(d.update('check'), {'state': 'new', 'name': '9.9.9 Alpha', 'can': False})
        self.assertEqual(d.update('load')['state'], 'failed')

    def test_nicht_erreichbar(self):
        self.d.start()
        self.seite.stop()
        self.seite.stop = lambda: None
        self.assertEqual(self.d.update('check')['state'], 'error')

    def test_gleicher_schluessel_in_beiden_programmen(self):
        from tools import update
        self.assertEqual(len(base64.b64decode(update.built_in_key())), 384)


if __name__ == '__main__':
    unittest.main()
