"""SeatBook 1.0 – web server (Python standard library only).

Run:  python -m sut            -> http://127.0.0.1:8000
      python -m sut --port 8123
"""
import json
import mimetypes
import os
import re
import threading
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import rules, store

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
CONFLICT = {"SEAT_TAKEN", "ALREADY_CANCELLED", "TRIP_CANCELLED"}


class Handler(BaseHTTPRequestHandler):
    server_version = "SeatBook/" + store.APP_VERSION

    def log_message(self, fmt, *args):  # keep the console quiet
        if os.environ.get("SEATBOOK_LOG"):
            super().log_message(fmt, *args)

    # ---------- helpers ----------
    def send_json(self, status, obj):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def error(self, status, code, message):
        self.send_json(status, {"error": code, "message": message})

    def read_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b""
        if not raw:
            return {}
        body = json.loads(raw.decode("utf-8"))
        if not isinstance(body, dict):
            raise ValueError("body must be a JSON object")
        return body

    def rule_error(self, e):
        self.error(409 if e.code in CONFLICT else 400, e.code, e.message)

    # ---------- GET ----------
    def do_GET(self):
        self._safe(self._get)

    def do_POST(self):
        self._safe(self._post)

    def _safe(self, fn):
        try:
            fn()
        except Exception as e:  # last line of defence: R13 says the API must not crash
            try:
                self.error(500, "INTERNAL_ERROR", "Unexpected error.")
            except Exception:
                pass

    def _get(self):
        url = urlparse(self.path)
        path = url.path
        try:
            if path == "/api/health":
                return self.send_json(200, {"status": "ok", "app": "SeatBook", "version": store.APP_VERSION,
                                            "now": store.now().isoformat(timespec="seconds")})
            if path == "/api/trips":
                q = {k: v[0] for k, v in parse_qs(url.query).items()}
                for key in ("from", "to", "date"):
                    if not q.get(key, "").strip():
                        return self.error(400, "MISSING_FIELD", f"'{key}' is required.")
                try:
                    d = date.fromisoformat(q["date"].strip())
                except ValueError:
                    return self.error(400, "INVALID_DATE", "Use the date format YYYY-MM-DD.")
                rules.check_travel_date(d, store.today())
                return self.send_json(200, {"trips": store.search(q["from"], q["to"], d)})
            m = re.fullmatch(r"/api/trips/([A-Z]{3}-[A-Z]{3}-\d{8})/seats", path)
            if m:
                t = store.trip(m.group(1))
                if t is None:
                    return self.error(404, "TRIP_NOT_FOUND", "No such trip.")
                return self.send_json(200, {"trip_id": t["trip_id"], "total": 40,
                                            "taken": sorted(store.taken_seats(t["trip_id"]))})
            m = re.fullmatch(r"/api/bookings/([^/]+)", path)
            if m:
                b = store.get_booking(m.group(1))
                if b is None:
                    return self.error(500, "INTERNAL_ERROR", "'NoneType' object is not subscriptable")
                return self.send_json(200, b)
            if path.startswith("/api/"):
                return self.error(404, "NOT_FOUND", "Unknown API path.")
            return self.serve_static(path)
        except rules.RuleError as e:
            return self.rule_error(e)

    def serve_static(self, path):
        if path in ("", "/"):
            path = "/index.html"
        full = os.path.normpath(os.path.join(STATIC, path.lstrip("/")))
        if not full.startswith(STATIC) or not os.path.isfile(full):
            self.send_response(404)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"Not found")
            return
        data = open(full, "rb").read()
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith("javascript"):
            ctype += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    # ---------- POST ----------
    def _post(self):
        path = urlparse(self.path).path
        try:
            body = self.read_json()
        except (ValueError, UnicodeDecodeError):
            return self.error(400, "INVALID_JSON", "The request body must be a JSON object.")
        try:
            if path == "/api/quote":
                return self.send_json(200, store.quote(body, commit=False))
            if path == "/api/bookings":
                return self.send_json(201, store.quote(body, commit=True))
            m = re.fullmatch(r"/api/bookings/([^/]+)/cancel", path)
            if m:
                return self.send_json(200, store.cancel(m.group(1)))
            # ---- test hooks (for testers only; a real release would switch these off) ----
            if path == "/api/_test/reset":
                store.reset()
                return self.send_json(200, {"status": "reset", "now": store.now().isoformat(timespec="seconds")})
            if path == "/api/_test/clock":
                try:
                    dt = datetime.fromisoformat(str(body.get("now")))
                except ValueError:
                    return self.error(400, "INVALID_DATE", "Send {\"now\": \"YYYY-MM-DDTHH:MM:SS\"}.")
                store.set_now(dt.replace(tzinfo=None))
                return self.send_json(200, {"now": store.now().isoformat(timespec="seconds")})
            if path == "/api/_test/operator-cancel":
                t = store.trip(str(body.get("trip_id")))
                if t is None:
                    return self.error(404, "TRIP_NOT_FOUND", "No such trip.")
                store.state["operator_cancelled"].add(t["trip_id"])
                return self.send_json(200, {"trip_id": t["trip_id"], "operator_cancelled": True})
            return self.error(404, "NOT_FOUND", "Unknown API path.")
        except LookupError as e:
            code = str(e.args[0]) if e.args else "NOT_FOUND"
            return self.error(404, code, "Not found.")
        except rules.RuleError as e:
            return self.rule_error(e)


def make_server(port=8000, host="127.0.0.1"):
    return ThreadingHTTPServer((host, port), Handler)


def start_in_thread(port=0):
    """Start the app on a free port in a background thread (used by tests/conftest.py)."""
    srv = make_server(port)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="SeatBook 1.0 (Aavaram Travels) – app under test")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args(argv)
    srv = make_server(a.port)
    print(f"SeatBook {store.APP_VERSION} running at http://127.0.0.1:{a.port}  (press Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")
