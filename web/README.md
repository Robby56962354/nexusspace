# NexusSpace on the web (self-hosting)

The web version is a static page: `index.html` plus icons, manifest and service worker.
Notes are stored **in the browser** of the respective device, not on the server.
On the iPad: open the page in Safari → Share → “Add to Home Screen”.

> `index.html` is built from `app/NexusSpace.html`: `python3 tools/build.py`

## Option 1: Netlify

1. Drag and drop the `web` folder onto https://app.netlify.com/drop – or connect the repository with *Base directory* `web`, *Publish directory* `web`, and no build command.
2. Access with username + password: on Netlify this is only available on paid plans (see `_headers`).

Netlify is a host, not your own server: Netlify sees IP addresses and requests, but no notes.

## Option 2: your own server (recommended for username + password)

- **Caddy** (https automatically): `deploy/Caddyfile`
- **nginx**: `deploy/nginx.conf` plus `deploy/nexusspace-headers.conf` (security headers, copy to `/etc/nginx/snippets/`)

Both examples protect the page with username + password (HTTP Basic Auth over https) and disable access logs.
Runs e.g. on a Raspberry Pi or NAS. Without `https://`, encryption does not work in the browser (except via `localhost`).

## Username, password, key

| What | Where | Who sets it |
|---|---|---|
| Username + password | server (Basic Auth) | the server operator |
| Key for the notes | App → Settings → Encryption | each user, never sent to the server |

## AI with Ollama in the browser (beta)

The browser may only talk to Ollama on the **same device**. Ollama must allow the page:

```bash
OLLAMA_ORIGINS=https://notes.example.com ollama serve
```

Safari (iPad) usually blocks this. In that case, simply use the app without AI.

## Legal notes for public hosting

If you only use the web version yourself (e.g. behind username + password), this is enough. If you make it available **publicly for others**, you are the operator of the site: in Germany/the EU you then usually need your own **privacy policy** (your host processes IP addresses) and, depending on the purpose, a **legal notice (Impressum)**. Neither is part of NexusSpace and must be added by you.
