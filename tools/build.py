#!/usr/bin/env python3
"""Build NexusSpace: both languages, the web version and the release packages.

    python3 tools/build.py            app/*.html and web/*.html
    python3 tools/build.py --release  also dist/: ZIPs, Windows installer, AppImage, SHA256SUMS.txt

The source is always app/src/NexusSpace.html. Texts are written as ⟦English¦Deutsch⟧;
each language becomes its own file, so German is only loaded when it is selected.
The web version also gets PWA data (web/src/head.html), touch support (web/src/touch.*)
and a Content Security Policy that only allows Ollama on the same device.

Optional tools: windows/bin/Release (dotnet build windows -c Release), makensis (installer),
appimagetool in PATH or APPIMAGETOOL=/path (APPIMAGE_RUNTIME=/path/runtime-x86_64 to work offline).
"""
import base64
import hashlib
import os
import re
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'app', 'src', 'NexusSpace.html')   # Quelle mit beiden Sprachen: ⟦English¦Deutsch⟧
APP = os.path.join(ROOT, 'app', 'NexusSpace.html')
APP_DE = os.path.join(ROOT, 'app', 'NexusSpace.de.html')
WEB = os.path.join(ROOT, 'web')
DIST = os.path.join(ROOT, 'dist')


def read(*p):
    with open(os.path.join(ROOT, *p), encoding='utf-8') as f:
        return f.read()


def version(html):
    m = re.search(r"const APP_VERSION='([^']+)'", html)
    if not m:
        raise SystemExit('APP_VERSION nicht gefunden')
    return m.group(1)


CSP_RE = re.compile(r'(<meta http-equiv="Content-Security-Policy" content=")([^"]*)(">)')


def with_script_hashes(html):
    """script-src ohne 'unsafe-inline': nur die eigenen Skriptblöcke (sha256) dürfen laufen."""
    blocks = re.findall(r'<script>(.*?)</script>', html, re.S)
    hashes = ' '.join("'sha256-%s'" % base64.b64encode(hashlib.sha256(b.encode('utf-8')).digest()).decode()
                      for b in blocks)
    m = CSP_RE.search(html)
    if not m:
        raise SystemExit('CSP nicht gefunden')
    csp = re.sub(r"script-src [^;]*", "script-src 'self' " + hashes, m.group(2), count=1)
    return html[:m.start(2)] + csp + html[m.end(2):]


def write(path, text):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


MARK = re.compile(r'⟦([^⟦⟧¦]*)¦([^⟦⟧¦]*)⟧')


def localize(text, lang):
    """⟦English¦Deutsch⟧ durch die gewünschte Sprache ersetzen."""
    out = MARK.sub(lambda m: m.group(1 if lang == 'en' else 2), text)
    left = re.search(r'.{0,40}[⟦⟧¦].{0,40}', out)
    if left:
        raise SystemExit('Unvollständige Sprachmarke: ' + left.group(0))
    return out


def slug(ver):
    """'1.7.0 Alpha' -> '1.7.0-alpha' für Dateinamen."""
    return ver.lower().replace(' ', '-')


def build_app():
    src = read('app', 'src', 'NexusSpace.html')
    for lang, path in (('en', APP), ('de', APP_DE)):
        write(path, with_script_hashes(localize(src, lang)))
    print('app/NexusSpace.html (en), app/NexusSpace.de.html (de)')


def build_web():
    for lang, target in (('en', 'index.html'), ('de', 'de.html')):
        html = localize(read('app', 'src', 'NexusSpace.html'), lang)
        # Ollama läuft im Browser nur, wenn er direkt mit dem eigenen Rechner sprechen darf
        html, n = re.subn(r"connect-src 'self' blob: data:",
                          "connect-src 'self' blob: data: http://127.0.0.1:11434 http://localhost:11434", html, count=1)
        if n != 1:
            raise SystemExit('CSP connect-src nicht gefunden')
        html = html.replace('<title>NexusSpace</title>', '<title>NexusSpace</title>\n' + read('web', 'src', 'head.html').strip(), 1)
        html = html.replace('</head>', read('web', 'src', 'touch.css').strip() + '\n</head>', 1)
        i = html.rindex('</body>')
        html = html[:i] + localize(read('web', 'src', 'touch.js'), lang).strip() + '\n' + html[i:]
        # Im Browser ist die KI standardmäßig aus (Ollama muss Browser-Zugriff erlauben, siehe README)
        html = html.replace("const OL_DEFAULT={on:true,", "const OL_DEFAULT={on:false,", 1)
        html = with_script_hashes(html)
        ver = version(html)
        write(os.path.join(WEB, target), html)
    # Cache-Name mit Prüfsumme: Änderungen kommen auch bei gleicher Versionsnummer an
    digest = hashlib.sha256((read('web', 'index.html') + read('web', 'de.html')).encode('utf-8')).hexdigest()[:8]
    sw = read('web', 'sw.js')
    sw, n = re.subn(r"const C='nexusspace-(?:ipad|web)-[^']*';", f"const C='nexusspace-web-{slug(ver)}-{digest}';", sw)
    if n != 1:
        raise SystemExit('Cache-Name in sw.js nicht gefunden')
    write(os.path.join(WEB, 'sw.js'), sw)
    print('web/index.html, web/de.html', ver)
    return ver


def zipdir(target, entries):
    os.makedirs(DIST, exist_ok=True)
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as z:
        for src, arc in entries:
            # Rechte fest setzen: unter Windows gebaut fehlt sonst das Ausführrecht für ./install.sh
            info = zipfile.ZipInfo.from_file(src, arc)
            info.external_attr = (0o100755 if arc.endswith(('.sh', '.py')) else 0o100644) << 16
            info.create_system, info.compress_type = 3, zipfile.ZIP_DEFLATED
            with open(src, 'rb') as f:
                z.writestr(info, f.read())
    print(os.path.relpath(target, ROOT))


def release(ver):
    base = f'NexusSpace-{slug(ver)}'
    docs = [(os.path.join(ROOT, n), n) for n in ('LICENSE', 'PRIVACY.md', 'DATENSCHUTZ.md', 'THIRD-PARTY-NOTICES.md')]
    # Linux (Arch, optional Hyprland)
    lin = [(APP, 'NexusSpace.html'), (APP_DE, 'NexusSpace.de.html')] + [(os.path.join(ROOT, 'linux', n), n) for n in
                                        ('nexusspace.py', 'install.sh', 'nexusspace.png', 'README.md', 'LIESMICH.md')]
    zipdir(os.path.join(DIST, base + '-Linux.zip'), [(s, f'{base}-Linux/{a}') for s, a in lin + docs])
    appimage(base, docs)
    # Web (selbst hosten)
    w = ['index.html', 'de.html', 'manifest.webmanifest', 'sw.js', 'icon-180.png', 'icon-192.png', 'icon-512.png',
         '_headers', 'netlify.toml', 'README.md', 'LIESMICH.md']
    web = [(os.path.join(WEB, n), n) for n in w] + [(os.path.join(WEB, 'deploy', n), 'deploy/' + n)
                                                     for n in sorted(os.listdir(os.path.join(WEB, 'deploy')))]
    zipdir(os.path.join(DIST, base + '-Web.zip'), [(s, f'{base}-Web/{a}') for s, a in web + docs])
    # Windows
    exe_dir = os.path.join(ROOT, 'windows', 'bin', 'Release')
    if os.path.exists(os.path.join(exe_dir, 'NexusSpace.exe')):
        win = [(os.path.join(exe_dir, n), n) for n in sorted(os.listdir(exe_dir))
               if n.endswith(('.exe', '.dll', '.config')) and 'Wpf' not in n]
        for dp, _, files in os.walk(os.path.join(exe_dir, 'runtimes')):
            for n in sorted(files):
                full = os.path.join(dp, n)
                win.append((full, os.path.relpath(full, exe_dir).replace(os.sep, '/')))
        win += [(APP, 'web/NexusSpace.html'), (APP_DE, 'web/NexusSpace.de.html')]
        win += [(os.path.join(ROOT, 'windows', n), n) for n in ('nexusspace.ico', 'README.txt', 'LIESMICH.txt')]
        zipdir(os.path.join(DIST, base + '-Windows-portable.zip'), [(s, f'{base}-Windows-portable/{a}') for s, a in win + docs])
        installer(ver, win + docs)
    else:
        print('Windows übersprungen: erst  dotnet build windows -c Release  ausführen')


def stage(name, entries):
    """Dateien in einen frischen Zwischenordner unter build/ kopieren."""
    d = os.path.join(ROOT, 'build', name)
    shutil.rmtree(d, ignore_errors=True)
    for src, arc in entries:
        t = os.path.join(d, *arc.split('/'))
        os.makedirs(os.path.dirname(t), exist_ok=True)
        shutil.copy2(src, t)
    return d


def installer(ver, entries):
    """Windows-Installer. Das Deinstallieren löscht nur die hier aufgezählten Dateien."""
    nsis = shutil.which('makensis') or next((p for p in (r'C:\Program Files (x86)\NSIS\makensis.exe',) if os.path.exists(p)), None)
    if not nsis:
        return print('Installer übersprungen: makensis (NSIS) nicht gefunden')
    d = stage('windows', entries)
    arcs = [a.replace('/', '\\') for _, a in entries]
    dirs = {a.rsplit('\\', i)[0] for a in arcs for i in range(1, a.count('\\') + 1)}
    lines = [f'Delete "$INSTDIR\\{a}"' for a in arcs] + [f'RMDir "$INSTDIR\\{a}"' for a in sorted(dirs, key=lambda x: -x.count('\\'))]
    fl = os.path.join(ROOT, 'build', 'files.nsh')
    write(fl, '\n'.join(lines) + '\n')
    out = os.path.join(DIST, f'NexusSpace-{slug(ver)}-Windows-Setup.exe')
    subprocess.run([nsis, '-V2', '-INPUTCHARSET', 'UTF8', f'-DVERSION={ver}', f'-DNUMVERSION={ver.split()[0]}', f'-DSRC={d}', f'-DOUT={out}', f'-DFILELIST={fl}',
                    os.path.join(ROOT, 'windows', 'installer.nsi')], check=True)
    print(os.path.relpath(out, ROOT))


def appimage(base, docs):
    """Eine Datei für alle Distributionen. Nutzt Python 3 und den Chromium-Browser des Systems."""
    tool = os.environ.get('APPIMAGETOOL') or shutil.which('appimagetool')
    if not tool:
        return print('AppImage übersprungen: appimagetool nicht gefunden')
    lin = os.path.join(ROOT, 'linux')
    share = 'usr/share/nexusspace/'
    d = stage('AppDir', [(os.path.join(lin, 'appimage', 'AppRun'), 'AppRun'),
                         (os.path.join(lin, 'appimage', 'nexusspace.desktop'), 'nexusspace.desktop'),
                         (os.path.join(lin, 'nexusspace.png'), 'nexusspace.png'),
                         (os.path.join(lin, 'nexusspace.py'), share + 'nexusspace.py'),
                         (APP, share + 'NexusSpace.html'), (APP_DE, share + 'NexusSpace.de.html')]
              + [(s, share + a) for s, a in docs])
    os.chmod(os.path.join(d, 'AppRun'), 0o755)
    out = os.path.join(DIST, base + '-x86_64.AppImage')
    rt = os.environ.get('APPIMAGE_RUNTIME')
    subprocess.run([tool, '--no-appstream'] + (['--runtime-file', rt] if rt else []) + [d, out],
                   check=True, env={**os.environ, 'ARCH': 'x86_64', 'APPIMAGE_EXTRACT_AND_RUN': '1'})
    os.chmod(out, 0o755)
    print(os.path.relpath(out, ROOT))


def checksums():
    """SHA256-Prüfsummen aller Pakete (zum Veröffentlichen daneben)."""
    lines = []
    for n in sorted(os.listdir(DIST)):
        if n.endswith(('.zip', '.exe', '.AppImage')):
            with open(os.path.join(DIST, n), 'rb') as f:
                lines.append(f'{hashlib.sha256(f.read()).hexdigest()}  {n}')
    write(os.path.join(DIST, 'SHA256SUMS.txt'), '\n'.join(lines) + '\n')
    print('dist/SHA256SUMS.txt')


def github(ver):
    """Kopien mit festen Namen unter dist/github/: so zeigt releases/latest/download/<Name> immer auf die neueste Version."""
    base, ziel = f'NexusSpace-{slug(ver)}', os.path.join(DIST, 'github')
    shutil.rmtree(ziel, ignore_errors=True)
    os.makedirs(ziel)
    lines = []
    for alt, neu in (('-Windows-Setup.exe', '-Windows-Setup.exe'), ('-Windows-portable.zip', '-Windows-portable.zip'),
                     ('-x86_64.AppImage', '-Linux-x86_64.AppImage'), ('-Linux.zip', '-Arch-Linux.zip'), ('-Web.zip', '-Web.zip')):
        src = os.path.join(DIST, base + alt)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(ziel, 'NexusSpace' + neu))
            with open(src, 'rb') as f:
                lines.append(f'{hashlib.sha256(f.read()).hexdigest()}  NexusSpace{neu}')
    write(os.path.join(ziel, 'SHA256SUMS.txt'), '\n'.join(lines) + '\n')
    print('dist/github/')


if __name__ == '__main__':
    build_app()
    v = build_web()
    if '--release' in sys.argv:
        shutil.rmtree(DIST, ignore_errors=True)
        release(v)
        checksums()
        github(v)
