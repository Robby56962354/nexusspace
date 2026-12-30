#!/usr/bin/env python3
"""Sign the update description, so that installed apps accept a new release.

  python3 tools/update.py key  <key.pem>    create the key once and write its public part into the two programs
  python3 tools/update.py sign <key.pem>    after  tools/build.py --release : write dist/github/update.txt and update.txt.sig

The private key is protected with a password and never belongs into this folder or onto GitHub.
Without it no update can be published that the installed apps would accept. Needs openssl.
"""
import base64, hashlib, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'dist', 'github')
PLACES = ((os.path.join(ROOT, 'linux', 'nexusspace.py'), r"(?m)^(UPDATE_KEY = ')([^']*)(')"),
          (os.path.join(ROOT, 'windows', 'Updater.cs'), r'(private const string Key = ")([^"]*)(")'))
FILES = ('NexusSpace-Windows-Setup.exe', 'NexusSpace-Linux-x86_64.AppImage', 'NexusSpace-Arch-Linux.zip')


def read(p):
    with open(p, encoding='utf-8') as f:
        return f.read()


def openssl(*args, data=None):
    return subprocess.run(['openssl', *args], input=data, stdout=subprocess.PIPE, check=True).stdout


def built_in_key():
    keys = {re.search(rx, read(p))[2] for p, rx in PLACES}
    if len(keys) != 1:
        sys.exit('The programs for Windows and Linux contain different keys.')
    return keys.pop()


def create(path):
    if os.path.realpath(path).startswith(ROOT + os.sep):
        sys.exit('Please keep the key outside the project folder.')
    if os.path.exists(path):
        sys.exit(f'{path} already exists.')
    if built_in_key():
        sys.exit('The programs already contain a key. With a new one, installed apps would no longer accept updates.')
    os.umask(0o077)
    openssl('genpkey', '-algorithm', 'RSA', '-pkeyopt', 'rsa_keygen_bits:3072', '-aes-256-cbc', '-out', path)
    write_key(path)
    print(f'Key saved: {path}\nKeep a copy of it and the password in a safe place.')


def write_key(path):
    pub = openssl('pkey', '-in', path, '-pubout')
    n = openssl('rsa', '-pubin', '-noout', '-modulus', data=pub).decode().strip().split('=')[1]
    key = base64.b64encode(bytes.fromhex(n)).decode()
    for p, rx in PLACES:
        s = re.sub(rx, lambda m: m[1] + key + m[3], read(p), count=1)
        with open(p, 'w', encoding='utf-8', newline='\n') as f:
            f.write(s)


def describe():
    name = re.search(r'<small>Version ([\d.]+ ?\w*)</small>', read(os.path.join(ROOT, 'app', 'NexusSpace.html')))[1]
    sums = dict(reversed(line.split('  ')) for line in read(os.path.join(OUT, 'SHA256SUMS.txt')).splitlines())
    lines = ['nexusspace-update 1', 'version ' + name.split()[0], 'name ' + name, 'tag v' + name.lower().replace(' ', '-')]
    for n in FILES:
        with open(os.path.join(OUT, n), 'rb') as f:
            raw = f.read()
        sha = hashlib.sha256(raw).hexdigest()
        if sums.get(n) != sha:
            sys.exit(f'{n} does not match SHA256SUMS.txt.')
        lines.append(f'file {n} {len(raw)} {sha}')
    return '\n'.join(lines) + '\n'


def sign(path):
    text = describe().encode()
    sig = base64.b64encode(openssl('dgst', '-sha256', '-sign', path, data=text))
    if not verify(text, sig, built_in_key()):
        sys.exit('This key does not match the key in the programs. Nothing was written.')
    for name, raw in (('update.txt', text), ('update.txt.sig', sig + b'\n')):
        with open(os.path.join(OUT, name), 'wb') as f:
            f.write(raw)
    print(text.decode() + 'Signed: dist/github/update.txt, dist/github/update.txt.sig')


def verify(data, sig, key):
    if not key:
        return False
    n = int.from_bytes(base64.b64decode(key), 'big')
    size = (n.bit_length() + 7) // 8
    tail = bytes.fromhex('3031300d060960864801650304020105000420') + hashlib.sha256(data).digest()
    want = b'\x00\x01' + b'\xff' * (size - len(tail) - 3) + b'\x00' + tail
    return pow(int.from_bytes(base64.b64decode(sig), 'big'), 65537, n) == int.from_bytes(want, 'big')


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] not in ('key', 'sign'):
        sys.exit(__doc__)
    (create if sys.argv[1] == 'key' else sign)(sys.argv[2])
