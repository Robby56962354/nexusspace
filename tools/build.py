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
import json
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


# Download-Knöpfe der README (Linux, Arch: Simple Icons, CC0)
BUTTONS = {
    'windows': ('Windows', '#1f6feb', {'en': 'Setup', 'de': 'Setup'},
                '<path d="M2 3.8l8.6-1.2v8.700H2zM11.800 2.400L22 1v10.300H11.800zM2 12.700h8.600v8.700L2 20.200zM11.800 12.700H22V23l-10.200-1.400z"/>'),
    'linux': ('Linux', '#b7791f', {'en': 'AppImage, any distro', 'de': 'AppImage, jede Distro'},
              '<path d="M12.504 0c-.155 0-.315.008-.48.021-4.226.333-3.105 4.807-3.17 6.298-.076 1.092-.3 1.953-1.05 3.02-.885 1.051-2.127 2.75-2.716 4.521-.278.832-.41 1.684-.287 2.489a.424.424 0 00-.11.135c-.26.268-.45.6-.663.839-.199.199-.485.267-.797.4-.313.136-.658.269-.864.68-.09.189-.136.394-.132.602 0 .199.027.4.055.536.058.399.116.728.04.97-.249.68-.28 1.145-.106 1.484.174.334.535.47.94.601.81.2 1.91.135 2.774.6.926.466 1.866.67 2.616.47.526-.116.97-.464 1.208-.946.587-.003 1.23-.269 2.26-.334.699-.058 1.574.267 2.577.2.025.134.063.198.114.333l.003.003c.391.778 1.113 1.132 1.884 1.071.771-.06 1.592-.536 2.257-1.306.631-.765 1.683-1.084 2.378-1.503.348-.199.629-.469.649-.853.023-.4-.2-.811-.714-1.376v-.097l-.003-.003c-.17-.2-.25-.535-.338-.926-.085-.401-.182-.786-.492-1.046h-.003c-.059-.054-.123-.067-.188-.135a.357.357 0 00-.19-.064c.431-1.278.264-2.55-.173-3.694-.533-1.41-1.465-2.638-2.175-3.483-.796-1.005-1.576-1.957-1.56-3.368.026-2.152.236-6.133-3.544-6.139zm.529 3.405h.013c.213 0 .396.062.584.198.19.135.33.332.438.533.105.259.158.459.166.724 0-.02.006-.04.006-.06v.105a.086.086 0 01-.004-.021l-.004-.024a1.807 1.807 0 01-.15.706.953.953 0 01-.213.335.71.71 0 00-.088-.042c-.104-.045-.198-.064-.284-.133a1.312 1.312 0 00-.22-.066c.05-.06.146-.133.183-.198.053-.128.082-.264.088-.402v-.02a1.21 1.21 0 00-.061-.4c-.045-.134-.101-.2-.183-.333-.084-.066-.167-.132-.267-.132h-.016c-.093 0-.176.03-.262.132a.8.8 0 00-.205.334 1.18 1.18 0 00-.09.4v.019c.002.089.008.179.02.267-.193-.067-.438-.135-.607-.202a1.635 1.635 0 01-.018-.2v-.02a1.772 1.772 0 01.15-.768c.082-.22.232-.406.43-.533a.985.985 0 01.594-.2zm-2.962.059h.036c.142 0 .27.048.399.135.146.129.264.288.344.465.09.199.14.4.153.667v.004c.007.134.006.2-.002.266v.08c-.03.007-.056.018-.083.024-.152.055-.274.135-.393.2.012-.09.013-.18.003-.267v-.015c-.012-.133-.04-.2-.082-.333a.613.613 0 00-.166-.267.248.248 0 00-.183-.064h-.021c-.071.006-.13.04-.186.132a.552.552 0 00-.12.27.944.944 0 00-.023.33v.015c.012.135.037.2.08.334.046.134.098.2.166.268.01.009.02.018.034.024-.07.057-.117.07-.176.136a.304.304 0 01-.131.068 2.62 2.62 0 01-.275-.402 1.772 1.772 0 01-.155-.667 1.759 1.759 0 01.08-.668 1.43 1.43 0 01.283-.535c.128-.133.26-.2.418-.2zm1.37 1.706c.332 0 .733.065 1.216.399.293.2.523.269 1.052.468h.003c.255.136.405.266.478.399v-.131a.571.571 0 01.016.47c-.123.31-.516.643-1.063.842v.002c-.268.135-.501.333-.775.465-.276.135-.588.292-1.012.267a1.139 1.139 0 01-.448-.067 3.566 3.566 0 01-.322-.198c-.195-.135-.363-.332-.612-.465v-.005h-.005c-.4-.246-.616-.512-.686-.71-.07-.268-.005-.47.193-.6.224-.135.38-.271.483-.336.104-.074.143-.102.176-.131h.002v-.003c.169-.202.436-.47.839-.601.139-.036.294-.065.466-.065zm2.8 2.142c.358 1.417 1.196 3.475 1.735 4.473.286.534.855 1.659 1.102 3.024.156-.005.33.018.513.064.646-1.671-.546-3.467-1.089-3.966-.22-.2-.232-.335-.123-.335.59.534 1.365 1.572 1.646 2.757.13.535.16 1.104.021 1.67.067.028.135.06.205.067 1.032.534 1.413.938 1.23 1.537v-.043c-.06-.003-.12 0-.18 0h-.016c.151-.467-.182-.825-1.065-1.224-.915-.4-1.646-.336-1.77.465-.008.043-.013.066-.018.135-.068.023-.139.053-.209.064-.43.268-.662.669-.793 1.187-.13.533-.17 1.156-.205 1.869v.003c-.02.334-.17.838-.319 1.35-1.5 1.072-3.58 1.538-5.348.334a2.645 2.645 0 00-.402-.533 1.45 1.45 0 00-.275-.333c.182 0 .338-.03.465-.067a.615.615 0 00.314-.334c.108-.267 0-.697-.345-1.163-.345-.467-.931-.995-1.788-1.521-.63-.4-.986-.87-1.15-1.396-.165-.534-.143-1.085-.015-1.645.245-1.07.873-2.11 1.274-2.763.107-.065.037.135-.408.974-.396.751-1.14 2.497-.122 3.854a8.123 8.123 0 01.647-2.876c.564-1.278 1.743-3.504 1.836-5.268.048.036.217.135.289.202.218.133.38.333.59.465.21.201.477.335.876.335.039.003.075.006.11.006.412 0 .73-.134.997-.268.29-.134.52-.334.74-.4h.005c.467-.135.835-.402 1.044-.7zm2.185 8.958c.037.6.343 1.245.882 1.377.588.134 1.434-.333 1.791-.765l.211-.01c.315-.007.577.01.847.268l.003.003c.208.199.305.53.391.876.085.4.154.78.409 1.066.486.527.645.906.636 1.14l.003-.007v.018l-.003-.012c-.015.262-.185.396-.498.595-.63.401-1.746.712-2.457 1.57-.618.737-1.37 1.14-2.036 1.191-.664.053-1.237-.2-1.574-.898l-.005-.003c-.21-.4-.12-1.025.056-1.69.176-.668.428-1.344.463-1.897.037-.714.076-1.335.195-1.814.12-.465.308-.797.641-.984l.045-.022zm-10.814.049h.01c.053 0 .105.005.157.014.376.055.706.333 1.023.752l.91 1.664.003.003c.243.533.754 1.064 1.189 1.637.434.598.77 1.131.729 1.57v.006c-.057.744-.48 1.148-1.125 1.294-.645.135-1.52.002-2.395-.464-.968-.536-2.118-.469-2.857-.602-.369-.066-.61-.2-.723-.4-.11-.2-.113-.602.123-1.23v-.004l.002-.003c.117-.334.03-.752-.027-1.118-.055-.401-.083-.71.043-.94.16-.334.396-.4.69-.533.294-.135.64-.202.915-.47h.002v-.002c.256-.268.445-.601.668-.838.19-.201.38-.336.663-.336zm7.159-9.074c-.435.201-.945.535-1.488.535-.542 0-.97-.267-1.28-.466-.154-.134-.28-.268-.373-.335-.164-.134-.144-.333-.074-.333.109.016.129.134.199.2.096.066.215.2.36.333.292.2.68.467 1.167.467.485 0 1.053-.267 1.398-.466.195-.135.445-.334.648-.467.156-.136.149-.267.279-.267.128.016.034.134-.147.332a8.097 8.097 0 01-.69.468zm-1.082-1.583V5.64c-.006-.02.013-.042.029-.05.074-.043.18-.027.26.004.063 0 .16.067.15.135-.006.049-.085.066-.135.066-.055 0-.092-.043-.141-.068-.052-.018-.146-.008-.163-.065zm-.551 0c-.02.058-.113.049-.166.066-.047.025-.086.068-.14.068-.05 0-.13-.02-.136-.068-.01-.066.088-.133.15-.133.08-.031.184-.047.259-.005.019.009.036.03.03.05v.02h.003z"/>'),
    'arch': ('Arch Linux', '#1388bd', {'en': 'Package with Hyprland', 'de': 'Paket mit Hyprland'},
             '<path d="M11.39.605C10.376 3.092 9.764 4.72 8.635 7.132c.693.734 1.543 1.589 2.923 2.554-1.484-.61-2.496-1.224-3.252-1.86C6.86 10.842 4.596 15.138 0 23.395c3.612-2.085 6.412-3.37 9.021-3.862a6.61 6.61 0 01-.171-1.547l.003-.115c.058-2.315 1.261-4.095 2.687-3.973 1.426.12 2.534 2.096 2.478 4.409a6.52 6.52 0 01-.146 1.243c2.58.505 5.352 1.787 8.914 3.844-.702-1.293-1.33-2.459-1.929-3.57-.943-.73-1.926-1.682-3.933-2.713 1.38.359 2.367.772 3.137 1.234-6.09-11.334-6.582-12.84-8.67-17.74zM22.898 21.36v-.623h-.234v-.084h.562v.084h-.234v.623h.331v-.707h.142l.167.5.034.107a2.26 2.26 0 01.038-.114l.17-.493H24v.707h-.091v-.593l-.206.593h-.084l-.205-.602v.602h-.091"/>'),
    'web': ('Web', '#7c3aed', {'en': 'For your own server', 'de': 'Für deinen Server'},
            '<g fill="none" stroke="#fff" stroke-width="1.800"><circle cx="12" cy="12" r="10"/><ellipse cx="12" cy="12" rx="4.300" ry="10"/><path d="M2.500 8.500h19M2.500 15.500h19"/></g>'),
}


def outline(font, text, weight, size, x, y, fill, middle=False):
    """Text als Umriss (Inter, OFL 1.1): GitHub lädt in Bildern keine Schrift, so sieht es überall gleich aus."""
    k, glyphs, pos, parts = size / font['em'], font[weight], 0, []
    for ch in text:
        width, path = glyphs[ch]
        if path:
            parts.append(f'<path transform="translate({pos})" d="{path}"/>')
        pos += width
    if middle:
        x -= pos * k / 2
    return f'<g fill="{fill}" transform="translate({x:.2f} {y}) scale({k:.5f} {-k:.5f})">{"".join(parts)}</g>'


def buttons(ver):
    """Download-Knöpfe für die README mit grüner Version. Die Nummer kommt aus der App."""
    font = json.loads(read('tools', 'inter-umrisse.json'))
    for key, (name, color, subs, icon) in BUTTONS.items():
        for lang, sub in subs.items():
            write(os.path.join(ROOT, 'docs', 'readme', f'version-{key}-{lang}.svg'),
                  f'<svg xmlns="http://www.w3.org/2000/svg" width="236" height="104" viewBox="0 0 236 104" role="img" aria-label="{name} {ver}">\n'
                  f'<rect x="1" y="1" width="234" height="102" rx="16" fill="#17171b" stroke="{color}" stroke-width="1.5"/>\n'
                  f'<rect x="16" y="14" width="42" height="42" rx="11" fill="{color}"/>'
                  f'<svg x="24.5" y="22.5" width="25" height="25" viewBox="0 0 24 24" fill="#fff">{icon}</svg>\n'
                  + outline(font, name, '700', 19, 72, 34, '#fff') + outline(font, sub, '400', 12.5, 72, 51, '#c2c2cc')
                  + f'\n<rect x="16" y="67" width="204" height="25" rx="8" fill="#15803d"/>'
                  + outline(font, ver, '700', 14, 118, 84.5, '#fff', True) + '\n</svg>\n')
    print('docs/readme/version-*.svg', ver)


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
    # Kopie der Programmdateien vor einem Update, nur die bekannten Dateien
    cl = os.path.join(ROOT, 'build', 'copy.nsh')
    copy = ['!macro COPYAPP FROM TO', 'CreateDirectory "${TO}"'] + [f'CreateDirectory "${{TO}}\\{a}"' for a in sorted(dirs)]
    for a in arcs:
        copy += [f'IfFileExists "${{FROM}}\\{a}" 0 +2', f'CopyFiles /SILENT /FILESONLY "${{FROM}}\\{a}" "${{TO}}\\{a}"']
    write(cl, '\n'.join(copy + ['!macroend']) + '\n')
    out = os.path.join(DIST, f'NexusSpace-{slug(ver)}-Windows-Setup.exe')
    subprocess.run([nsis, '-V2', '-INPUTCHARSET', 'UTF8', f'-DVERSION={ver}', f'-DNUMVERSION={ver.split()[0]}', f'-DSRC={d}', f'-DOUT={out}', f'-DFILELIST={fl}', f'-DCOPYLIST={cl}',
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
    buttons(v)
    if '--release' in sys.argv:
        shutil.rmtree(DIST, ignore_errors=True)
        release(v)
        checksums()
        github(v)
