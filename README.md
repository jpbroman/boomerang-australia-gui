# Boomerang Australia — general GUI

This folder contains a UI that is independent of which language implements the
game engine. It talks only to the **v1 UI protocol** described in
[`protocol/PROTOCOL.md`](protocol/PROTOCOL.md). The same contract is implemented
by `code-CPP`, `code-Rust`, `code-Python` and `code` (Java).

There are two frontends sharing one Python core:

- **Web**: React + Vite app in `web/`, served through the SSE/HTTP bridge
  `bridge.py`.
- **Desktop**: native GTK4 app in `desktop/gui.py` (PyGObject).

Both use `core/`: one protocol client (`core/client.py`) that handles frames,
the capability handshake, structured prompts and the legacy text fallback.

## Install

Python 3.10+ is required. The bridge and core use only the standard library.
The desktop frontend needs GTK4 and PyGObject:

```sh
sudo apt install python3-gi gir1.2-gtk-4.0
```

For the web frontend:

```sh
cd web
npm install
```

## Run

Start a game server in one of the other projects, e.g.:

```sh
python3 ../code-Python/main.py 1 1
```

Then choose a frontend.

### Web UI

Build once, then run the bridge:

```sh
cd web && npm run build && cd ..
python3 bridge.py --host 127.0.0.1
```

Open <http://localhost:8765>. The bridge also exposes:

- `GET /events` — server-sent events (`message`, `prompt`, `finish`, `error`)
- `POST /answer` — `{ "id": "...", "value": "A" }`
- `POST /connect` — `{ "host": "127.0.0.1" }` to switch servers

For development with hot reload, run `python3 bridge.py --no-auto-connect` and
`npm run dev` in `web/`; Vite proxies the three endpoints to the bridge.

### Desktop UI

```sh
python3 desktop/gui.py 127.0.0.1
```

Add `--legacy` to either frontend to connect to an old server that does not
understand the capability handshake. The terminal clients in `code-CPP`,
`code-Python` and `code-Rust` accept the same flag.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

The tests cover frame encoding, UTF-8 byte lengths, structured payloads and
parsing of legacy text prompts.
