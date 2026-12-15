
"""SeatBook 1.0 – web server (Python standard library only).

Run:
    python -m sut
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


STATIC = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "static"
)

CONFLICT = {
    "SEAT_TAKEN",
    "ALREADY_CANCELLED",
    "TRIP_CANCELLED"
}


class Handler(BaseHTTPRequestHandler):

    server_version = "SeatBook/" + store.APP_VERSION

    def log_message(self, fmt, *args):
        if os.environ.get("SEATBOOK_LOG"):
            super().log_message(fmt, *args)

    # --------------------------------------------------
    # RESPONSE HELPERS
    # --------------------------------------------------

    def send_json(self, status, obj):
        data = json.dumps(obj).encode("utf-8")

        self.send_response(status)
        self.send_header(
            "Content-Type",
            "application/json; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

        self.wfile.write(data)

    def error(self, status, code, message):
        self.send_json(
            status,
            {
                "error": code,
                "message": message
            }
        )

    def rule_error(self, error):
        status = 409 if error.code in CONFLICT else 400

        self.error(
            status,
            error.code,
            error.message
        )

    # --------------------------------------------------
    # JSON REQUEST VALIDATION
    # --------------------------------------------------

    def read_json(self):
        content_length = self.headers.get("Content-Length", "0")

        try:
            length = int(content_length)
        except (TypeError, ValueError):
            raise ValueError("Invalid Content-Length")

        if length < 0:
            raise ValueError("Invalid Content-Length")

        if length > 1024 * 1024:
            raise ValueError("Request body too large")

        if length == 0:
            return {}

        raw = self.rfile.read(length)

        if len(raw) != length:
            raise ValueError("Incomplete request body")

        body = json.loads(raw.decode("utf-8"))

        if not isinstance(body, dict):
            raise ValueError("Request body must be a JSON object")

        return body

    # --------------------------------------------------
    # SAFE REQUEST HANDLING
    # --------------------------------------------------

    def do_GET(self):
        self._safe(self._get)

    def do_POST(self):
        self._safe(self._post)

    def _safe(self, function):
        try:
            function()

        except rules.RuleError as error:
            self.rule_error(error)

        except (BrokenPipeError, ConnectionResetError):
            # Client disconnected before receiving the response.
            pass

        except Exception:
            # Do not expose internal server details to clients.
            try:
                self.error(
                    500,
                    "INTERNAL_ERROR",
                    "Unexpected error."
                )
            except (BrokenPipeError, ConnectionResetError):
                pass

    # --------------------------------------------------
    # GET ROUTES
    # --------------------------------------------------

    def _get(self):
        url = urlparse(self.path)
        path = url.path

        try:

            # Health check
            if path == "/api/health":
                return self.send_json(
                    200,
                    {
                        "status": "ok",
                        "app": "SeatBook",
                        "version": store.APP_VERSION,
                        "now": store.now().isoformat(
                            timespec="seconds"
                        )
                    }
                )

            # Search trips
            if path == "/api/trips":

                query = {
                    key: value[0]
                    for key, value in parse_qs(
                        url.query
                    ).items()
                }

                for key in ("from", "to", "date"):
                    if not query.get(key, "").strip():
                        return self.error(
                            400,
                            "MISSING_FIELD",
                            f"'{key}' is required."
                        )

                try:
                    travel_date = date.fromisoformat(
                        query["date"].strip()
                    )

                except ValueError:
                    return self.error(
                        400,
                        "INVALID_DATE",
                        "Use the date format YYYY-MM-DD."
                    )

                rules.check_travel_date(
                    travel_date,
                    store.today()
                )

                trips = store.search(
                    query["from"],
                    query["to"],
                    travel_date
                )

                return self.send_json(
                    200,
                    {"trips": trips}
                )

            # Seat availability
            match = re.fullmatch(
                r"/api/trips/([A-Z]{3}-[A-Z]{3}-\d{8})/seats",
                path
            )

            if match:
                trip_id = match.group(1)
                trip = store.trip(trip_id)

                if trip is None:
                    return self.error(
                        404,
                        "TRIP_NOT_FOUND",
                        "No such trip."
                    )

                return self.send_json(
                    200,
                    {
                        "trip_id": trip_id,
                        "total": 40,
                        "taken": sorted(
                            store.taken_seats(trip_id)
                        )
                    }
                )

            # Get booking by PNR
            match = re.fullmatch(
                r"/api/bookings/([^/]+)",
                path
            )

            if match:
                booking = store.get_booking(
                    match.group(1)
                )

                if booking is None:
                    return self.error(
                        404,
                        "NOT_FOUND",
                        "Booking not found."
                    )

                return self.send_json(
                    200,
                    booking
                )

            # Unknown API route
            if path.startswith("/api/"):
                return self.error(
                    404,
                    "NOT_FOUND",
                    "Unknown API path."
                )

            # Serve frontend files
            return self.serve_static(path)

        except rules.RuleError as error:
            return self.rule_error(error)

    # --------------------------------------------------
    # STATIC FILE HANDLING
    # --------------------------------------------------

    def serve_static(self, path):

        if path in ("", "/"):
            path = "/index.html"

        full_path = os.path.realpath(
            os.path.join(
                STATIC,
                path.lstrip("/")
            )
        )

        static_root = os.path.realpath(STATIC)

        # Prevent access outside the static directory.
        try:
            if os.path.commonpath(
                [static_root, full_path]
            ) != static_root:
                raise ValueError("Invalid static path")

        except ValueError:
            self.send_response(404)
            self.end_headers()
            return

        if not os.path.isfile(full_path):
            self.send_response(404)
            self.send_header(
                "Content-Type",
                "text/plain; charset=utf-8"
            )
            self.end_headers()
            self.wfile.write(b"Not found")
            return

        with open(full_path, "rb") as file:
            data = file.read()

        content_type = (
            mimetypes.guess_type(full_path)[0]
            or "application/octet-stream"
        )

        if (
            content_type.startswith("text/")
            or content_type.endswith("javascript")
        ):
            content_type += "; charset=utf-8"

        self.send_response(200)
        self.send_header(
            "Content-Type",
            content_type
        )
        self.send_header(
            "Content-Length",
            str(len(data))
        )
        self.send_header(
            "Cache-Control",
            "no-store"
        )
        self.end_headers()

        self.wfile.write(data)

    # --------------------------------------------------
    # POST ROUTES
    # --------------------------------------------------

    def _post(self):

        path = urlparse(self.path).path

        # Read and validate JSON body.
        try:
            body = self.read_json()

        except (
            ValueError,
            UnicodeDecodeError,
            json.JSONDecodeError
        ):
            return self.error(
                400,
                "INVALID_JSON",
                "The request body must be a valid JSON object."
            )

        try:

            # Booking quote
            if path == "/api/quote":
                result = store.quote(
                    body,
                    commit=False
                )

                return self.send_json(
                    200,
                    result
                )

            # Create booking
            if path == "/api/bookings":
                result = store.quote(
                    body,
                    commit=True
                )

                return self.send_json(
                    201,
                    result
                )

            # Cancel booking
            match = re.fullmatch(
                r"/api/bookings/([^/]+)/cancel",
                path
            )

            if match:
                result = store.cancel(
                    match.group(1)
                )

                return self.send_json(
                    200,
                    result
                )

            # ------------------------------------------
            # TEST ENDPOINTS
            # ------------------------------------------

            if path == "/api/_test/reset":
                store.reset()

                return self.send_json(
                    200,
                    {
                        "status": "reset",
                        "now": store.now().isoformat(
                            timespec="seconds"
                        )
                    }
                )

            if path == "/api/_test/clock":

                try:
                    dt = datetime.fromisoformat(
                        str(body.get("now"))
                    )

                except ValueError:
                    return self.error(
                        400,
                        "INVALID_DATE",
                        'Send {"now": "YYYY-MM-DDTHH:MM:SS"}.'
                    )

                store.set_now(
                    dt.replace(tzinfo=None)
                )

                return self.send_json(
                    200,
                    {
                        "now": store.now().isoformat(
                            timespec="seconds"
                        )
                    }
                )

            if path == "/api/_test/operator-cancel":

                trip_id = str(
                    body.get("trip_id", "")
                )

                trip = store.trip(trip_id)

                if trip is None:
                    return self.error(
                        404,
                        "TRIP_NOT_FOUND",
                        "No such trip."
                    )

                store.state["operator_cancelled"].add(
                    trip["trip_id"]
                )

                return self.send_json(
                    200,
                    {
                        "trip_id": trip["trip_id"],
                        "operator_cancelled": True
                    }
                )

            # Unknown POST route
            return self.error(
                404,
                "NOT_FOUND",
                "Unknown API path."
            )

        except LookupError as error:

            code = (
                str(error.args[0])
                if error.args
                else "NOT_FOUND"
            )

            return self.error(
                404,
                code,
                "Not found."
            )

        except rules.RuleError as error:
            return self.rule_error(error)


# ------------------------------------------------------
# SERVER STARTUP
# ------------------------------------------------------

def make_server(port=8000, host="127.0.0.1"):
    return ThreadingHTTPServer(
        (host, port),
        Handler
    )


def start_in_thread(port=0):
    """Start the application in a background thread."""

    server = make_server(port)

    threading.Thread(
        target=server.serve_forever,
        daemon=True
    ).start()

    return (
        server,
        f"http://127.0.0.1:{server.server_address[1]}"
    )


def main(argv=None):

    import argparse

    parser = argparse.ArgumentParser(
        description=(
            "SeatBook 1.0 (Aavaram Travels) – app under test"
        )
    )

    parser.add_argument(
        "--port",
        type=int,
        default=8000
    )

    args = parser.parse_args(argv)

    server = make_server(args.port)

    print(
        f"SeatBook {store.APP_VERSION} running at "
        f"http://127.0.0.1:{args.port} "
        "(press Ctrl+C to stop)"
    )

    try:
        server.serve_forever()

    except KeyboardInterrupt:
        print("Stopped.")

    finally:
        server.server_close()
