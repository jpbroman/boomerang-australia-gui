#!/usr/bin/env python3
"""HTTP/SSE bridge between the React web UI and the TCP game protocol."""

from __future__ import annotations

import argparse
import json
import mimetypes
import queue
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from core import Prompt, Session

ROOT = Path(__file__).resolve().parent
WEB_ROOT = ROOT / "web" / "dist"


class Hub:
    """Frontend implementation that relays events to browser clients."""

    def __init__(self) -> None:
        self._subscribers: set[queue.Queue] = set()
        self._history: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        self._pending: tuple[str, str, threading.Event] | None = None

    def add(self, subscriber: queue.Queue) -> None:
        with self._lock:
            self._subscribers.add(subscriber)
            snapshot = list(self._history)
        for event in snapshot:
            subscriber.put(event)

    def remove(self, subscriber: queue.Queue) -> None:
        with self._lock:
            self._subscribers.discard(subscriber)

    def _publish(self, event: dict[str, Any]) -> None:
        with self._lock:
            self._history.append(event)
            subscribers = list(self._subscribers)
        for subscriber in subscribers:
            subscriber.put(event)

    def show(self, text: str) -> None:
        self._publish({"type": "message", "text": text})

    def ask(self, prompt: Prompt) -> str:
        done = threading.Event()
        with self._lock:
            self._pending = (prompt.id, "", done)
        self._publish(
            {
                "type": "prompt",
                "prompt": {
                    "id": prompt.id,
                    "title": prompt.title,
                    "mode": prompt.mode,
                    "choices": [
                        {
                            "id": choice.id,
                            "label": choice.label,
                            "attributes": choice.attributes,
                        }
                        for choice in prompt.choices
                    ],
                    "allowText": prompt.allow_text,
                },
            }
        )
        done.wait()
        with self._lock:
            value = self._pending[1] if self._pending else ""
            self._pending = None
        return value

    def finished(self, text: str) -> None:
        self._publish({"type": "finish", "text": text})

    def error(self, text: str) -> None:
        self._publish({"type": "error", "text": text})

    def answer(self, identifier: str, value: str) -> bool:
        with self._lock:
            if not self._pending:
                return False
            pending_id, _, done = self._pending
            self._pending = (pending_id, value, done)
        done.set()
        return True


class Handler(BaseHTTPRequestHandler):
    hub: Hub
    structured: bool

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        pass

    def _cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def _json(self, status: int, body: dict[str, Any]) -> None:
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self._cors()
        self.end_headers()
        self.wfile.write(data)

    def _body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if not length:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/events":
            self._events()
            return
        self._static()

    def do_POST(self) -> None:  # noqa: N802
        if self.path == "/answer":
            data = self._body()
            ok = self.hub.answer(str(data.get("id", "")), str(data.get("value", "")))
            self._json(200 if ok else 404, {"ok": ok})
            return
        if self.path == "/connect":
            data = self._body()
            host = str(data.get("host", "127.0.0.1"))
            session = Session(host, self.hub, "web", self.structured)
            session.start()
            self._json(200, {"ok": True, "host": host})
            return
        self._json(404, {"error": "not found"})

    def _events(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self._cors()
        self.end_headers()

        subscriber: queue.Queue = queue.Queue()
        self.hub.add(subscriber)
        try:
            while True:
                try:
                    event = subscriber.get(timeout=15)
                except queue.Empty:
                    self.wfile.write(b": keep-alive\n\n")
                    self.wfile.flush()
                    continue
                data = json.dumps(event, separators=(",", ":"))
                self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            self.hub.remove(subscriber)

    def _static(self) -> None:
        relative = self.path.split("?", 1)[0].lstrip("/")
        target = (WEB_ROOT / relative).resolve()
        if relative and WEB_ROOT.resolve() not in target.parents:
            self._json(403, {"error": "forbidden"})
            return
        if not target.is_file():
            target = WEB_ROOT / "index.html"
        if not target.is_file():
            self.send_response(404)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"Build the web UI with: cd web && npm run build\n")
            return
        content = target.read_bytes()
        mime = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def main() -> None:
    parser = argparse.ArgumentParser(description="Boomerang Australia web GUI bridge")
    parser.add_argument("--host", default="127.0.0.1", help="game server host")
    parser.add_argument("--port", type=int, default=8765, help="HTTP bridge port")
    parser.add_argument("--legacy", action="store_true", help="use legacy text protocol")
    parser.add_argument("--no-auto-connect", action="store_true")
    args = parser.parse_args()

    hub = Hub()
    Handler.hub = hub
    Handler.structured = not args.legacy

    if not args.no_auto_connect:
        Session(args.host, hub, "web", not args.legacy).start()

    server = ThreadingHTTPServer(("0.0.0.0", args.port), Handler)
    server.daemon_threads = True
    print(f"Web GUI at http://localhost:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
