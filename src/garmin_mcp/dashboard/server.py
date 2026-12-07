"""Localhost-only analytics dashboard.

Binds to 127.0.0.1, refuses any Host header other than its own (DNS-rebinding
defense), requires a custom header on the one state-changing request (CSRF
defense), and serves a strict CSP so the page can load nothing from elsewhere.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import threading
import webbrowser
from datetime import date
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from typing import Any

from garmin_mcp.auth import NotLoggedIn, get_client
from garmin_mcp.dashboard import data, metrics

log = logging.getLogger("garmin_mcp.dashboard")

# Loopback by default. The container image listens on 0.0.0.0 inside its own network
# namespace, and compose publishes the port on the host's loopback only.
HOST = os.environ.get("GARMIN_DASHBOARD_HOST", "127.0.0.1")
DEFAULT_PORT = int(os.environ.get("GARMIN_DASHBOARD_PORT", "8765"))
SYNC_HEADER = "X-Garmin-Dashboard"

# Scripts only from this server. Inline styles are allowed because Svelte sets
# style attributes for chart geometry; they cannot execute code.
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "font-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
}
NOT_BUILT = (
    b"The dashboard UI hasn't been built yet. Run ./run dashboard (or: cd web && npm ci && npm run build)."
)


def static_file(path: str) -> tuple[bytes, str] | None:
    """Resolve a URL path to a built UI file, never escaping the static folder."""
    root = resources.files("garmin_mcp.dashboard").joinpath("static")
    if path == "/":
        path = "/index.html"
    parts = path.lstrip("/").split("/")
    if any(p in ("", ".", "..") or "\\" in p for p in parts):
        return None
    ext = "." + parts[-1].rsplit(".", 1)[-1] if "." in parts[-1] else ""
    if ext not in CONTENT_TYPES:
        return None
    target = root.joinpath(*parts)
    if not target.is_file():
        return None
    return target.read_bytes(), CONTENT_TYPES[ext]


class SyncState:
    """One sync at a time, run in the background; readers see the last result."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.running = False
        self.error: str | None = None

    def start(self) -> bool:
        with self.lock:
            if self.running:
                return False
            self.running = True
            self.error = None
        threading.Thread(target=self._run, daemon=True).start()
        return True

    def _run(self) -> None:
        error = None
        try:
            data.sync(get_client())
        except NotLoggedIn:
            error = "not_logged_in"
        except Exception:
            log.exception("sync failed")
            error = "sync_failed"
        with self.lock:
            self.running = False
            self.error = error

    def status(self) -> dict[str, Any]:
        raw = data.load()
        with self.lock:
            return {
                "syncing": self.running,
                "error": self.error,
                "synced_at": raw and raw.get("synced_at"),
            }


def make_handler(port: int, state: SyncState) -> type[BaseHTTPRequestHandler]:
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    allowed_origins = {f"http://{h}" for h in allowed_hosts}

    class Handler(BaseHTTPRequestHandler):
        server_version = "garmin-dashboard"
        sys_version = ""

        def log_message(self, format: str, *args: Any) -> None:
            log.debug(format, *args)

        def _send(self, status: int, body: bytes, content_type: str, cache: str = "no-store") -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Opener-Policy", "same-origin")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, payload: Any) -> None:
            self._send(status, json.dumps(payload).encode(), "application/json")

        def _host_ok(self) -> bool:
            if self.headers.get("Host") in allowed_hosts:
                return True
            self._send(HTTPStatus.MISDIRECTED_REQUEST, b"wrong host", "text/plain")
            return False

        def do_GET(self) -> None:
            if not self._host_ok():
                return
            path = self.path.split("?", 1)[0]
            if path == "/api/status":
                self._json(HTTPStatus.OK, state.status())
            elif path == "/api/dashboard":
                raw = data.load()
                if raw is None:
                    self._json(HTTPStatus.OK, {"empty": True, **state.status()})
                else:
                    self._json(HTTPStatus.OK, {**metrics.build(raw, date.today()), **state.status()})
            elif found := static_file(path):
                body, ctype = found
                # Vite fingerprints everything under assets/, so it can be cached.
                cache = "public, max-age=31536000, immutable" if path.startswith("/assets/") else "no-store"
                self._send(HTTPStatus.OK, body, ctype, cache)
            elif path == "/":
                self._send(HTTPStatus.SERVICE_UNAVAILABLE, NOT_BUILT, "text/plain; charset=utf-8")
            else:
                self._send(HTTPStatus.NOT_FOUND, b"not found", "text/plain")

        def do_POST(self) -> None:
            if not self._host_ok():
                return
            origin = self.headers.get("Origin")
            if self.headers.get(SYNC_HEADER) != "1" or (origin and origin not in allowed_origins):
                self._send(HTTPStatus.FORBIDDEN, b"forbidden", "text/plain")
                return
            if self.path != "/api/sync":
                self._send(HTTPStatus.NOT_FOUND, b"not found", "text/plain")
                return
            started = state.start()
            self._json(HTTPStatus.ACCEPTED, {"started": started, **state.status()})

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(prog="garmin-dashboard", description="Local Garmin analytics dashboard.")
    parser.add_argument("--host", default=HOST, help="interface to listen on (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-open", action="store_true", help="don't open a browser tab")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, stream=sys.stderr)

    state = SyncState()
    httpd = ThreadingHTTPServer((args.host, args.port), make_handler(args.port, state))
    url = f"http://127.0.0.1:{args.port}/"
    state.start()
    print(f"Dashboard running at {url}  (local only; Ctrl-C to stop)", file=sys.stderr)
    if not args.no_open:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
