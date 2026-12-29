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


HUELLE = """async ([text, pw, iter, salz]) => {
  const te = new TextEncoder(), b64 = u => btoa(String.fromCharCode(...u));
  const salt = salz ? Uint8Array.from(atob(salz), c => c.charCodeAt(0)) : crypto.getRandomValues(new Uint8Array(16)), iv = crypto.getRandomValues(new Uint8Array(12));
  const base = await crypto.subtle.importKey('raw', te.encode(pw), 'PBKDF2', false, ['deriveKey']);
  const key = await crypto.subtle.deriveKey({name: 'PBKDF2', salt, iterations: iter, hash: 'SHA-256'}, base, {name: 'AES-GCM', length: 256}, false, ['encrypt']);
  const ct = new Uint8Array(await crypto.subtle.encrypt({name: 'AES-GCM', iv}, key, te.encode(text)));
  return {nxenc: 1, app: 'NexusSpace', alg: 'AES-GCM-256', kdf: 'PBKDF2-SHA256', iter, salt: b64(salt), iv: b64(iv), ct: b64(ct)};
}"""


class Verschluesselung(AppTest):
    """Fehler 3 und der normale Weg: einschalten, neu laden, entsperren, falsches Passwort."""

    def huelle(self, doc, pw, iter_, salz=None):
        """Verschlüsselte Datei wie aus einer anderen Version bauen, unabhängig vom Code der App."""
        b = self.pw.chromium.launch(executable_path=os.environ.get('NEXUS_TEST_CHROMIUM') or None)
        try:
            p = b.new_page()
            self.d.proc or self.d.start()
            p.goto(self.d.url)                 # Web Crypto braucht localhost oder https
            return p.evaluate(HUELLE, [json.dumps(doc), pw, iter_, salz])
        finally:
            b.close()
            self.d.stop()
            for n in glob.glob(os.path.join(self.d.daten, '*.json')) + glob.glob(os.path.join(self.d.backups, '*')):
                os.remove(n)

    def test_rundenzahl_der_datei_bleibt(self):
        for runden in (200000, 600000):
            with self.subTest(runden=runden):
                env = self.huelle(board('geheim'), 'richtig 1', runden)
                self.d.schreibe(env)
                self.auf()
                self.entsperren('richtig 1')
                self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['geheim'], 'entsperrt')
                self.neue_notiz('dazu')
                self.warte_auf(lambda: self.d.doc()['iv'] != env['iv'], 'gespeichert')
                neu = self.d.doc()
                self.assertEqual((neu['iter'], neu['salt']), (runden, env['salt']))
                self.assertNotIn(b'dazu', self.d.lies())
                self.zu()
                self.d.stop()
                os.rename(os.path.join(self.d.tmp, 'profil'), os.path.join(self.d.tmp, f'profil-{runden}'))   # neues Gerät
                self.auf()
                self.entsperren('richtig 1')
                self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['geheim', 'dazu'], 'mit demselben Passwort wieder offen')
                self.zu()
                self.d.stop()
                os.rename(os.path.join(self.d.tmp, 'profil'), os.path.join(self.d.tmp, f'profil2-{runden}'))

    def test_gleiches_salz_andere_runden(self):
        a = self.huelle(board('a'), 'passwort eins', 200000)
        b = self.huelle(board('b'), 'passwort eins', 300000, a['salt'])
        self.auf()
        erg = []
        for env in (a, b, a, b):
            self.p.evaluate('env => { window.erg = null; NXC.open(JSON.stringify(env)).then(t => { window.erg = JSON.parse(t).pages[0].items[0].text; }); }', env)
            if len(erg) < 2:
                self.entsperren('passwort eins')
            self.warte_auf(lambda: self.p.evaluate('window.erg'), 'geöffnet')      # beim zweiten Mal ohne Frage
            erg.append(self.p.evaluate('window.erg'))
        self.assertEqual(erg, ['a', 'b', 'a', 'b'])

    def test_unsinnige_rundenzahl(self):
        gut = self.huelle(board('x'), 'passwort eins', 200000)
        self.auf()
        for iter_ in (0, -1, 1, 1.5, 99999, 1e9, 4294967297, '600000', None, [600000]):
            with self.subTest(iter=iter_):
                msg = self.p.evaluate("async env => { try { await Promise.race([NXC.open(JSON.stringify(env)), new Promise((_, r) => setTimeout(() => r(new Error('fragt')), 400))]); return 'offen'; } catch (e) { return e.message; } }",
                                      {**gut, 'iter': iter_})
                self.assertIn('rounds', msg)
                self.assertFalse(self.p.is_visible('#nxLock'))

    def test_datei_mit_unsinniger_rundenzahl(self):
        roh = self.d.schreibe({**self.huelle(board('x'), 'passwort eins', 200000), 'iter': 5})
        self.auf()
        self.assertEqual(len(self.kopien()), 1)
        with open(self.kopien()[0], 'rb') as f:
            self.assertEqual(f.read(), roh)
        self.assertIn('rounds', self.p.inner_text('#nxFile'))

    def test_speichern_waehrend_passwortwechsel(self):
        """Während der neue Schlüssel berechnet wird, passt jede Hülle zu genau einem der beiden Passwörter."""
        self.auf()
        self.p.evaluate("async () => { await NXC.enable('erstes passwort'); }")
        huellen = self.p.evaluate("""async () => { const r = []; let fertig = false;
            const e = NXC.enable('zweites passwort').then(() => { fertig = true; });
            while (!fertig) { r.push(await NXC.seal('text')); await new Promise(x => setTimeout(x, 5)); }
            await e; r.push(await NXC.seal('text')); return r; }""")
        erste = json.loads(huellen[0])['salt']
        self.assertNotEqual(json.loads(huellen[-1])['salt'], erste)
        texte_ = self.p.evaluate("""async hs => { const r = []; for (const h of hs) r.push(await Promise.race([NXC.open(h), new Promise(x => setTimeout(() => x('fragt'), 1500))])); return r; }""", huellen)
        self.assertEqual(set(texte_), {'text'})

    def test_einschalten_neu_laden_entsperren(self):
        self.auf()
        self.neue_notiz('streng geheim')
        self.warte_auf(lambda: texte(self.d.doc()) == ['streng geheim'], 'gespeichert')
        self.verschluesseln('mein passwort')
        self.assertEqual(self.d.doc()['iter'], 600000)
        for ordner, _, namen in os.walk(self.d.data):
            for n in namen:
                with open(os.path.join(ordner, n), 'rb') as f:
                    self.assertNotIn(b'streng geheim', f.read(), n)
        self.assertNotIn('streng geheim', self.p.evaluate("localStorage.getItem('nexusspace-v1')"))
        self.neustart()
        roh = self.d.lies()
        self.assertEqual(self.p.evaluate(NOTIZEN), [])
        self.entsperren('falsch falsch')
        self.warte_auf(lambda: 'Wrong' in self.p.inner_text('#nxLock .err'), 'Meldung falsches Passwort')
        self.p.wait_for_timeout(900)
        self.assertEqual(self.d.lies(), roh, 'gesperrt wird nichts geschrieben')
        self.entsperren('mein passwort')
        self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['streng geheim'], 'entsperrt')
        self.assertFalse(self.p.is_visible('#nxLock'), 'nur eine Passwort-Frage')
        self.p.wait_for_timeout(400)
        self.neue_notiz('zweite')
        self.warte_auf(lambda: self.d.lies() != roh, 'gespeichert')
        self.assertIn('nxenc', self.d.doc())
        self.assertEqual(self.kopien(), [])
        self.assertEqual(self.fehler, [])


class SchnellesSchliessen(AppTest):
    """Fehler 4: der Stand im Browser kommt beim nächsten Start in die Datei, aber nur, wenn er sicher neuer ist."""

    def vorbereiten(self, gross=True):
        self.auf()
        self.neue_notiz('x' * 90000 if gross else 'klein')
        self.warte_auf(lambda: len(texte(self.d.doc())) == 1, 'gespeichert')
        self.p.wait_for_timeout(300)

    def schnell_zu(self, text='letzte Änderung'):
        """Ändern und sofort schließen, bevor die Datei geschrieben ist."""
        self.neue_notiz(text)
        self.p.close(run_before_unload=True)
        time.sleep(0.5)

    def vorher(self):
        return glob.glob(os.path.join(self.d.daten, 'nexusspace-vorher-*.json'))

    def fremd(self, *notizen, spaeter=60000, **mehr):
        """Datei so ändern, wie es ein anderes Gerät täte."""
        doc = self.d.doc()
        at = doc.get('savedAt') or int(time.time() * 1000)
        neu = {**board(*notizen), 'savedAt': at + spaeter, 'savedBy': 'fremdesgeraet1', **mehr}
        return self.d.schreibe({k: v for k, v in neu.items() if v is not None})

    def test_grosses_board(self):
        self.vorbereiten()
        self.schnell_zu()
        self.assertEqual(len(texte(self.d.doc())), 1, 'Voraussetzung: die Änderung fehlt in der Datei')
        self.neustart()
        self.warte_auf(lambda: 'letzte Änderung' in texte(self.d.doc()), 'Änderung nachgetragen')
        self.assertEqual(len(texte(self.d.doc())), 2)
        self.assertFalse(self.p.is_visible('#nxFile'))
        self.assertEqual(self.fehler, [])

    def test_kleines_board(self):
        self.vorbereiten(gross=False)
        self.schnell_zu()
        self.neustart()
        self.warte_auf(lambda: texte(self.d.doc()) == ['klein', 'letzte Änderung'], 'gespeichert')
        self.assertFalse(self.p.is_visible('#nxFile'))

    def test_mehrmals_schnell_zu(self):
        self.vorbereiten()
        for i in range(3):
            self.schnell_zu(f'Runde {i}')
            self.neustart()
            self.warte_auf(lambda: f'Runde {i}' in texte(self.d.doc()), 'nachgetragen')
            self.assertFalse(self.p.is_visible('#nxFile'))
        self.assertEqual(len(texte(self.d.doc())), 4)

    def test_text_beim_schreiben(self):
        """Mitten im Tippen geschlossen."""
        self.vorbereiten(gross=False)
        self.p.evaluate("() => { const it = S.items[0]; startEdit(it.id); }")
        self.p.wait_for_timeout(100)
        self.p.keyboard.type(' und mehr')
        self.p.close(run_before_unload=True)
        time.sleep(0.4)
        self.neustart()
        self.warte_auf(lambda: 'und mehr' in texte(self.d.doc())[0], 'getippter Text in der Datei')

    def test_datei_neuer(self):
        self.vorbereiten()
        self.zu()
        roh = self.fremd('vom anderen Gerät')
        self.neustart()
        self.assertEqual(self.p.evaluate(NOTIZEN), ['vom anderen Gerät'])
        self.assertEqual(texte(self.d.doc()), texte(json.loads(roh)))
        self.assertIn('x' * 100, self.p.evaluate("async () => (await idbGet('backups'))[0].json"), 'alter Stand als Backup')
        self.neue_notiz('weiter')
        self.warte_auf(lambda: texte(self.d.doc()) == ['vom anderen Gerät', 'weiter'], 'gespeichert')
        self.neustart()
        self.assertFalse(self.p.is_visible('#nxFile'))

    def beide_geaendert(self):
        self.vorbereiten()
        self.schnell_zu('nur im Browser')
        roh = self.fremd('nur in der Datei')
        self.neustart()
        self.assertTrue(self.p.is_visible('#nxFile'))
        self.neue_notiz('noch eine')
        self.p.wait_for_timeout(1500)
        self.assertEqual(self.d.lies(), roh, 'ohne Entscheidung wird nichts überschrieben')
        return roh

    def test_unklar_ohne_entscheidung(self):
        roh = self.beide_geaendert()
        self.neustart()
        self.assertTrue(self.p.is_visible('#nxFile'))
        self.assertIn('noch eine', self.p.evaluate(NOTIZEN))
        self.assertEqual(self.d.lies(), roh)

    def test_unklar_fenster_behalten(self):
        roh = self.beide_geaendert()
        self.p.click('#nxFile [data-w=browser]')
        self.warte_auf(lambda: 'nur im Browser' in texte(self.d.doc()), 'Fenster-Stand gespeichert')
        self.assertEqual(len(self.vorher()), 1)
        with open(self.vorher()[0], 'rb') as f:
            self.assertEqual(f.read(), roh)
        self.neustart()
        self.assertFalse(self.p.is_visible('#nxFile'))

    def test_unklar_datei_nehmen(self):
        self.beide_geaendert()
        self.p.click('#nxFile [data-w=file]')
        self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['nur in der Datei'], 'Datei geladen')
        self.assertIn('nur im Browser', self.p.evaluate("async () => (await idbGet('backups'))[0].json"))
        self.neustart()
        self.assertEqual(self.p.evaluate(NOTIZEN), ['nur in der Datei'])
        self.assertFalse(self.p.is_visible('#nxFile'))

    def test_altes_backup_von_hand_zurueckgelegt(self):
        self.vorbereiten(gross=False)
        alt = self.d.lies()
        self.neue_notiz('später')
        self.warte_auf(lambda: len(texte(self.d.doc())) == 2, 'gespeichert')
        self.p.wait_for_timeout(300)
        self.zu()
        self.d.schreibe(alt)
        self.neustart()
        self.assertTrue(self.p.is_visible('#nxFile'))
        self.assertEqual(self.d.lies(), alt)

    def test_stand_aus_frueherer_version(self):
        """1.7.0 hat keine Zeit gespeichert: gleicher Inhalt ohne Frage weiter, sonst fragen."""
        doc = board('alt')
        for gleich in (True, False):
            with self.subTest(gleich=gleich):
                self.auf()
                self.p.evaluate("d => { onpagehide = null; localStorage.clear(); localStorage.setItem('nexusspace-v1', d); NXLOCK = true; }", json.dumps(doc))
                self.zu()
                self.d.stop()
                roh = self.d.schreibe(doc if gleich else board('alt', 'andere Zeile'))
                self.auf()
                self.assertEqual(self.p.is_visible('#nxFile'), not gleich)
                self.assertEqual(self.p.evaluate(NOTIZEN), ['alt'])
                if not gleich:
                    self.p.wait_for_timeout(1000)
                    self.assertEqual(self.d.lies(), roh)
                self.zu()
                self.d.stop()

    def test_verschluesselt(self):
        self.vorbereiten()
        self.verschluesseln('mein passwort')
        self.neue_notiz('spät')
        self.warte_auf(lambda: self.p.evaluate("async () => (await NXC.open(localStorage.getItem('nexusspace-v1'))).includes('spät')"), 'im Browser')
        self.p.close(run_before_unload=True)
        time.sleep(0.3)
        vorher = self.d.lies()
        self.neustart()
        self.entsperren('mein passwort')
        self.warte_auf(lambda: self.d.lies() != vorher and self.p.evaluate("async t => (await NXC.open(t)).includes('spät')", self.d.lies().decode()), 'nachgetragen')
        self.assertFalse(self.p.is_visible('#nxFile'))
        self.assertFalse(self.p.is_visible('#nxLock'))

    def test_browser_speicher_voll(self):
        """Konnte der Browser seinen Stand nicht mehr ablegen, ist die Datei neuer und gewinnt."""
        self.vorbereiten(gross=False)
        self.p.evaluate("""() => { const s = Storage.prototype.setItem;
            Storage.prototype.setItem = function (k, v) { if (k === 'nexusspace-v1') throw new DOMException('voll', 'QuotaExceededError'); return s.call(this, k, v); }; }""")
        self.neue_notiz('nur in der Datei')
        self.warte_auf(lambda: len(texte(self.d.doc())) == 2, 'gespeichert')
        self.p.wait_for_timeout(300)
        self.neustart()
        self.assertEqual(self.p.evaluate(NOTIZEN), ['klein', 'nur in der Datei'])
        self.assertEqual(texte(self.d.doc()), ['klein', 'nur in der Datei'])
        self.assertFalse(self.p.is_visible('#nxFile'))

    def test_zeiten_stehen_nicht_im_export(self):
        self.vorbereiten(gross=False)
        self.assertNotIn('savedBy', self.p.evaluate('Object.keys(doc())'))


if __name__ == '__main__':", "\ndef keep_copy(kind):\n    raise OSError(28, 'No space left on device')\n\n\nif __name__ == '__main__':"))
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


HUELLE = """async ([text, pw, iter, salz]) => {
  const te = new TextEncoder(), b64 = u => btoa(String.fromCharCode(...u));
  const salt = salz ? Uint8Array.from(atob(salz), c => c.charCodeAt(0)) : crypto.getRandomValues(new Uint8Array(16)), iv = crypto.getRandomValues(new Uint8Array(12));
  const base = await crypto.subtle.importKey('raw', te.encode(pw), 'PBKDF2', false, ['deriveKey']);
  const key = await crypto.subtle.deriveKey({name: 'PBKDF2', salt, iterations: iter, hash: 'SHA-256'}, base, {name: 'AES-GCM', length: 256}, false, ['encrypt']);
  const ct = new Uint8Array(await crypto.subtle.encrypt({name: 'AES-GCM', iv}, key, te.encode(text)));
  return {nxenc: 1, app: 'NexusSpace', alg: 'AES-GCM-256', kdf: 'PBKDF2-SHA256', iter, salt: b64(salt), iv: b64(iv), ct: b64(ct)};
}"""


class Verschluesselung(AppTest):
    """Fehler 3 und der normale Weg: einschalten, neu laden, entsperren, falsches Passwort."""

    def huelle(self, doc, pw, iter_, salz=None):
        """Verschlüsselte Datei wie aus einer anderen Version bauen, unabhängig vom Code der App."""
        b = self.pw.chromium.launch(executable_path=os.environ.get('NEXUS_TEST_CHROMIUM') or None)
        try:
            p = b.new_page()
            self.d.proc or self.d.start()
            p.goto(self.d.url)                 # Web Crypto braucht localhost oder https
            return p.evaluate(HUELLE, [json.dumps(doc), pw, iter_, salz])
        finally:
            b.close()
            self.d.stop()
            for n in glob.glob(os.path.join(self.d.daten, '*.json')) + glob.glob(os.path.join(self.d.backups, '*')):
                os.remove(n)

    def test_rundenzahl_der_datei_bleibt(self):
        for runden in (200000, 600000):
            with self.subTest(runden=runden):
                env = self.huelle(board('geheim'), 'richtig 1', runden)
                self.d.schreibe(env)
                self.auf()
                self.entsperren('richtig 1')
                self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['geheim'], 'entsperrt')
                self.neue_notiz('dazu')
                self.warte_auf(lambda: self.d.doc()['iv'] != env['iv'], 'gespeichert')
                neu = self.d.doc()
                self.assertEqual((neu['iter'], neu['salt']), (runden, env['salt']))
                self.assertNotIn(b'dazu', self.d.lies())
                self.zu()
                self.d.stop()
                os.rename(os.path.join(self.d.tmp, 'profil'), os.path.join(self.d.tmp, f'profil-{runden}'))   # neues Gerät
                self.auf()
                self.entsperren('richtig 1')
                self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['geheim', 'dazu'], 'mit demselben Passwort wieder offen')
                self.zu()
                self.d.stop()
                os.rename(os.path.join(self.d.tmp, 'profil'), os.path.join(self.d.tmp, f'profil2-{runden}'))

    def test_gleiches_salz_andere_runden(self):
        a = self.huelle(board('a'), 'passwort eins', 200000)
        b = self.huelle(board('b'), 'passwort eins', 300000, a['salt'])
        self.auf()
        erg = []
        for env in (a, b, a, b):
            self.p.evaluate('env => { window.erg = null; NXC.open(JSON.stringify(env)).then(t => { window.erg = JSON.parse(t).pages[0].items[0].text; }); }', env)
            if len(erg) < 2:
                self.entsperren('passwort eins')
            self.warte_auf(lambda: self.p.evaluate('window.erg'), 'geöffnet')      # beim zweiten Mal ohne Frage
            erg.append(self.p.evaluate('window.erg'))
        self.assertEqual(erg, ['a', 'b', 'a', 'b'])

    def test_unsinnige_rundenzahl(self):
        gut = self.huelle(board('x'), 'passwort eins', 200000)
        self.auf()
        for iter_ in (0, -1, 1, 1.5, 99999, 1e9, 4294967297, '600000', None, [600000]):
            with self.subTest(iter=iter_):
                msg = self.p.evaluate("async env => { try { await Promise.race([NXC.open(JSON.stringify(env)), new Promise((_, r) => setTimeout(() => r(new Error('fragt')), 400))]); return 'offen'; } catch (e) { return e.message; } }",
                                      {**gut, 'iter': iter_})
                self.assertIn('rounds', msg)
                self.assertFalse(self.p.is_visible('#nxLock'))

    def test_datei_mit_unsinniger_rundenzahl(self):
        roh = self.d.schreibe({**self.huelle(board('x'), 'passwort eins', 200000), 'iter': 5})
        self.auf()
        self.assertEqual(len(self.kopien()), 1)
        with open(self.kopien()[0], 'rb') as f:
            self.assertEqual(f.read(), roh)
        self.assertIn('rounds', self.p.inner_text('#nxFile'))

    def test_speichern_waehrend_passwortwechsel(self):
        """Während der neue Schlüssel berechnet wird, passt jede Hülle zu genau einem der beiden Passwörter."""
        self.auf()
        self.p.evaluate("async () => { await NXC.enable('erstes passwort'); }")
        huellen = self.p.evaluate("""async () => { const r = []; let fertig = false;
            const e = NXC.enable('zweites passwort').then(() => { fertig = true; });
            while (!fertig) { r.push(await NXC.seal('text')); await new Promise(x => setTimeout(x, 5)); }
            await e; r.push(await NXC.seal('text')); return r; }""")
        erste = json.loads(huellen[0])['salt']
        self.assertNotEqual(json.loads(huellen[-1])['salt'], erste)
        texte_ = self.p.evaluate("""async hs => { const r = []; for (const h of hs) r.push(await Promise.race([NXC.open(h), new Promise(x => setTimeout(() => x('fragt'), 1500))])); return r; }""", huellen)
        self.assertEqual(set(texte_), {'text'})

    def test_einschalten_neu_laden_entsperren(self):
        self.auf()
        self.neue_notiz('streng geheim')
        self.warte_auf(lambda: texte(self.d.doc()) == ['streng geheim'], 'gespeichert')
        self.verschluesseln('mein passwort')
        self.assertEqual(self.d.doc()['iter'], 600000)
        for ordner, _, namen in os.walk(self.d.data):
            for n in namen:
                with open(os.path.join(ordner, n), 'rb') as f:
                    self.assertNotIn(b'streng geheim', f.read(), n)
        self.assertNotIn('streng geheim', self.p.evaluate("localStorage.getItem('nexusspace-v1')"))
        self.neustart()
        roh = self.d.lies()
        self.assertEqual(self.p.evaluate(NOTIZEN), [])
        self.entsperren('falsch falsch')
        self.warte_auf(lambda: 'Wrong' in self.p.inner_text('#nxLock .err'), 'Meldung falsches Passwort')
        self.p.wait_for_timeout(900)
        self.assertEqual(self.d.lies(), roh, 'gesperrt wird nichts geschrieben')
        self.entsperren('mein passwort')
        self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['streng geheim'], 'entsperrt')
        self.assertFalse(self.p.is_visible('#nxLock'), 'nur eine Passwort-Frage')
        self.p.wait_for_timeout(400)
        self.neue_notiz('zweite')
        self.warte_auf(lambda: self.d.lies() != roh, 'gespeichert')
        self.assertIn('nxenc', self.d.doc())
        self.assertEqual(self.kopien(), [])
        self.assertEqual(self.fehler, [])


class SchnellesSchliessen(AppTest):
    """Fehler 4: der Stand im Browser kommt beim nächsten Start in die Datei, aber nur, wenn er sicher neuer ist."""

    def vorbereiten(self, gross=True):
        self.auf()
        self.neue_notiz('x' * 90000 if gross else 'klein')
        self.warte_auf(lambda: len(texte(self.d.doc())) == 1, 'gespeichert')
        self.p.wait_for_timeout(300)

    def schnell_zu(self, text='letzte Änderung'):
        """Ändern und sofort schließen, bevor die Datei geschrieben ist."""
        self.neue_notiz(text)
        self.p.close(run_before_unload=True)
        time.sleep(0.5)

    def vorher(self):
        return glob.glob(os.path.join(self.d.daten, 'nexusspace-vorher-*.json'))

    def fremd(self, *notizen, spaeter=60000, **mehr):
        """Datei so ändern, wie es ein anderes Gerät täte."""
        doc = self.d.doc()
        at = doc.get('savedAt') or int(time.time() * 1000)
        neu = {**board(*notizen), 'savedAt': at + spaeter, 'savedBy': 'fremdesgeraet1', **mehr}
        return self.d.schreibe({k: v for k, v in neu.items() if v is not None})

    def test_grosses_board(self):
        self.vorbereiten()
        self.schnell_zu()
        self.assertEqual(len(texte(self.d.doc())), 1, 'Voraussetzung: die Änderung fehlt in der Datei')
        self.neustart()
        self.warte_auf(lambda: 'letzte Änderung' in texte(self.d.doc()), 'Änderung nachgetragen')
        self.assertEqual(len(texte(self.d.doc())), 2)
        self.assertFalse(self.p.is_visible('#nxFile'))
        self.assertEqual(self.fehler, [])

    def test_kleines_board(self):
        self.vorbereiten(gross=False)
        self.schnell_zu()
        self.neustart()
        self.warte_auf(lambda: texte(self.d.doc()) == ['klein', 'letzte Änderung'], 'gespeichert')
        self.assertFalse(self.p.is_visible('#nxFile'))

    def test_mehrmals_schnell_zu(self):
        self.vorbereiten()
        for i in range(3):
            self.schnell_zu(f'Runde {i}')
            self.neustart()
            self.warte_auf(lambda: f'Runde {i}' in texte(self.d.doc()), 'nachgetragen')
            self.assertFalse(self.p.is_visible('#nxFile'))
        self.assertEqual(len(texte(self.d.doc())), 4)

    def test_text_beim_schreiben(self):
        """Mitten im Tippen geschlossen."""
        self.vorbereiten(gross=False)
        self.p.evaluate("() => { const it = S.items[0]; startEdit(it.id); }")
        self.p.wait_for_timeout(100)
        self.p.keyboard.type(' und mehr')
        self.p.close(run_before_unload=True)
        time.sleep(0.4)
        self.neustart()
        self.warte_auf(lambda: 'und mehr' in texte(self.d.doc())[0], 'getippter Text in der Datei')

    def test_datei_neuer(self):
        self.vorbereiten()
        self.zu()
        roh = self.fremd('vom anderen Gerät')
        self.neustart()
        self.assertEqual(self.p.evaluate(NOTIZEN), ['vom anderen Gerät'])
        self.assertEqual(texte(self.d.doc()), texte(json.loads(roh)))
        self.assertIn('x' * 100, self.p.evaluate("async () => (await idbGet('backups'))[0].json"), 'alter Stand als Backup')
        self.neue_notiz('weiter')
        self.warte_auf(lambda: texte(self.d.doc()) == ['vom anderen Gerät', 'weiter'], 'gespeichert')
        self.neustart()
        self.assertFalse(self.p.is_visible('#nxFile'))

    def beide_geaendert(self):
        self.vorbereiten()
        self.schnell_zu('nur im Browser')
        roh = self.fremd('nur in der Datei')
        self.neustart()
        self.assertTrue(self.p.is_visible('#nxFile'))
        self.neue_notiz('noch eine')
        self.p.wait_for_timeout(1500)
        self.assertEqual(self.d.lies(), roh, 'ohne Entscheidung wird nichts überschrieben')
        return roh

    def test_unklar_ohne_entscheidung(self):
        roh = self.beide_geaendert()
        self.neustart()
        self.assertTrue(self.p.is_visible('#nxFile'))
        self.assertIn('noch eine', self.p.evaluate(NOTIZEN))
        self.assertEqual(self.d.lies(), roh)

    def test_unklar_fenster_behalten(self):
        roh = self.beide_geaendert()
        self.p.click('#nxFile [data-w=browser]')
        self.warte_auf(lambda: 'nur im Browser' in texte(self.d.doc()), 'Fenster-Stand gespeichert')
        self.assertEqual(len(self.vorher()), 1)
        with open(self.vorher()[0], 'rb') as f:
            self.assertEqual(f.read(), roh)
        self.neustart()
        self.assertFalse(self.p.is_visible('#nxFile'))

    def test_unklar_datei_nehmen(self):
        self.beide_geaendert()
        self.p.click('#nxFile [data-w=file]')
        self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['nur in der Datei'], 'Datei geladen')
        self.assertIn('nur im Browser', self.p.evaluate("async () => (await idbGet('backups'))[0].json"))
        self.neustart()
        self.assertEqual(self.p.evaluate(NOTIZEN), ['nur in der Datei'])
        self.assertFalse(self.p.is_visible('#nxFile'))

    def test_altes_backup_von_hand_zurueckgelegt(self):
        self.vorbereiten(gross=False)
        alt = self.d.lies()
        self.neue_notiz('später')
        self.warte_auf(lambda: len(texte(self.d.doc())) == 2, 'gespeichert')
        self.p.wait_for_timeout(300)
        self.zu()
        self.d.schreibe(alt)
        self.neustart()
        self.assertTrue(self.p.is_visible('#nxFile'))
        self.assertEqual(self.d.lies(), alt)

    def test_stand_aus_frueherer_version(self):
        """1.7.0 hat keine Zeit gespeichert: gleicher Inhalt ohne Frage weiter, sonst fragen."""
        doc = board('alt')
        for gleich in (True, False):
            with self.subTest(gleich=gleich):
                self.auf()
                self.p.evaluate("d => { onpagehide = null; localStorage.clear(); localStorage.setItem('nexusspace-v1', d); NXLOCK = true; }", json.dumps(doc))
                self.zu()
                self.d.stop()
                roh = self.d.schreibe(doc if gleich else board('alt', 'andere Zeile'))
                self.auf()
                self.assertEqual(self.p.is_visible('#nxFile'), not gleich)
                self.assertEqual(self.p.evaluate(NOTIZEN), ['alt'])
                if not gleich:
                    self.p.wait_for_timeout(1000)
                    self.assertEqual(self.d.lies(), roh)
                self.zu()
                self.d.stop()

    def test_verschluesselt(self):
        self.vorbereiten()
        self.verschluesseln('mein passwort')
        self.neue_notiz('spät')
        self.warte_auf(lambda: self.p.evaluate("async () => (await NXC.open(localStorage.getItem('nexusspace-v1'))).includes('spät')"), 'im Browser')
        self.p.close(run_before_unload=True)
        time.sleep(0.3)
        vorher = self.d.lies()
        self.neustart()
        self.entsperren('mein passwort')
        self.warte_auf(lambda: self.d.lies() != vorher and self.p.evaluate("async t => (await NXC.open(t)).includes('spät')", self.d.lies().decode()), 'nachgetragen')
        self.assertFalse(self.p.is_visible('#nxFile'))
        self.assertFalse(self.p.is_visible('#nxLock'))

    def test_browser_speicher_voll(self):
        """Konnte der Browser seinen Stand nicht mehr ablegen, ist die Datei neuer und gewinnt."""
        self.vorbereiten(gross=False)
        self.p.evaluate("""() => { const s = Storage.prototype.setItem;
            Storage.prototype.setItem = function (k, v) { if (k === 'nexusspace-v1') throw new DOMException('voll', 'QuotaExceededError'); return s.call(this, k, v); }; }""")
        self.neue_notiz('nur in der Datei')
        self.warte_auf(lambda: len(texte(self.d.doc())) == 2, 'gespeichert')
        self.p.wait_for_timeout(300)
        self.neustart()
        self.assertEqual(self.p.evaluate(NOTIZEN), ['klein', 'nur in der Datei'])
        self.assertEqual(texte(self.d.doc()), ['klein', 'nur in der Datei'])
        self.assertFalse(self.p.is_visible('#nxFile'))

    def test_zeiten_stehen_nicht_im_export(self):
        self.vorbereiten(gross=False)
        self.assertNotIn('savedBy', self.p.evaluate('Object.keys(doc())'))


class Ordnerwechsel(AppTest):
    """Windows: Speicherort auf einen Ordner umstellen, in dem schon Notizen liegen. Nachgestellt mit der Nachricht „switch“."""

    def wechseln(self, inhalt):
        roh = self.d.schreibe(inhalt)
        self.p.route('**/bridge', lambda r: r.fulfill(body='switch\n') if r.request.post_data == 'test' else r.fallback())
        self.p.evaluate("() => NATIVE.postMessage('test')")
        return roh

    def test_vorhandene_notizen_werden_geladen(self):
        self.auf()
        self.neue_notiz('alter Ordner')
        self.warte_auf(lambda: texte(self.d.doc()) == ['alter Ordner'], 'gespeichert')
        self.p.wait_for_timeout(300)
        roh = self.wechseln(board('im neuen Ordner'))
        self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['im neuen Ordner'], 'geladen')
        self.p.wait_for_timeout(800)
        self.assertEqual(texte(self.d.doc()), ['im neuen Ordner'])
        self.assertIn('alter Ordner', self.p.evaluate("async () => (await idbGet('backups'))[0].json"))
        self.assertFalse(self.p.is_visible('#nxFile'))


if __name__ == '__main__':
    unittest.main()
