#!/usr/bin/env python3
"""Dependency-free, localhost-only LifeLoop meeting workflow demo."""
import argparse
import errno
from contextlib import nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import sqlite3
import tempfile
from urllib.parse import parse_qs, urlsplit

from workflow.demo_service import DemoService
from workflow.json_input import load_json
from workflow.export import export_csv, export_audit

ASSETS = Path(__file__).resolve().parent / "presentation"
MAX_BODY = 500_000
STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/styles.css": ("styles.css", "text/css; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8")}


class DemoHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    def __init__(self, port, service):
        self.service = service
        self.token = secrets.token_urlsafe(32)
        super().__init__(("127.0.0.1", port), DemoHandler)
        self.hosts = {f"127.0.0.1:{self.server_port}", f"localhost:{self.server_port}"}


class DemoHandler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, fmt, *args):
        # No note contents, task identifiers or secrets are written to HTTP logs.
        pass

    def send_data(self, status, body, mime, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def send_json(self, status, value):
        self.send_data(status, json.dumps(value, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def valid_host(self):
        if self.headers.get("Host") not in self.server.hosts:
            self.send_json(403, {"error": "Only the local demo origin is permitted"})
            return False
        return True

    def do_GET(self):
        if not self.valid_host():
            return
        url = urlsplit(self.path)
        service = self.server.service
        try:
            if url.path in STATIC:
                name, mime = STATIC[url.path]
                self.send_data(200, (ASSETS / name).read_bytes(), mime)
            elif url.path == "/api/health":
                # A lightweight SQLite read distinguishes server reachability from data readiness.
                service.check_ready()
                self.send_json(200, {"status": "ready", "mode": "disposable" if service.disposable else "persistent"})
            elif url.path == "/api/session":
                self.send_json(200, {"token": self.server.token, "sample": service.sample(),
                                     "proposal_sample": service.proposal_sample(), "can_reset": service.disposable})
            elif url.path == "/api/state":
                self.send_json(200, service.snapshot())
            elif url.path == "/api/audit/export":
                item_id = parse_qs(url.query).get("item_id", [""])[0]
                service.item_id({"item_id": item_id})
                self.send_data(200, export_audit(service.audit(item_id)).encode(),
                               "text/csv; charset=utf-8", "workflow-audit.csv")
            elif url.path == "/api/audit":
                item_id = parse_qs(url.query).get("item_id", [""])[0]
                self.send_json(200, {"audit": service.audit(item_id)})
            elif url.path in {"/api/export", "/api/handoff"}:
                params = parse_qs(url.query)
                search = params.get("search", [""])[0]
                status = params.get("status", [None])[0]
                if len(search) > 1000:
                    raise ValueError("Search is too long")
                filters = {key: params.get(key, [None])[0] for key in ("kind", "meeting", "owner")}
                if any(value is not None and len(value) > 200 for value in filters.values()):
                    raise ValueError("Filter is too long")
                if url.path == "/api/handoff":
                    scope = params.get("scope", ["summary"])[0]
                    if scope not in {"summary", "ready"}:
                        raise ValueError("Unknown handoff scope")
                    result = service.handoff(search=search, status=status, ready_only=scope == "ready", **filters)
                    self.send_data(200, json.dumps(result, ensure_ascii=False, indent=2).encode(),
                                   "application/json; charset=utf-8", "workflow-ready-handoff.json" if scope == "ready" else "workflow-handoff.json")
                else:
                    csv = export_csv(service.export_items(search, status, **filters)).encode("utf-8")
                    self.send_data(200, csv, "text/csv; charset=utf-8", "workflow.csv")
            else:
                self.send_json(404, {"error": "Not found"})
        except ValueError as exc:
            self.send_json(400, {"error": str(exc)})
        except (OSError, sqlite3.Error):
            self.send_json(500, {"error": "Local data unavailable"})

    def do_POST(self):
        if not self.valid_host():
            return
        origin = self.headers.get("Origin")
        if origin != "http://" + self.headers["Host"] or not secrets.compare_digest(
                self.headers.get("X-Demo-Token", "").encode(), self.server.token.encode()):
            self.send_json(403, {"error": "Invalid local request token"})
            return
        try:
            lengths = self.headers.get_all("Content-Length", [])
            if self.headers.get("Transfer-Encoding") or len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit():
                raise ValueError("Expected one decimal Content-Length and no transfer encoding")
            length = int(lengths[0])
            if length < 0 or length > MAX_BODY or self.headers.get_content_type() != "application/json":
                self.send_json(400, {"error": "Expected a bounded JSON request"})
                return
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise ValueError("Incomplete JSON request")
            payload = load_json(raw)
            if not isinstance(payload, dict):
                raise ValueError("expected a JSON object")
            service = self.server.service
            actions = {"/api/preview": service.preview, "/api/import": service.commit,
                       "/api/amend": service.amend, "/api/transition": service.transition,
                       "/api/reset": service.reset}
            action = actions.get(urlsplit(self.path).path)
            if action is None:
                self.send_json(404, {"error": "Not found"})
                return
            self.send_json(200, action(payload))
        except TimeoutError:
            self.send_json(408, {"error": "Request timed out; retry from the preview."})
        except (UnicodeError, TypeError, RecursionError, json.JSONDecodeError):
            self.send_json(400, {"error": "Invalid request. Check the notes, JSON and selected fields."})
        except ValueError as exc:
            self.send_json(400, {"error": str(exc) or "Invalid workflow state change."})
        except sqlite3.Error:
            self.send_json(500, {"error": "Local database unavailable"})


def open_server(port, service):
    """Prefer the familiar port; use a free port when the default is already occupied."""
    if port is not None:
        if not 0 <= port <= 65535:
            raise ValueError("port must be between 0 and 65535")
        return DemoHTTPServer(port, service)
    try:
        return DemoHTTPServer(8765, service)
    except OSError as exc:
        if exc.errno != errno.EADDRINUSE:
            raise
        return DemoHTTPServer(0, service)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, help="Port to use (default 8765 or a free port if occupied; 0 chooses a free port)")
    parser.add_argument("--db", type=Path, help="Optional persistent local SQLite database")
    parser.add_argument("--seed", action="store_true", help="Insert synthetic records into the specified database")
    args = parser.parse_args()
    context = tempfile.TemporaryDirectory(prefix="lifeloop-demo-") if args.db is None else nullcontext(None)
    with context as directory:
        path = args.db or Path(directory) / "demo.sqlite3"
        service = DemoService(path, disposable=args.db is None)
        if args.db is None or args.seed:
            service.seed()
        try:
            server = open_server(args.port, service)
        except (OSError, ValueError) as exc:
            parser.error(f"Cannot start local server: {exc}. Try --port 0.")
        with server:
            print(f"LifeLoop demo: http://127.0.0.1:{server.server_port}", flush=True)
            print("Local only. Disposable synthetic session." if args.db is None else "Local persistent database; reset is disabled.", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
