#!/usr/bin/env python3
"""HTTP surface of blocks: the kit's files, app specs, the event log, live reload.

    GET  /                          landing page: every app in ~/apps
    GET  /app/<id>                  the app shell (kit/index.html)
    GET  /static/<path>             kit files (js, css, vendor)
    GET  /api/schema                the block catalogue (schema.py) as JSON
    GET  /api/apps                  [{id, title, submitted, events}]
    GET  /api/apps/<id>             {spec, version}   version = app.json mtime
    GET  /api/apps/<id>/events?since=N
    POST /api/apps/<id>/events      one event; returns {ok, count}
    GET  /api/apps/<id>/transcript  the text an agent reads
    GET  /api/apps/<id>/assets/<p>  files from the app's assets/ directory
    GET  /api/apps/<id>/live        SSE: spec changed / new events

Binds 127.0.0.1 by default. There is no authentication: only widen with --host
on a network you trust.
"""
import argparse
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import schema
import store

KIT = os.path.join(store.HOME, "kit")
CONTENT_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                 ".css": "text/css; charset=utf-8", ".json": "application/json", ".svg": "image/svg+xml",
                 ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                 ".webp": "image/webp", ".gif": "image/gif", ".woff2": "font/woff2",
                 ".md": "text/markdown; charset=utf-8"}
EVENT_KINDS = ("answer", "comment", "submit", "open")

INDEX = """<!doctype html><meta charset=utf-8><title>apps</title>
<style>body{background:#0b0e13;color:#e9ecf3;font:15px/1.6 system-ui,sans-serif;margin:0;
padding:40px;max-width:760px}h1{font-size:20px}ul{list-style:none;padding:0;display:grid;gap:10px}
li{display:flex;gap:12px;align-items:baseline;border-bottom:1px solid #232a36;padding-bottom:10px}
a{color:#7aa2f7;text-decoration:none;font-size:17px}code{color:#8b93a7;font-size:12px;margin-left:auto}
.open{color:#f0b429;font-size:11px}.ok{color:#3ddc84;font-size:11px}
p{color:#8b93a7;font-size:12px}</style>
<h1>apps</h1><ul>{{rows}}</ul>
<p>apps live in {{apps_dir}} · create one with <code>blocks new &lt;id&gt; --template questions</code></p>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = "blocks/1.0"

    def log_message(self, fmt, *args):
        if self.server.verbose:
            sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))

    # -- responses -------------------------------------------------------
    def send_body(self, body, ctype, status=200):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, payload, status=200):
        self.send_body(json.dumps(payload, ensure_ascii=False).encode(), "application/json", status)

    def send_text(self, text, status=200):
        self.send_body(text.encode(), "text/plain; charset=utf-8", status)

    def send_file(self, path, status=200):
        if not os.path.isfile(path):
            return self.send_text("not found\n", 404)
        with open(path, "rb") as fh:
            body = fh.read()
        self.send_body(body, CONTENT_TYPES.get(os.path.splitext(path)[1], "application/octet-stream"), status)

    def read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        try:
            return json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return {}

    def inside(self, root, relative):
        """Resolve a URL path under root, refusing anything that escapes it."""
        target = os.path.normpath(os.path.join(root, relative.lstrip("/")))
        return target if target == root or target.startswith(root + os.sep) else None

    # -- routing ---------------------------------------------------------
    def do_GET(self):
        url = urlparse(self.path)
        path, query = unquote(url.path), parse_qs(url.query)
        try:
            if path == "/":
                rows = "".join(
                    f'<li><a href="/app/{a["id"]}">{a["title"]}</a>'
                    f'<span class="{"ok" if a["submitted"] else "open"}">'
                    f'{"submitted" if a["submitted"] else "open"}</span><code>{a["id"]}</code></li>'
                    for a in self.list_apps())
                return self.send_body(
                    INDEX.replace("{{rows}}", rows or "<li>no apps yet</li>")
                         .replace("{{apps_dir}}", store.apps_dir()).encode(),
                    "text/html; charset=utf-8")
            if path.startswith("/app/"):
                return self.send_file(os.path.join(KIT, "index.html"))
            if path.startswith("/static/"):
                target = self.inside(KIT, path[len("/static/"):])
                return self.send_file(target) if target else self.send_text("not found\n", 404)
            if path == "/api/schema":
                return self.send_json(schema.catalogue())
            if path == "/api/apps":
                return self.send_json(self.list_apps())
            if path.startswith("/api/apps/"):
                return self.app_route([p for p in path.split("/") if p], query)
            return self.send_text("not found\n", 404)
        except FileNotFoundError as exc:
            return self.send_text(f"{exc}\n", 404)
        except ValueError as exc:
            return self.send_text(f"{exc}\n", 400)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def app_route(self, parts, query):
        app_id, rest = parts[2], parts[3:]
        if not rest:
            return self.send_json({"spec": store.load_spec(app_id),
                                   "version": store.spec_mtime(app_id)})
        if rest == ["events"]:
            events = store.read_events(app_id)
            since = int(query.get("since", ["0"])[0] or 0)
            return self.send_json({"events": events[since:], "count": len(events)})
        if rest == ["transcript"]:
            return self.send_text(store.transcript(app_id))
        if rest == ["live"]:
            return self.stream_live(app_id)
        if rest and rest[0] == "assets":
            store.load_spec(app_id)                       # 404 unless the app exists
            target = self.inside(os.path.join(store.app_dir(app_id), "assets"), "/".join(rest[1:]))
            return self.send_file(target) if target else self.send_text("not found\n", 404)
        return self.send_text("not found\n", 404)

    def do_POST(self):
        path = unquote(urlparse(self.path).path)
        if not (path.startswith("/api/apps/") and path.rstrip("/").endswith("/events")):
            return self.send_json({"error": "not found"}, 404)
        app_id = path.split("/")[3]
        event = self.read_body()
        if event.get("kind") not in EVENT_KINDS:
            return self.send_json({"error": f"kind must be one of {', '.join(EVENT_KINDS)}"}, 400)
        if not isinstance(event.get("block", ""), str) or not isinstance(event.get("anchor", ""), str):
            return self.send_json({"error": "block and anchor must be strings"}, 400)
        if event.get("kind") == "comment" and not str(event.get("text", "")).strip():
            return self.send_json({"error": "a comment needs text"}, 400)
        try:
            store.load_spec(app_id)
        except FileNotFoundError as exc:
            return self.send_json({"error": str(exc)}, 404)
        stored = store.append_event(app_id, event)
        return self.send_json({"ok": True, "event": stored, "count": len(store.read_events(app_id))})

    def list_apps(self):
        found = []
        try:
            names = sorted(os.listdir(store.apps_dir()))
        except FileNotFoundError:
            return found
        for name in names:
            if not os.path.isdir(os.path.join(store.apps_dir(), name)) or not store.APP_ID_RE.match(name):
                continue
            try:
                spec = store.load_spec(name)
                events = store.read_events(name)
            except (OSError, ValueError):
                continue
            found.append({"id": name, "title": spec.get("title", name),
                          "submitted": store.submitted(events), "events": len(events)})
        return found

    def stream_live(self, app_id):
        store.load_spec(app_id)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        version, seen = store.spec_mtime(app_id), len(store.read_events(app_id))
        try:
            while True:
                time.sleep(0.4)
                current_version, current_seen = store.spec_mtime(app_id), len(store.read_events(app_id))
                if current_version != version:
                    version = current_version
                    self.wfile.write(b"data: " + json.dumps({"type": "spec", "version": version}).encode() + b"\n\n")
                if current_seen != seen:
                    seen = current_seen
                    self.wfile.write(b"data: " + json.dumps({"type": "events", "count": seen}).encode() + b"\n\n")
                self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            return


def main():
    parser = argparse.ArgumentParser(description="blocks server")
    parser.add_argument("--port", type=int, default=int(os.environ.get("BLOCKS_PORT", "8788")))
    parser.add_argument("--host", default="127.0.0.1",
                        help="interface to bind (default 127.0.0.1; no auth anywhere)")
    parser.add_argument("--verbose", action="store_true", help="log every request")
    args = parser.parse_args()
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    httpd.daemon_threads = True
    httpd.verbose = args.verbose
    print(f"blocks on http://{args.host}:{args.port} · kit {KIT} · apps {store.apps_dir()}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
