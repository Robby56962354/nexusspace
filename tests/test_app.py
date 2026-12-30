"""Browser-Tests (Playwright, Chromium) gegen den echten Linux-Dienst in einem Temp-Ordner.

    python3 -m unittest tests.test_app -v

NEXUS_TEST_CHROMIUM=/pfad/chrome benutzt einen vorhandenen Browser.
"""
import glob
import json
import os
import re
import shutil
import time
import unittest

from playwright.sync_api import Error, sync_playwright

from tests.umgebung import board, Dienst, DienstMitUpdates, ROOT, texte, Veroeffentlichung, WebSeite

with open(os.path.join(ROOT, 'app', 'NexusSpace.html'), encoding='utf-8') as _f:
    VERSION = re.search(r"const APP_VERSION='([^']+)'", _f.read()).group(1)

# Einrichtung, Rundgang und Neuigkeiten sind schon erledigt
FERTIG = """for (const [k, v] of [['nexus-settings', '{"setup":1,"tour":1,"upd":0,"fullscreen":false}'], ['nx-news', '1.7.0-4'], ['nx-ver', '%s']])
  if (localStorage.getItem(k) === null) localStorage.setItem(k, v);""" % VERSION
NOTIZEN = 'S.pages.flatMap(p => p.items.map(i => i.text))'


class AppTest(unittest.TestCase):
    dienst = True       # False: Web-Version ohne Notizdatei
    vorab = FERTIG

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
            self.ctx.add_init_script(self.vorab)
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

    def warte_auf_feld(self, feld):
        """Das Passwort-Fenster setzt den Cursor kurz nach dem Öffnen; wer vorher tippt, landet im falschen Feld."""
        self.p.wait_for_function("f => document.activeElement === document.querySelector('#nxLock ' + f)", arg=feld)

    def entsperren(self, passwort):
        self.p.wait_for_selector('#nxLock:not([hidden])')
        self.warte_auf_feld('.p1')
        self.p.fill('#nxLock .p1', passwort)
        self.p.click('#nxLock .ok')

    def verschluesseln(self, passwort, hinweis=''):
        """Verschlüsselung über die Einstellungen einschalten, wie ein Mensch es tut."""
        self.p.evaluate('() => { encSet(); }')
        self.p.wait_for_selector('#nxLock .p2:not([hidden])')
        self.warte_auf_feld('.p1')
        self.p.fill('#nxLock .p1', passwort)
        self.p.fill('#nxLock .p2', passwort)
        self.p.fill('#nxLock .hn', hinweis)
        self.p.click('#nxLock .ok')
        code = self.code_bestaetigen()
        self.warte_auf(lambda: self.p.evaluate("() => NXC.on() && NXC.isEnv(localStorage.getItem('nexusspace-v1'))") and (not self.dienst or 'nxenc' in self.d.doc()), 'Datei verschlüsselt', 15)
        self.p.wait_for_timeout(500)
        return code

    def code_bestaetigen(self):
        self.p.wait_for_selector('#nxCode')
        code = self.p.inner_text('#nxCode .code').replace('\n', '-')
        self.p.check('#nxCode .chk')
        self.p.click('#nxCode .ok')
        return code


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
        # Browser offen lassen: Chromium schreibt seinen Speicher erst verzögert auf die Platte
        self.p.close()
        self.d.stop()
        roh = self.d.schreibe(self.d.lies()[:40])
        self.auf()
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
        self.ctx.add_init_script(self.vorab)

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


class PasswortVergessen(AppTest):
    """Wiederherstellungscode, Notfallblatt und Hinweis."""
    huelle = Verschluesselung.huelle

    def start(self, hinweis=''):
        self.auf()
        self.neue_notiz('streng geheim')
        self.warte_auf(lambda: texte(self.d.doc()) == ['streng geheim'], 'gespeichert')
        return self.verschluesseln('altes passwort', hinweis)

    def mit_code(self, code):
        self.p.wait_for_selector('#nxLock .fg')
        if not self.p.is_visible('#nxLock .rc'):
            self.p.click('#nxLock .fg')
            self.warte_auf_feld('.rc')
        self.p.fill('#nxLock .rc', code)
        self.p.click('#nxLock .ok')

    def neues_passwort(self, pw):
        self.p.wait_for_selector('#nxLock .p2:not([hidden])')
        self.warte_auf_feld('.p1')
        self.p.fill('#nxLock .p1', pw)
        self.p.fill('#nxLock .p2', pw)
        self.p.click('#nxLock .ok')
        return self.code_bestaetigen()

    def neues_geraet(self):
        """Nur die Notizdatei bleibt, das Browser-Profil ist leer."""
        self.zu()
        self.d.stop()
        shutil.rmtree(os.path.join(self.d.tmp, 'profil'))

    def test_code_und_neues_passwort(self):
        code = self.start()
        self.assertRegex(code, r'^([0-9A-HJKMNP-TV-Z]{4}-){6}[0-9A-HJKMNP-TV-Z]{4}$')
        for ordner, _, namen in os.walk(self.d.data):
            for n in namen:
                with open(os.path.join(ordner, n), 'rb') as f:
                    roh = f.read()
                self.assertNotIn(code.encode(), roh)
                self.assertNotIn(code.replace('-', '').encode(), roh)
        self.assertNotIn(code, self.p.evaluate('JSON.stringify(localStorage)'))
        self.neustart()
        roh = self.d.lies()
        self.mit_code(code.lower().replace('-', ' ').replace('0', 'o').replace('1', 'l'))
        neu = self.neues_passwort('neues passwort')
        self.assertNotEqual(neu, code)
        self.warte_auf(lambda: not self.p.evaluate('encBusy'), 'fertig')
        self.assertNotEqual(self.d.doc()['salt'], json.loads(roh)['salt'], 'mit der Fertigmeldung steht der neue Schlüssel schon in der Datei')
        self.assertEqual(self.p.evaluate(NOTIZEN), ['streng geheim'])
        self.neues_geraet()
        self.auf()
        self.entsperren('altes passwort')
        self.warte_auf(lambda: 'Wrong' in self.p.inner_text('#nxLock .err'), 'altes Passwort gilt nicht mehr')
        self.mit_code(code)
        self.warte_auf(lambda: 'does not belong' in self.p.inner_text('#nxLock .err'), 'alter Code gilt nicht mehr')
        self.p.click('#nxLock .fg')
        self.entsperren('neues passwort')
        self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['streng geheim'], 'neues Passwort gilt')
        self.neues_geraet()
        self.auf()
        self.mit_code(neu)
        self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['streng geheim'], 'neuer Code gilt, auch auf einem neuen Gerät')
        self.assertEqual(self.fehler, [])
        self.assertEqual(self.kopien(), [])

    def test_abbrechen_aendert_nichts(self):
        code = self.start()
        self.neustart()
        roh = self.d.lies()
        self.mit_code(code)
        self.p.wait_for_selector('#nxLock .p2:not([hidden])')
        self.warte_auf_feld('.p1')
        self.p.fill('#nxLock .p1', 'neues passwort')
        self.p.fill('#nxLock .p2', 'neues passwort')
        self.p.click('#nxLock .ok')
        self.p.wait_for_selector('#nxCode')
        self.assertTrue(self.p.is_disabled('#nxCode .ok'), 'erst nach dem Häkchen')
        self.p.click('#nxCode .c')
        self.warte_auf(lambda: any('old password still applies' in f for f in self.fragen), 'Hinweis')
        self.neue_notiz('danach')
        # jedes Speichern ändert die Hülle, darum auf den Inhalt warten: erst Browser-Speicher, dann Datei
        self.warte_auf(lambda: self.p.evaluate("async () => (await NXC.open(localStorage.getItem('nexusspace-v1'))).includes('danach')"), 'im Browser')
        self.warte_auf(lambda: self.p.evaluate("async t => (await NXC.open(t)).includes('danach')", self.d.lies().decode()), 'in der Datei')
        self.assertEqual(self.d.doc()['salt'], json.loads(roh)['salt'])
        self.assertEqual(self.d.doc()['rec'], json.loads(roh)['rec'])
        self.neustart()
        self.entsperren('altes passwort')
        self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['streng geheim', 'danach'], 'altes Passwort gilt weiter')

    def test_falsche_codes(self):
        code = self.start()
        self.neustart()
        roh = self.d.lies()
        ohne = code.replace('-', '')
        for i in (0, 13, 27):
            falsch = ohne[:i] + ('A' if ohne[i] != 'A' else 'B') + ohne[i + 1:]
            self.mit_code(falsch)
            self.assertIn('typo', self.p.inner_text('#nxLock .err'))
        self.mit_code(ohne[:-3])
        self.assertIn('28', self.p.inner_text('#nxLock .err'))
        fremd = self.p.evaluate("async () => (await NXC.prepare('irgendein passwort', '')).code")
        self.mit_code(fremd)
        self.warte_auf(lambda: 'does not belong' in self.p.inner_text('#nxLock .err'), 'fremder Code')
        self.assertEqual(self.p.evaluate(NOTIZEN), [])
        self.assertEqual(self.d.lies(), roh)
        self.mit_code(code)
        self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['streng geheim'], 'richtiger Code')

    def test_hinweis(self):
        self.start('Urlaub <b>2019</b>')
        self.neustart()
        self.p.wait_for_selector('#nxLock .p1')
        self.assertFalse(self.p.is_visible('#nxLock .hi'), 'erst nach einem falschen Versuch')
        self.entsperren('falsch falsch')
        self.warte_auf(lambda: self.p.is_visible('#nxLock .hi'), 'Hinweis')
        self.assertEqual(self.p.inner_text('#nxLock .hi'), 'Your hint: Urlaub <b>2019</b>')

    def test_hinweis_ohne_passwort(self):
        self.auf()
        self.p.evaluate('() => { encSet(); }')
        self.p.wait_for_selector('#nxLock .p2:not([hidden])')
        self.warte_auf_feld('.p1')
        self.p.fill('#nxLock .p1', 'Mein Passwort')
        self.p.fill('#nxLock .p2', 'Mein Passwort')
        self.p.fill('#nxLock .hn', 'es ist mein passwort!')
        self.p.click('#nxLock .ok')
        self.assertIn('must not contain', self.p.inner_text('#nxLock .err'))
        self.assertFalse(self.p.evaluate('NXC.on()'))

    def test_alte_datei_ohne_code(self):
        """Datei aus 1.7.x: öffnet mit dem Passwort, ein Code lässt sich nachträglich erstellen."""
        self.d.schreibe(self.huelle(board('von früher'), 'altes passwort', 600000))
        self.auf()
        self.p.wait_for_selector('#nxLock .fg')
        self.p.click('#nxLock .fg')
        self.assertIn('no recovery code', self.p.inner_text('#nxLock .t'))
        self.assertFalse(self.p.is_visible('#nxLock .rc'))
        self.p.click('#nxLock .fg')
        self.entsperren('altes passwort')
        self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['von früher'], 'offen')
        self.p.wait_for_timeout(500)
        self.p.evaluate('() => { renderEnc(); encRenew(); }')
        self.p.wait_for_selector('#nxLock .p1')
        self.entsperren('falsch falsch')
        self.warte_auf(lambda: 'Wrong' in self.p.inner_text('#nxLock .err'), 'Passwort wird geprüft')
        self.entsperren('altes passwort')
        code = self.code_bestaetigen()
        self.warte_auf(lambda: 'rec' in self.d.doc(), 'gespeichert')
        self.p.wait_for_timeout(500)
        self.neues_geraet()
        self.auf()
        self.mit_code(code)
        self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['von früher'], 'mit Code offen')

    def test_format_bleibt_lesbar(self):
        """Eine Datei mit Code lässt sich wie bisher nur mit dem Passwort öffnen (so liest sie 1.7.x), unabhängig vom Code der App."""
        self.start('Hinweis')
        env = self.d.doc()
        self.assertEqual((env['nxenc'], env['kdf'], env['iter']), (1, 'PBKDF2-SHA256', 600000))
        klar = self.p.evaluate("""async ([env, pw]) => {
          const ub = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
          const base = await crypto.subtle.importKey('raw', new TextEncoder().encode(pw), 'PBKDF2', false, ['deriveKey']);
          const key = await crypto.subtle.deriveKey({name: 'PBKDF2', salt: ub(env.salt), iterations: env.iter, hash: 'SHA-256'}, base, {name: 'AES-GCM', length: 256}, false, ['decrypt']);
          return new TextDecoder().decode(await crypto.subtle.decrypt({name: 'AES-GCM', iv: ub(env.iv)}, key, ub(env.ct))); }""", [env, 'altes passwort'])
        self.assertEqual(texte(json.loads(klar)), ['streng geheim'])

    def test_kaputter_zusatz(self):
        """Unsinn in rec oder hint sperrt niemanden aus: das Passwort gilt weiter."""
        self.start()
        gut = self.d.doc()
        for rec in (None, 5, {}, {'v': 2, 'salt': 'AA==', 'iv': 'AA==', 'k': 'AA=='}, {'v': 1, 'salt': '%', 'iv': '%', 'k': '%'}):
            with self.subTest(rec=rec):
                self.neues_geraet()
                self.d.schreibe({**gut, 'rec': rec, 'hint': ['x']})
                self.auf()
                self.p.wait_for_selector('#nxLock .fg')
                self.p.click('#nxLock .fg')
                if self.p.is_visible('#nxLock .rc'):
                    self.p.fill('#nxLock .rc', self.p.evaluate("async () => (await NXC.prepare('irgendein passwort', '')).code"))
                    self.p.click('#nxLock .ok')
                    self.warte_auf(lambda: 'does not belong' in self.p.inner_text('#nxLock .err'), 'Meldung')
                self.p.click('#nxLock .fg')
                self.entsperren('altes passwort')
                self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['streng geheim'], 'offen')

    def test_blatt(self):
        self.auf()
        self.p.evaluate('() => { window.print = () => { window.gedruckt = [document.documentElement.className, !!document.querySelector("#nxSheet img").naturalWidth]; }; encSet(); }')
        self.p.fill('#nxLock .p1', 'mein passwort')
        self.p.fill('#nxLock .p2', 'mein passwort')
        self.p.click('#nxLock .ok')
        self.p.wait_for_selector('#nxCode')
        with self.p.expect_download() as dl:
            self.p.click('#nxCode .sv')
        self.assertEqual(dl.value.suggested_filename, 'NexusSpace emergency sheet.pdf')
        with open(dl.value.path(), 'rb') as f:
            pdf = f.read()
        self.assertTrue(pdf.startswith(b'%PDF-1.4'))
        self.assertIn(b'/MediaBox [0 0 595.50 842.25]', pdf)
        self.p.click('#nxCode .pr')
        self.warte_auf(lambda: self.p.evaluate('window.gedruckt'), 'gedruckt')
        self.assertIn('nxsheet', self.p.evaluate('window.gedruckt')[0])
        self.assertTrue(self.p.evaluate('window.gedruckt')[1])
        self.p.evaluate("dispatchEvent(new Event('afterprint'))")
        self.assertFalse(self.p.evaluate("!!document.querySelector('#nxSheet')"))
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

    def test_gleicher_inhalt_von_geraet_mit_falscher_uhr(self):
        """Gleicher Inhalt, aber die Uhr des anderen Geräts geht vor: spätere Änderungen hier bleiben trotzdem neuer."""
        self.vorbereiten()
        self.zu()
        doc = self.d.doc()
        self.d.schreibe({**doc, 'savedAt': doc['savedAt'] + 86400000, 'savedBy': 'fremdesgeraet1'})
        self.neustart()
        self.schnell_zu()
        self.neustart()
        self.assertIn('letzte Änderung', self.p.evaluate(NOTIZEN))
        self.warte_auf(lambda: 'letzte Änderung' in texte(self.d.doc()), 'nachgetragen')

    def test_viele_umlaute(self):
        """Der Browser begrenzt keepalive nach Bytes: unter 60000 Zeichen, aber über 64 KB."""
        self.auf()
        self.neue_notiz('ü' * 45000)
        self.warte_auf(lambda: texte(self.d.doc()) == ['ü' * 45000], 'gespeichert')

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


SICHTBAR = "() => { const d = document.querySelector('#nxTwo'); return d && d.open ? d.dataset.m : ''; }"
# alles, was die Seite im Browser gespeichert hat (Marke des Fensters ausgenommen)
SPEICHER = """async () => { const l = {}; for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); if (k !== 'nx-win') l[k] = localStorage.getItem(k); }
  const d = {}; for (const k of (await idbKeys()).sort()) d[k] = JSON.stringify(await idbGet(k)); return JSON.stringify([Object.entries(l).sort(), d]); }"""


class ZweiFenster:
    """Zwei Fenster im selben Browser-Profil. Läuft einmal mit dem Linux-Dienst und einmal mit der Web-Version."""

    def fenster(self, warte=900, vorher=''):
        p = self.ctx.new_page()
        p.on('dialog', self.antwort)
        p.on('pageerror', lambda e: self.fehler.append(str(e)))
        if vorher:
            p.add_init_script(vorher)
        p.goto(self.d.url)
        p.wait_for_timeout(warte)
        return p

    def notiz(self, p, text):
        p.evaluate("t => { S.items.push({id: uid(), type: 'note', x: 40, y: 200, w: 210, h: 56, text: t, done: false, color: '#c8c8d4'}); commit(); }", text)

    def zustand(self, p, erwartet, sek=8):
        self.warte_auf(lambda: p.evaluate(SICHTBAR) == erwartet, f'Anzeige „{erwartet}“, ist „{p.evaluate(SICHTBAR)}“', sek)

    def hier_weiter(self, p):
        """„Hier weiterarbeiten“ drücken und warten, bis das Fenster neu geladen und aktiv ist."""
        p.bring_to_front()
        p.click('#nxTwo .btn:last-child')
        self.aktiv(p)

    def aktiv(self, p, sek=10):
        def ja():
            try:
                return p.evaluate("() => NXW.on() && !document.querySelector('#nxTwo').open")
            except Exception:       # lädt gerade neu
                return False
        self.warte_auf(ja, 'Fenster ist aktiv', sek)

    def notizen(self, p):
        return sorted(p.evaluate(NOTIZEN))

    def endstand(self, *erwartet):
        """Alles schließen, neu öffnen: stehen alle Notizen da (und beim Dienst auch in der Datei)?"""
        self.neustart()
        self.assertEqual(self.notizen(self.p), sorted(erwartet))
        if self.dienst:
            self.warte_auf(lambda: sorted(texte(self.d.doc())) == sorted(erwartet), 'in der Notizdatei')
        self.assertEqual(self.fehler, [])

    def test_wie_gemeldet(self):
        """Fenster 1 ändert, Fenster 2 ändert, beide zu: nichts darf fehlen."""
        a = self.auf()
        b = self.fenster()
        self.notiz(a, 'aus Fenster 1')
        a.wait_for_timeout(2000)
        if b.evaluate(SICHTBAR):
            self.hier_weiter(b)
        self.notiz(b, 'aus Fenster 2')
        b.wait_for_timeout(1000)
        b.close(run_before_unload=True)
        a.close(run_before_unload=True)
        time.sleep(0.4)
        self.endstand('aus Fenster 1', 'aus Fenster 2')

    def test_hinweis_und_uebergabe(self):
        a = self.auf()
        self.assertEqual(a.evaluate(SICHTBAR), '')
        self.notiz(a, 'eins')
        b = self.fenster()
        self.zustand(b, 'open')
        self.assertIn('NexusSpace is already open', b.inner_text('#nxTwo'))
        self.assertEqual(b.inner_text('#nxTwo .btn'), 'Continue here')
        # letzte Änderung direkt vor der Übergabe, ohne auf das verzögerte Speichern zu warten
        self.notiz(a, 'zwei')
        self.hier_weiter(b)
        self.assertEqual(self.notizen(b), ['eins', 'zwei'])
        self.zustand(a, 'open')
        self.notiz(b, 'drei')
        self.hier_weiter(a)      # und wieder zurück
        self.assertEqual(self.notizen(a), ['drei', 'eins', 'zwei'])
        self.zustand(b, 'open')
        self.endstand('drei', 'eins', 'zwei')

    def test_text_beim_tippen_geht_mit(self):
        a = self.auf()
        self.notiz(a, 'Anfang')
        a.wait_for_timeout(300)
        b = self.fenster()
        a.bring_to_front()
        a.evaluate('() => startEdit(S.items[0].id)')
        a.wait_for_timeout(100)
        a.keyboard.type(' und Ende')
        self.hier_weiter(b)
        self.assertIn('und Ende', self.notizen(b)[0])

    def test_gesperrtes_fenster_schreibt_nichts(self):
        a = self.auf()
        self.notiz(a, 'bleibt')
        a.wait_for_timeout(1200)
        b = self.fenster(2500)
        self.zustand(b, 'open')
        speicher = a.evaluate(SPEICHER)
        datei = self.d.lies() if self.dienst else None
        gesendet = []
        b.on('request', lambda r: gesendet.append((r.post_data or '')[:20]) if r.method == 'POST' else None)
        # alle Wege, auf denen die App schreibt, auch mit Tasten
        b.evaluate("""async () => {
            window.GESCHRIEBEN = [];
            const datei = n => ({name: n, kind: 'file', queryPermission: async () => 'granted', getFile: async () => new File(['{}'], n),
                createWritable: async () => { GESCHRIEBEN.push(n); return {write: async () => {}, close: async () => {}, abort: async () => {}}; }});
            FS.h = {name: 'Ordner', queryPermission: async () => 'granted', getFileHandle: async n => datei(n), getDirectoryHandle: async () => ({getFileHandle: async n => datei(n)})};
            S.items.push({id: uid(), type: 'note', x: 0, y: 0, w: 200, h: 56, text: 'verboten', color: '#c8c8d4'});
            commit(); save(); saveSet(); nativeSave(); await fsWrite(); await backupNow(true); await NX.flush(true);
            await idbSet('test', 1); await idbDel('backups'); localStorage.setItem('test', '1'); localStorage.removeItem('nexus-settings');
            await addAttachment(S.items[0], new File(['x'], 'x.txt'));
            await natSend();
        }""")
        b.keyboard.press('Control+z')
        b.keyboard.press('n')
        b.wait_for_timeout(2500)
        self.assertEqual(b.evaluate('GESCHRIEBEN'), [])
        self.assertEqual(b.evaluate('window.nxSnap()'), None)
        b.close(run_before_unload=True)
        time.sleep(0.6)
        self.assertEqual([g for g in gesendet if not g.startswith('full')], [])
        self.assertEqual(a.evaluate(SPEICHER), speicher)
        if self.dienst:
            self.assertEqual(self.d.lies(), datei)
        self.notiz(a, 'geht weiter')
        a.wait_for_timeout(1200)
        self.endstand('bleibt', 'geht weiter')

    def test_verbundener_ordner_und_nx_datei_vor_der_uebergabe(self):
        """Ordner und .nx-Datei sind fertig geschrieben, bevor das andere Fenster weitermacht."""
        a = self.auf()
        b = self.fenster()
        a.evaluate("""() => {
            window.DATEIEN = {};
            const datei = n => ({name: n, kind: 'file', queryPermission: async () => 'granted', getFile: async () => new File([DATEIEN[n] || '{}'], n),
                createWritable: async () => { let t = ''; return {write: async x => { t = x; await new Promise(r => setTimeout(r, 1500)); }, close: async () => { DATEIEN[n] = t; }, abort: async () => {}}; }});
            FS.lastBk = Date.now(); FS.h = {name: 'Ordner', queryPermission: async () => 'granted', getFileHandle: async n => datei(n)};
        }""")
        self.notiz(a, 'im Ordner')
        self.hier_weiter(b)
        self.assertIn('im Ordner', a.evaluate("() => DATEIEN['nexusspace.json'] || ''"))

    def test_geschlossen(self):
        """Das aktive Fenster wird geschlossen: das andere macht mit dem letzten Stand weiter."""
        a = self.auf()
        b = self.fenster()
        self.notiz(a, 'kurz vor Schluss')
        a.close(run_before_unload=True)
        self.p = b
        self.aktiv(b)
        self.assertEqual(self.notizen(b), ['kurz vor Schluss'])

    def test_abgestuerzt(self):
        a = self.auf()
        self.notiz(a, 'vor dem Absturz')
        a.wait_for_timeout(1200)
        b = self.fenster()
        self.zustand(b, 'open')
        self.p = b
        try:
            a.goto('chrome://crash', timeout=3000)
        except Exception:
            pass
        self.aktiv(b)
        self.assertEqual(self.notizen(b), ['vor dem Absturz'])
        self.notiz(b, 'danach')
        b.wait_for_timeout(1000)
        self.endstand('vor dem Absturz', 'danach')

    def test_keine_antwort(self):
        """Hängt das andere Fenster, wird gefragt. Nach „Trotzdem übernehmen“ schreibt es auch nach dem Aufwachen nichts mehr."""
        a = self.auf()
        self.notiz(a, 'sicher')
        a.wait_for_timeout(1200)
        b = self.fenster()
        self.p = b
        a.evaluate("""() => { setTimeout(() => { S.items.push({id: uid(), type: 'note', x: 0, y: 0, w: 200, h: 56, text: 'ungesichert', color: '#c8c8d4'});
            const t = Date.now(); while (Date.now() - t < 9000); save(); saveSet(); }, 50); }""")
        b.bring_to_front()
        b.wait_for_timeout(200)
        b.click('#nxTwo .btn')
        self.zustand(b, 'dead')
        self.assertFalse(b.evaluate('NXW.on()'))
        self.assertEqual(b.locator('#nxTwo .btn').all_inner_texts(), ['Take over anyway', 'Try again'])
        b.click('#nxTwo .btn:first-child')
        self.aktiv(b)
        self.notiz(b, 'neu')
        self.zustand(a, 'taken', 12)
        with a.expect_download() as dl:      # die Änderung im alten Fenster lässt sich noch sichern
            a.click('#nxTwo .btn:first-child')
        with open(dl.value.path(), encoding='utf-8') as f:
            self.assertIn('ungesichert', f.read())
        a.wait_for_timeout(1000)
        self.assertTrue(b.evaluate('NXW.on()'))
        self.endstand('sicher', 'neu')

    def test_haenger_ohne_uebernahme(self):
        """Hing das Fenster nur kurz und niemand hat übernommen, wird die Änderung danach ganz normal gespeichert."""
        a = self.auf()
        a.evaluate("""() => { const t = Date.now(); while (Date.now() - t < 3500); S.items.push({id: uid(), type: 'note', x: 0, y: 0, w: 200, h: 56, text: 'nach dem Hänger', color: '#c8c8d4'}); save(); }""")
        a.wait_for_timeout(1500)
        self.assertEqual(a.evaluate(SICHTBAR), '')
        self.assertIn('nach dem Hänger', a.evaluate("() => localStorage.getItem('nexusspace-v1')"))
        self.endstand('nach dem Hänger')

    def test_drei_fenster_gleichzeitig(self):
        """Gleichzeitig geöffnet: genau eines ist aktiv. Übernehmen zwei gleichzeitig, bleibt es auch dabei."""
        self.auf()
        for extra in ('', self.OHNE):
            with self.subTest(ohne_locks=bool(extra)):
                self.zu()
                self.auf()
                self.p.goto('about:blank')
                f = [self.ctx.new_page() for _ in range(3)]
                for p in f:
                    if extra:
                        p.add_init_script(extra)
                    p.goto(self.d.url, wait_until='commit')
                self.p = f[0]

                def aktive():
                    an = []
                    for p in f:
                        try:
                            if p.evaluate('NXW.on()'):
                                an.append(p)
                        except Error:       # lädt nach der Übernahme gerade neu
                            pass
                    return an
                self.warte_auf(lambda: len(aktive()) == 1, 'genau ein aktives Fenster')
                f[0].wait_for_timeout(1000)
                self.assertEqual(len(aktive()), 1)
                erstes = aktive()
                for p in f:
                    if p not in erstes:
                        p.evaluate("() => { document.querySelector('#nxTwo .btn').click(); }")
                f[0].wait_for_timeout(3000)
                self.warte_auf(lambda: len(aktive()) == 1, 'wieder genau eines')

    def test_kann_nicht_speichern(self):
        """Kann das aktive Fenster nirgends speichern, gibt es nicht ab."""
        a = self.auf()
        b = self.fenster()
        a.evaluate("""() => { const s = Storage.prototype.setItem; window.ECHT = s;
            Storage.prototype.setItem = function (k, v) { if (k === KEY) throw new DOMException('voll', 'QuotaExceededError'); return s.call(this, k, v); };
            if (NATIVE) { natOk = false; } }""")
        self.notiz(a, 'nur im Speicher von Fenster 1')
        b.click('#nxTwo .btn')
        self.zustand(b, 'fail')
        self.assertTrue(a.evaluate('NXW.on()'))
        self.assertEqual(a.evaluate(SICHTBAR), '')
        a.evaluate('() => { Storage.prototype.setItem = ECHT; if (NATIVE) natOk = true; }')
        self.hier_weiter(b)
        self.assertEqual(self.notizen(b), ['nur im Speicher von Fenster 1'])

    def test_neu_laden(self):
        a = self.auf()
        b = self.fenster()
        for i in range(4):
            self.notiz(a, f'n{i}')
            a.reload()
            a.wait_for_timeout(300)
            self.aktiv(a)
            self.zustand(b, 'open')
        self.assertEqual(self.notizen(a), ['n0', 'n1', 'n2', 'n3'])
        b.reload()
        b.wait_for_timeout(600)
        self.zustand(b, 'open')
        self.assertTrue(a.evaluate('NXW.on()'))

    def test_sprache(self):
        a = self.auf()
        b = self.fenster()
        self.notiz(a, 'mit Umlaut ü')
        a.evaluate("() => { const s = document.querySelector('#sLang'); s.value = 'de'; s.onchange({target: s}); }")
        a.wait_for_timeout(1200)
        self.aktiv(a)
        self.assertEqual(a.evaluate('LANG'), 'de')
        self.assertEqual(self.notizen(a), ['mit Umlaut ü'])
        self.zustand(b, 'open')
        self.hier_weiter(b)
        self.warte_auf(lambda: b.evaluate('LANG') == 'de', 'auch das andere Fenster auf Deutsch')
        self.aktiv(b)
        self.zustand(a, 'open')
        self.assertIn('NexusSpace ist schon geöffnet', a.inner_text('#nxTwo'))
        self.assertEqual(a.inner_text('#nxTwo .btn'), 'Hier weiterarbeiten')
        self.assertEqual(self.notizen(b), ['mit Umlaut ü'])

    def test_verschluesselt(self):
        a = self.auf()
        self.notiz(a, 'geheim 1')
        self.verschluesseln('mein passwort')
        b = self.fenster()
        self.zustand(b, 'open')
        self.assertNotIn('geheim', b.evaluate('document.body.innerText'))
        self.notiz(a, 'geheim 2')          # Verschlüsseln läuft noch, wenn die Übergabe beginnt
        b.bring_to_front()
        b.click('#nxTwo .btn')
        self.aktiv(b)
        self.p = b
        self.entsperren('mein passwort')
        self.warte_auf(lambda: self.notizen(b) == ['geheim 1', 'geheim 2'], 'entsperrt mit allen Notizen')
        self.aktiv(b)
        self.notiz(b, 'geheim 3')
        b.wait_for_timeout(1200)
        self.hier_weiter_verschluesselt(a, ['geheim 1', 'geheim 2', 'geheim 3'])
        self.assertNotIn('geheim', a.evaluate("() => localStorage.getItem('nexusspace-v1')"))
        if self.dienst:
            self.assertNotIn(b'geheim', self.d.lies())
        self.assertEqual(self.fehler, [])

    def hier_weiter_verschluesselt(self, p, erwartet):
        p.bring_to_front()
        p.click('#nxTwo .btn')
        self.aktiv(p)
        self.p = p
        self.entsperren('mein passwort')
        self.warte_auf(lambda: self.notizen(p) == erwartet, 'entsperrt')

    OHNE = "Object.defineProperty(Navigator.prototype, 'locks', {get: () => undefined});"

    def test_ohne_locks(self):
        """Browser ohne navigator.locks: gleiche Regeln über die Marke im Browser-Speicher."""
        erstes = self.auf()
        a = self.p = self.fenster(vorher=self.OHNE)
        erstes.close()
        a.reload()
        a.wait_for_timeout(500)
        self.aktiv(a)
        self.assertEqual(a.evaluate('navigator.locks'), None)
        self.notiz(a, 'eins')
        b = self.fenster(vorher=self.OHNE)
        self.zustand(b, 'open')
        self.hier_weiter(b)
        self.assertEqual(self.notizen(b), ['eins'])
        self.zustand(a, 'open')
        self.notiz(b, 'zwei')
        b.reload()
        b.wait_for_timeout(500)
        self.aktiv(b)
        self.p = a
        b.close(run_before_unload=True)
        self.aktiv(a)
        self.assertEqual(self.notizen(a), ['eins', 'zwei'])
        # Absturz: die Marke bleibt liegen, also wird gefragt statt verworfen
        c = self.fenster(vorher=self.OHNE)
        self.p = c
        try:
            a.goto('chrome://crash', timeout=3000)
        except Exception:
            pass
        c.click('#nxTwo .btn')
        self.zustand(c, 'dead')
        c.click('#nxTwo .btn:first-child')
        self.aktiv(c)
        self.assertEqual(self.notizen(c), ['eins', 'zwei'])

    def test_zeitlinie_schmal(self):
        """Bei 390 px Breite ist jede Taste der Zeitraum-Leiste ganz sichtbar und erreichbar."""
        p = self.auf()
        self.notiz(p, 'eins')
        for breite in (320, 360, 390, 430, 700, 1200):
            with self.subTest(breite=breite):
                p.set_viewport_size({'width': breite, 'height': 780})
                p.evaluate('() => openTimeline()')
                p.wait_for_timeout(250)
                weg = p.evaluate("""() => [...document.querySelectorAll('#tl .tlz button, #tl .tlx')].filter(b => { const r = b.getBoundingClientRect();
                    const t = document.elementFromPoint(r.right - 3, r.top + r.height / 2);
                    return r.left < 0 || r.right > innerWidth || !b.contains(t); }).map(b => b.textContent || b.title)""")
                self.assertEqual(weg, [])


class ZweiFensterLinux(ZweiFenster, AppTest):
    def test_schliessen_beendet_nicht_den_dienst(self):
        """Das gesperrte Fenster über den Knopf der App schließen: das aktive speichert weiter in die Datei."""
        a = self.auf()
        b = self.fenster()
        b.evaluate("() => { quitApp(); }")
        time.sleep(1.2)
        self.p = a
        self.notiz(a, 'danach')
        self.warte_auf(lambda: texte(self.d.doc()) == ['danach'], 'Dienst läuft noch')


class ZweiFensterWeb(ZweiFenster, AppTest):
    dienst = False

    def setUp(self):
        super().setUp()
        self.d.weg()
        self.d = WebSeite()
        self.addCleanup(self.d.weg)


class PasswortVergessenWeb(AppTest):
    """Dasselbe ohne Notizdatei: nach dem Code muss auch in der Web-Version die Frage nach dem neuen Passwort kommen."""
    dienst = False
    mit_code = PasswortVergessen.mit_code
    neues_passwort = PasswortVergessen.neues_passwort

    def setUp(self):
        super().setUp()
        self.d.weg()
        self.d = WebSeite()
        self.addCleanup(self.d.weg)

    def test_code_und_neues_passwort(self):
        self.auf()
        self.neue_notiz('streng geheim')
        code = self.verschluesseln('altes passwort')
        self.neustart()
        self.mit_code(code)
        neu = self.neues_passwort('neues passwort')
        self.p.wait_for_timeout(1500)
        self.neustart()
        self.mit_code(neu)
        self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['streng geheim'], 'neuer Code gilt')
        self.neustart()
        self.entsperren('neues passwort')
        self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['streng geheim'], 'neues Passwort gilt')
        self.assertEqual(self.fehler, [])

    def test_alte_backups_nach_dem_wechsel(self):
        """Backups im Programm werden beim Wechsel mitgenommen, eine exportierte Datei öffnet mit altem Code."""
        self.auf()
        self.neue_notiz('streng geheim')
        code = self.verschluesseln('altes passwort')
        export = self.p.evaluate('() => NXC.seal(JSON.stringify(doc()))')
        self.p.evaluate('() => backupNow(true)')
        self.neustart()
        self.mit_code(code)
        self.neues_passwort('neues passwort')
        self.p.wait_for_timeout(1500)
        self.neustart()
        self.entsperren('neues passwort')
        self.warte_auf(lambda: self.p.evaluate(NOTIZEN) == ['streng geheim'], 'offen')
        self.assertTrue(self.p.evaluate("""async () => { const l = await idbGet('backups'); for (const b of l) if (!NXC.knows(NXC.envOf(b.json))) return false; return l.length > 0; }"""))
        salz = self.p.evaluate("JSON.parse(localStorage.getItem('nexusspace-v1')).salt")
        self.p.evaluate("e => { window.erg = null; NXC.open(e).then(t => { window.erg = JSON.parse(t).pages[0].items.map(i => i.text); }); }", export)
        self.mit_code(code)
        self.warte_auf(lambda: self.p.evaluate('window.erg') == ['streng geheim'], 'alter Export mit altem Code')
        self.p.wait_for_timeout(600)
        self.assertFalse(self.p.is_visible('#nxLock'), 'fremde Datei fragt nicht nach neuem Passwort')
        self.assertEqual(self.p.evaluate("JSON.parse(localStorage.getItem('nexusspace-v1')).salt"), salz)

    def test_backup_waehrend_des_wechsels(self):
        """Läuft beim Passwortwechsel gerade ein automatisches Backup, bleibt keins mit dem alten Schlüssel liegen."""
        self.auf()
        self.neue_notiz('streng geheim')
        self.verschluesseln('altes passwort')
        alt, neu = self.p.evaluate("""async () => {
          const alt = JSON.parse(await NXC.seal('x')).salt, echt = crypto.subtle.encrypt; let n = 0;
          crypto.subtle.encrypt = async function (...a) { const r = await echt.apply(crypto.subtle, a); if (!n++) await new Promise(f => setTimeout(f, 700)); return r; };
          const lauf = backupNow(true); await new Promise(f => setTimeout(f, 200));
          NXC.commit(await NXC.prepare('neues passwort', '')); await encRewrite(true); await lauf;
          return [alt, JSON.parse(await NXC.seal('x')).salt]; }""")
        self.assertNotEqual(alt, neu)
        salze = self.p.evaluate("async () => (await idbGet('backups')).map(b => JSON.parse(b.json).salt)")
        self.assertEqual(set(salze), {neu})


class ZoomZuruecksetzen(AppTest):
    """Klick auf die Prozentanzeige: genau 100 %, die Fenstermitte bleibt, die Tastatur bleibt wie sie war."""
    ANSICHT = '({z: S.view.z, x: (innerWidth / 2 - S.view.x) / S.view.z, y: (innerHeight / 2 - S.view.y) / S.view.z})'

    def test_klick_auf_die_prozentanzeige(self):
        self.auf()
        for z in (.25, .49, .8, 1.25, 1.9531, 3):
            with self.subTest(z=z):
                self.p.evaluate('z => { S.view = {...S.view, x: 137, y: -58, z}; applyView(); }', z)
                vorher = self.p.evaluate(self.ANSICHT)
                self.p.click('#zl')
                nachher = self.p.evaluate(self.ANSICHT)
                self.assertEqual(nachher['z'], 1)
                self.assertEqual(self.p.inner_text('#zl'), '100%')
                self.assertAlmostEqual(nachher['x'], vorher['x'], places=6)
                self.assertAlmostEqual(nachher['y'], vorher['y'], places=6)
        self.assertEqual(self.fehler, [])

    def test_tastatur_nach_dem_klick(self):
        self.auf()
        for knopf in ('#zi', '#zo', '#zl'):
            with self.subTest(knopf=knopf):
                self.p.click('#zi')
                self.p.click(knopf)
                vorher = self.p.evaluate('({...S.view})')
                self.p.mouse.move(600, 400)
                self.p.keyboard.down('Space')
                self.p.mouse.down()
                self.p.mouse.move(660, 430, steps=4)
                self.p.mouse.up()
                self.p.keyboard.up('Space')
                nachher = self.p.evaluate('({...S.view})')
                self.assertEqual([round(nachher[k] - vorher[k], 6) for k in 'xyz'], [60, 30, 0], 'Leertaste verschiebt nur')
                for versteckt in (True, False):
                    self.p.keyboard.press('Tab')
                    self.assertEqual(self.p.evaluate("document.body.classList.contains('clean')"), versteckt, 'Tab blendet die Leisten um')


class Updates(AppTest):
    """Frage beim ersten Start, Suche höchstens einmal am Tag, Installation nur nach dem Klick."""
    vorab = FERTIG.replace('"upd":0,', '')

    def setUp(self):
        super().setUp()
        self.seite = Veroeffentlichung()
        self.addCleanup(self.seite.stop)
        self.d = DienstMitUpdates(self.seite)
        self.addCleanup(self.d.weg)

    def knopf(self, text):
        self.p.click(f'#upd button:text-is("{text}")')

    def karte(self, text, sek=8):
        self.p.wait_for_selector(f'#upd:not([hidden]) >> text={text}', timeout=sek * 1000)

    def suchen(self):
        return self.seite.abrufe.count('/releases/latest/download/update.txt')

    def test_frage_nein(self):
        self.auf()
        self.karte('Look for updates?')
        self.assertEqual(self.seite.abrufe, [], 'vor der Antwort keine Verbindung')
        self.knopf('No')
        self.neustart()
        self.p.wait_for_timeout(3500)
        self.assertTrue(self.p.evaluate("$('#upd').hidden"))
        self.assertEqual(self.seite.abrufe, [])

    def test_ja_einmal_am_tag_und_spaeter(self):
        self.auf()
        self.karte('Look for updates?')
        self.knopf('Yes, search')
        self.karte('NexusSpace 9.9.9 Alpha is available')
        self.assertEqual(self.suchen(), 1)
        self.knopf('Later')
        self.neustart()
        self.p.wait_for_timeout(3500)
        self.assertEqual(self.suchen(), 1, 'am selben Tag nicht noch einmal')
        self.p.evaluate('() => { SET.updT -= 864e5 + 1000; nxUpdate.tick(); }')
        self.karte('NexusSpace 9.9.9 Alpha is available')
        self.assertEqual(self.suchen(), 2)
        self.assertFalse(any('Arch' in a for a in self.seite.abrufe), 'ohne Klick wird nichts geladen')

    def test_installieren_mit_letzter_aenderung(self):
        self.auf()
        self.karte('Look for updates?')
        self.knopf('Yes, search')
        self.karte('is available')
        self.neue_notiz('kurz vor dem Update')
        self.knopf('Update now')
        self.assertTrue(self.d.neu_gestartet(20))
        self.assertEqual(self.d.version(), '9.9.9')
        self.assertIn('kurz vor dem Update', str(self.d.doc()))
        self.assertEqual(self.fehler, [])

    def test_fehler_laesst_alles_wie_es_war(self):
        self.seite.dateien['NexusSpace-Arch-Linux.zip'] += b'x'
        alt = self.d.version()
        self.auf()
        self.karte('Look for updates?')
        self.knopf('Yes, search')
        self.karte('is available')
        self.knopf('Update now')
        self.karte('Update not installed')
        self.assertEqual(self.d.version(), alt)
        self.neue_notiz('geht weiter')
        self.warte_auf(lambda: 'geht weiter' in str(self.d.doc()), 'weiter speichern')

    def test_meldung_nach_dem_neustart(self):
        self.auf()
        self.karte('Look for updates?')
        self.knopf('No')
        self.p.evaluate("() => localStorage.setItem('nx-upd-try', '9.9.9 Alpha')")
        self.neustart()
        self.karte('Update not installed')
        self.knopf('Close')
        self.p.evaluate("() => localStorage.setItem('nx-upd-try', APP_VERSION)")
        self.neustart()
        self.p.wait_for_selector('#toast.show >> text=Updated to NexusSpace', timeout=8000)
        self.assertIsNone(self.p.evaluate("localStorage.getItem('nx-upd-try')"))

    def test_ohne_gespeicherte_notizen_kein_update(self):
        self.auf()
        self.karte('Look for updates?')
        self.knopf('Yes, search')
        self.karte('is available')
        os.chmod(self.d.daten, 0o500)
        self.addCleanup(os.chmod, self.d.daten, 0o700)
        if os.access(self.d.daten, os.W_OK):     # als root gelten die Rechte nicht
            self.p.evaluate("() => { natOk = false; natWhy = () => {}; }")
        self.neue_notiz('nicht gespeichert')
        self.knopf('Update now')
        self.karte('your notes could not be saved')
        self.assertNotEqual(self.d.version(), '9.9.9')

    def test_schalter_in_den_einstellungen(self):
        self.auf()
        self.karte('Look for updates?')
        self.knopf('No')
        self.p.evaluate("() => { $('#set').hidden = false; renderSettings(); }")
        self.p.click('#sUpdNow')
        self.karte('is available')
        self.p.evaluate("() => { $('#set').hidden = false; }")
        self.p.check('#sUpdOn')
        self.assertEqual(self.p.evaluate('SET.upd'), 1)
        self.seite.version = '1.0.0'
        self.seite.unterschreibe()
        self.p.click('#sUpdNow')
        self.p.wait_for_selector('#sUpdInfo >> text=You have the latest version.')


class UpdatesWeb(AppTest):
    dienst = False

    def test_keine_suche_in_der_web_version(self):
        from tests.umgebung import WebSeite
        self.d = WebSeite()
        self.addCleanup(self.d.weg)
        self.auf()
        self.p.wait_for_timeout(3000)
        self.assertTrue(self.p.evaluate("$('#upd').hidden && $('#sUpd').hidden"))


if __name__ == '__main__':
    unittest.main()
