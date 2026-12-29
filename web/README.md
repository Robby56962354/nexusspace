# NexusSpace on the web (self-hosted)

The web version is a static page: `index.html` (English), `de.html` (German, only loaded when selected) plus icons, manifest and service worker.
Notes are saved **in the browser** of each device, not on the server.
On iPad: open the page in Safari → Share → “Add to Home Screen”.

> The pages are built from `app/src/NexusSpace.html`: `python3 tools/build.py`

## Option 1: Netlify

1. Drag the folder `web` onto https://app.netlify.com/drop – or connect the repository with *Base directory* `web`, *Publish directory* `web`, no build command.
2. Access with name + password is only available in Netlify’s paid plans (see `_headers`).

Netlify is a host, not your own server: Netlify sees IP addresses and requests, but no notes.

## Option 2: your own server (recommended for name + password)

- **Caddy** (automatic https): `deploy/Caddyfile`
- **nginx**: `deploy/nginx.conf` plus `deploy/nexusspace-headers.conf` (security headers, copy to `/etc/nginx/snippets/`)

Both examples protect the page with name + password (HTTP Basic Auth over https) and turn off access logs.
Runs on a Raspberry Pi or NAS, for example. Without `https://`, encryption does not work in the browser (except on `localhost`).

## Name, password, key

| What | Where | Who sets it |
|---|---|---|
| Name + password | server (Basic Auth) | whoever runs the server |
| Key for the notes | app → Settings → Data → Encryption | each user, never sent to the server |

## AI with Ollama in the browser (test phase)

The browser may only talk to Ollama on the **same device**. Ollama must allow the page:

```bash
OLLAMA_ORIGINS=https://notes.example.com ollama serve
```

Safari (iPad) usually blocks this. Then use NexusSpace without AI.

## Running it publicly

If only you use the web version (for example behind name + password), nothing else is needed. If you offer it **publicly to others**, you are the operator of the site: in the EU you then usually need your own **privacy policy** (your host processes IP addresses) and, in Germany, depending on the purpose, a legal notice (**Impressum**). NexusSpace does not include either.
