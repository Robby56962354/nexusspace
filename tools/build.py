#!/usr/bin/env python3
"""NexusSpace bauen: Web-Version erzeugen und Release-ZIPs packen.

    python3 tools/build.py            Web-Version nach web/index.html
    python3 tools/build.py --release  zusätzlich dist/NexusSpace-<Version>-{Windows,Linux,Web}.zip
                                      (Windows nur, wenn windows/bin/Release/NexusSpace.exe gebaut ist)

Quelle ist immer app/NexusSpace.html. Die Web-Version bekommt zusätzlich
PWA-Angaben (web/src/head.html), Touch-Bedienung (web/src/touch.css, touch.js)
und eine Content-Security-Policy, die nur Ollama auf dem eigenen Gerät erlaubt.
"""
import base64
import hashlib
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, 'app', 'NexusSpace.html')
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


def build_app():
    path = os.path.join(ROOT, 'app', 'NexusSpace.html')
    html = read('app', 'NexusSpace.html')
    new = with_script_hashes(html)
    if new != html:
        write(path, new)
    print('app/NexusSpace.html: CSP-Prüfsummen aktuell')
    return new


def build_web():
    html = read('app', 'NexusSpace.html')
    # Ollama läuft im Browser nur, wenn er direkt mit dem eigenen Rechner sprechen darf
    html, n = re.subn(r"connect-src 'self' blob: data:",
                      "connect-src 'self' blob: data: http://127.0.0.1:11434 http://localhost:11434", html, count=1)
    if n != 1:
        raise SystemExit('CSP connect-src nicht gefunden')
    html = html.replace('<title>NexusSpace</title>', '<title>NexusSpace</title>\n' + read('web', 'src', 'head.html').strip(), 1)
    html = html.replace('</head>', read('web', 'src', 'touch.css').strip() + '\n</head>', 1)
    i = html.rindex('</body>')
    html = html[:i] + read('web', 'src', 'touch.js').strip() + '\n' + html[i:]
    # Im Browser ist die KI standardmäßig aus (Ollama muss Browser-Zugriff erlauben, siehe README)
    html = html.replace("const OL_DEFAULT={on:true,", "const OL_DEFAULT={on:false,", 1)
    html = with_script_hashes(html)
    ver = version(html)
    write(os.path.join(WEB, 'index.html'), html)
    sw = read('web', 'sw.js')
    sw, n = re.subn(r"const C='nexusspace-(?:ipad|web)-[^']*';", f"const C='nexusspace-web-{ver}';", sw)
    if n != 1:
        raise SystemExit('Cache-Name in sw.js nicht gefunden')
    write(os.path.join(WEB, 'sw.js'), sw)
    print('web/index.html', ver)
    return ver


def zipdir(target, entries):
    os.makedirs(DIST, exist_ok=True)
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as z:
        for src, arc in entries:
            z.write(src, arc)
    print(os.path.relpath(target, ROOT))


def release(ver):
    base = f'NexusSpace-{ver}'
    docs = [(os.path.join(ROOT, n), n) for n in ('LICENSE', 'DATENSCHUTZ.md', 'THIRD-PARTY-NOTICES.md')]
    # Linux (Arch, optional Hyprland)
    lin = [(APP, 'NexusSpace.html')] + [(os.path.join(ROOT, 'linux', n), n) for n in
                                        ('nexusspace.py', 'install.sh', 'nexusspace.png', 'LIESMICH.md')]
    zipdir(os.path.join(DIST, base + '-Linux.zip'), [(s, f'{base}-Linux/{a}') for s, a in lin + docs])
    # Web (selbst hosten)
    w = ['index.html', 'manifest.webmanifest', 'sw.js', 'icon-180.png', 'icon-192.png', 'icon-512.png',
         '_headers', 'netlify.toml', 'LIESMICH.md']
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
        win += [(APP, 'web/NexusSpace.html'), (os.path.join(ROOT, 'windows', 'nexusspace.ico'), 'nexusspace.ico'),
                (os.path.join(ROOT, 'windows', 'Installieren.bat'), 'Installieren.bat'),
                (os.path.join(ROOT, 'windows', 'LIESMICH.txt'), 'LIESMICH.txt')]
        zipdir(os.path.join(DIST, base + '-Windows.zip'), [(s, f'{base}-Windows/{a}') for s, a in win + docs])
    else:
        print('Windows übersprungen: erst  dotnet build windows -c Release  ausführen')


def checksums():
    """SHA256-Prüfsummen aller Release-ZIPs (zum Veröffentlichen neben den ZIPs)."""
    lines = []
    for n in sorted(os.listdir(DIST)):
        if n.endswith('.zip'):
            with open(os.path.join(DIST, n), 'rb') as f:
                lines.append(f'{hashlib.sha256(f.read()).hexdigest()}  {n}')
    write(os.path.join(DIST, 'SHA256SUMS.txt'), '\n'.join(lines) + '\n')
    print('dist/SHA256SUMS.txt')


if __name__ == '__main__':
    build_app()
    v = build_web()
    if '--release' in sys.argv:
        release(v)
        checksums()
