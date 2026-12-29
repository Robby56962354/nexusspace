"""Browser-Tests (Playwright, Chromium) gegen den echten Linux-Dienst in einem Temp-Ordner.

    python3 -m unittest tests.test_app -v

NEXUS_TEST_CHROMIUM=/pfad/chrome benutzt einen vorhandenen Browser.
"""
import glob
import json
import os
import time
import unittest

from playwright.sync_api import sync_playwright

from tests.umgebung import Dienst, board, texte

# Einrichtung, Rundgang und Neuigkeiten sind schon erledigt
FERTIG = """for (const [k, v] of [['nexus-settings', '{"setup":1,"tour":1,"fullscreen":false}'], ['nx-news', '1.7.0-4'], ['nx-ver', '1.7.0 Alpha']])
  if (localStorage.getItem(k) === null) localStorage.setItem(k, v);"""
NOTIZEN = 'S.pages.flatMap(p => p.items.map(i => i.text))'


class AppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()

    @classmethod
    def tearDownClass(cls):
        cls.pw.stop()

    def setUp(self):
        self.d = Dienst()
        self.addCleanup(self.d.weg)
        self.ctx = None
        self.addCleanup(self.zu)
        self.fragen = []

    # ---------- Ablauf ----------
    def auf(self, warte=True):
        """Dienst und App starten. Das Browser-Profil bleibt über mehrere Starts gleich."""
        if not self.d.proc:
            self.d.start()
        if not self.ctx:
            self.ctx = self.pw.chromium.launch_persistent_context(
                os.path.join(self.d.tmp, 'profil'), headless=True, viewport={'width': 1200, 'height': 800},
                executable_path=os.environ.get('NEXUS_TEST_CHROMIUM') or None)
            self.ctx.add_init_script(FERTIG)
        self.p = self.ctx.new_page()
        self.p.on('dialog', self.antwort)
        self.fehler = []
        self.p.on('pageerror', lambda e: self.fehler.append(str(e)))
        self.p.goto(self.d.url)
        if warte:
            self.p.wait_for_timeout(900)
        return self.p

    def antwort(self, dialog):
        self.fragen.append(dialog.message)
        dialog.accept()

    def zu(self):
        if self.ctx:
            self.ctx.close()
            self.ctx = None

    def neustart(self):
        self.zu()
        self.d.stop()
        return self.auf()

    def neue_notiz(self, text):
        self.p.evaluate("""t => { S.items.push({id: uid(), type: 'note', x: 40, y: 200, w: 210, h: 56, text: t, done: false, color: '#c8c8d4'}); commit(); }""", text)

    def warte_auf(self, bedingung, was, sek=6):
        ende = time.time() + sek
        while time.time() < ende:
            try:
                if bedingung():
                    return
            except (OSError, ValueError):
                pass
            self.p.wait_for_timeout(100)
        self.fail('nicht eingetreten: ' + was)

    def kopien(self):
        return sorted(glob.glob(os.path.join(self.d.daten, 'nexusspace-beschaedigt-*.json')))

    def entsperren(self, passwort):
        self.p.wait_for_selector('#nxLock:not([hidden])')
        self.p.fill('#nxLock .p1', passwort)
        self.p.click('#nxLock .ok')

    def verschluesseln(self, passwort):
        """Verschlüsselung über die Einstellungen einschalten, wie ein Mensch es tut."""
        self.p.evaluate('() => { encSet(); }')
        self.p.wait_for_selector('#nxLock .p2:not([hidden])')
        self.p.fill('#nxLock .p1', passwort)
        self.p.fill('#nxLock .p2', passwort)
        self.p.click('#nxLock .ok')
        self.warte_auf(lambda: self.p.evaluate('NXC.on()') and 'nxenc' in self.d.doc(), 'Datei verschlüsselt', 15)
        self.p.wait_for_timeout(500)


class BeschaedigteDatei(AppTest):
    """Fehler 1: eine beschädigte Notizdatei darf nie ohne Kopie und Warnung ersetzt werden."""

    def pruefe_kopie(self, roh):
        self.assertEqual(len(self.kopien()), 1, 'genau eine Kopie')
        with open(self.kopien()[0], 'rb') as f:
            self.assertEqual(f.read(), roh, 'Kopie ist unverändert')
        self.assertEqual(os.stat(self.kopien()[0]).st_mode & 0o077, 0, 'nur für den eigenen Benutzer lesbar')
        self.assertIn(os.path.basename(self.kopien()[0]), self.p.inner_text('#nxFile'))

    def test_kaputtes_json_leeres_profil(self):
        roh = self.d.schreibe('{"pages":[{"items":[{"text":"wichtig"')
        self.auf()
        self.pruefe_kopie(roh)
        self.p.wait_for_timeout(2600)      # länger als eine normale Meldung
        self.assertTrue(self.p.is_visible('#nxFile'), 'Warnung bleibt stehen')
        self.neue_notiz('danach')
        self.warte_auf(lambda: 'danach' in texte(self.d.doc()), 'nach der Kopie wird wieder gespeichert')
        self.pruefe_kopie(roh)

    def test_kaputte_datei_mit_stand_im_browser(self):
        self.auf()
        self.neue_notiz('aus dem Browser')
        self.warte_auf(lambda: 'aus dem Browser' in texte(self.d.doc()), 'gespeichert')
        self.zu()
        roh = self.d.schreibe(self.d.lies()[:40])
        self.neustart()
        self.pruefe_kopie(roh)
        self.warte_auf(lambda: 'aus dem Browser' in texte(self.d.doc()), 'Stand aus dem Browser wiederhergestellt')

    def test_gueltiges_json_ohne_notizen(self):
        roh = self.d.schreibe('{"foo": 1}')
        self.auf()
        self.pruefe_kopie(roh)

    def test_kaputtes_utf8_und_leere_datei(self):
        for roh in (b'{"pages":[{"items":[{"text":"\xff\xfe"}]}]}', b'', b'\0' * 64):
            with self.subTest(roh=roh[:8]):
                self.d.schreibe(roh)
                self.auf()
                self.pruefe_kopie(roh)
                self.zu()
                self.d.weg()
                self.d = Dienst()
        self.addCleanup(self.d.weg)

    def test_kopie_klappt_nicht_dann_nicht_speichern(self):
        roh = self.d.schreibe('{kaputt')
        self.d.start()
        self.d.bridge('lang\nen')
        os.chmod(self.d.daten, 0o500)
        if os.access(self.d.daten, os.W_OK):   # root ignoriert Rechte: Kopieren auf anderem Weg verhindern
            os.chmod(self.d.daten, 0o700)
            self.d.stop()
            with open(os.path.join(self.d.app, 'nexusspace.py'), encoding='utf-8') as f:
                src = f.read()
            with open(os.path.join(self.d.app, 'nexusspace.py'), 'w', encoding='utf-8') as f:
                f.write(src.replace("\nif __name__ == '__main__':", "\ndef keep_copy(kind):\n    raise OSError(28, 'No space left on device')\n\n\nif __name__ == '__main__':"))
        self.auf()
        self.neue_notiz('darf nicht in die Datei')
        self.p.wait_for_timeout(1800)
        self.assertEqual(self.d.lies(), roh)
        self.assertTrue(self.p.is_visible('#nxFile'))
        self.zu()                              # auch nicht beim Schließen
        time.sleep(0.5)
        self.assertEqual(self.d.lies(), roh)

    def test_lesefehler_ist_nicht_datei_fehlt(self):
        os.makedirs(self.d.datei)              # ein Ordner statt der Datei: Lesen schlägt fehl
        self.auf()
        self.assertTrue(self.p.is_visible('#nxFile'))
        self.neue_notiz('x')
        self.p.wait_for_timeout(1500)
        self.assertTrue(os.path.isdir(self.d.datei))
        self.assertEqual(os.listdir(self.d.backups), [])

    def test_vor_dem_laden_wird_nichts_geschrieben(self):
        roh = self.d.schreibe(board('alt'))
        halt = []
        self.d.start()
        self.ctx = self.pw.chromium.launch_persistent_context(
            os.path.join(self.d.tmp, 'profil'), headless=True, executable_path=os.environ.get('NEXUS_TEST_CHROMIUM') or None)
        self.ctx.add_init_script(FERTIG)

        def bremse(route):                     # Antwort auf "load" zurückhalten
            if route.request.post_data == 'load':
                halt.append(route)
            else:
                route.continue_()
        self.ctx.route('**/bridge', bremse)
        self.auf()
        self.neue_notiz('zu früh')
        self.p.wait_for_timeout(1500)
        self.assertEqual(self.d.lies(), roh)
        self.p.evaluate("dispatchEvent(new Event('pagehide'))")
        self.p.wait_for_timeout(300)
        self.assertEqual(self.d.lies(), roh)
        self.assertEqual(len(halt), 1)
        halt[0].continue_()
        self.p.wait_for_timeout(800)
        self.assertIn('alt', texte(self.d.doc()))

    def test_ohne_datei_keine_warnung(self):
        self.auf()
        self.assertFalse(self.p.is_visible('#nxFile'))
        self.neue_notiz('erste')
        self.warte_auf(lambda: texte(self.d.doc()) == ['erste'], 'gespeichert')
        self.assertEqual(self.kopien(), [])
        self.assertEqual(self.fehler, [])

    def test_gute_datei_wird_geladen(self):
        self.d.schreibe(board('hallo'))
        self.auf()
        self.assertEqual(self.p.evaluate(NOTIZEN), ['hallo'])
        self.assertFalse(self.p.is_visible('#nxFile'))
        self.neue_notiz('neu')
        self.warte_auf(lambda: texte(self.d.doc()) == ['hallo', 'neu'], 'gespeichert')


if __name__ == '__main__':
    unittest.main()
