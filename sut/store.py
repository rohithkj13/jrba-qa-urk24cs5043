"""SeatBook 1.0 – in-memory data: routes, trips, bookings and the test clock."""
import threading
from datetime import date, datetime, timedelta

from . import rules

APP_VERSION = "1.0.0"
DEFAULT_NOW = datetime(2026, 12, 15, 9, 0, 0)  # the test clock starts at 15 Dec 2026, 09:00 IST
RESERVED_SEATS = (1, 2)  # always kept for the operator

# code, from, to, departs, duration (hours), base fare
ROUTES = [
    ("MDU-MAS", "Madurai", "Chennai", "21:30", 8.0, 880),
    ("MAS-MDU", "Chennai", "Madurai", "22:00", 8.0, 880),
    ("MDU-CBE", "Madurai", "Coimbatore", "07:00", 5.0, 520),
    ("CBE-MDU", "Coimbatore", "Madurai", "15:00", 5.0, 520),
    ("TEN-MAS", "Tirunelveli", "Chennai", "20:00", 9.5, 1040),
    ("MDU-BLR", "Madurai", "Bengaluru", "21:00", 9.0, 1200),
]
CODES = {"madurai": "MDU", "chennai": "MAS", "coimbatore": "CBE", "tirunelveli": "TEN", "bengaluru": "BLR"}

_lock = threading.RLock()
state = {}


def reset():
    with _lock:
        state.clear()
        state["now"] = DEFAULT_NOW
        state["bookings"] = {}
        state["next_pnr"] = 100001
        state["operator_cancelled"] = set()
        # One existing booking so that "My booking" and FIRST50 can be tried at once.
        _save_booking("MDU-MAS-20261220", "9876543210", "meena@example.com",
                      [{"name": "Meena Raghavan", "age": 34, "seat": 9},
                       {"name": "Ravi Raghavan", "age": 36, "seat": 10}], None, False)


def now():
    return state["now"]


def today():
    return state["now"].date()


def set_now(dt):
    with _lock:
        state["now"] = dt


def route(code):
    for r in ROUTES:
        if r[0] == code:
            return r
    return None


def trip(trip_id):
    """trip_id looks like MDU-MAS-20261220. Returns a dict or None."""
    try:
        code, ymd = trip_id[:7], trip_id[8:]
        d = datetime.strptime(ymd, "%Y%m%d").date()
    except (ValueError, TypeError):
        return None
    r = route(code)
    if r is None or trip_id[7:8] != "-":
        return None
    hh, mm = map(int, r[3].split(":"))
    dep = datetime(d.year, d.month, d.day, hh, mm)
    arr = dep + timedelta(hours=r[4])
    return {"trip_id": trip_id, "route": code, "from": r[1], "to": r[2], "date": d.isoformat(),
            "departure": dep.isoformat(timespec="minutes"), "arrival": arr.isoformat(timespec="minutes"),
            "fare": r[5], "operator_cancelled": trip_id in state["operator_cancelled"],
            "_dep": dep, "_date": d}


def public_trip(t):
    out = {k: v for k, v in t.items() if not k.startswith("_")}
    out["seats_free"] = 40 - len(taken_seats(t["trip_id"]))
    return out


def taken_seats(trip_id):
    seats = set(RESERVED_SEATS)
    for b in state["bookings"].values():
        if b["trip_id"] == trip_id and b["status"] == "CONFIRMED":
            seats.update(p["seat"] for p in b["passengers"])
    return seats


def search(frm, to, d):
    a, b = CODES.get(str(frm).strip().lower()), CODES.get(str(to).strip().lower())
    if not a or not b:
        return []
    t = trip(f"{a}-{b}-{d.strftime('%Y%m%d')}")
    return [public_trip(t)] if t else []


def has_booking(phone):
    return any(b["phone"] == phone for b in state["bookings"].values())


def _save_booking(trip_id, phone, email, passengers, promo, flexi):
    t = trip(trip_id)
    first = not has_booking(phone)
    p = rules.price(t["fare"], [x["age"] for x in passengers], promo, flexi, first)
    pnr = f"AV{state['next_pnr']}"
    state["next_pnr"] += 1
    b = {"pnr": pnr, "status": "CONFIRMED", "trip_id": trip_id, "phone": phone, "email": email or None,
         "passengers": [{"name": x["name"].strip(), "age": x["age"], "seat": x["seat"],
                         "category": rules.fare_category(x["age"]), "fare": f}
                        for x, f in zip(passengers, p["lines"])],
         "promo": (str(promo).strip().upper() or None) if promo else None, "flexi": bool(flexi),
         "price": {k: v for k, v in p.items() if k != "lines"}, "refund": None, "refund_percent": None,
         "booked_at": now().isoformat(timespec="seconds")}
    state["bookings"][pnr] = b
    return b


def check_seats_free(trip_id, passengers):
    taken = taken_seats(trip_id)
    wanted = [p["seat"] for p in passengers]
    clash = [s for s in wanted[:1] if s in taken]
    if clash:
        raise rules.RuleError("SEAT_TAKEN", f"Seat {clash[0]} is already booked.")


def quote(body, commit=False):
    """Validate a quote/booking request and return the price (and the booking when commit=True)."""
    with _lock:
        t = trip(body.get("trip_id") or "")
        if t is None:
            raise LookupError("TRIP_NOT_FOUND")
        rules.check_travel_date(t["_date"], today())
        if t["operator_cancelled"]:
            raise rules.RuleError("TRIP_CANCELLED", "This trip has been cancelled by the operator.")
        if t["_dep"] <= now():
            raise rules.RuleError("TRIP_DEPARTED", "This bus has already left.")
        passengers = body.get("passengers")
        rules.validate_passengers(passengers)
        phone = body.get("phone")
        rules.validate_phone(phone)
        rules.validate_email(body.get("email"))
        check_seats_free(t["trip_id"], passengers)
        promo, flexi = body.get("promo"), bool(body.get("flexi", False))
        if not commit:
            p = rules.price(t["fare"], [x["age"] for x in passengers], promo, flexi, not has_booking(phone))
            return {"trip_id": t["trip_id"], **p}
        return _save_booking(t["trip_id"], phone, body.get("email"), passengers, promo, flexi)


def get_booking(pnr):
    return state["bookings"].get(pnr)


def cancel(pnr):
    with _lock:
        b = state["bookings"].get(pnr)
        if b is None:
            raise LookupError("BOOKING_NOT_FOUND")
        if b["status"] == "CANCELLED":
            raise rules.RuleError("ALREADY_CANCELLED", "This booking is already cancelled.")
        t = trip(b["trip_id"])
        hours = rules.hours_between(now(), t["_dep"])
        if hours <= 0:
            raise rules.RuleError("TRIP_DEPARTED", "This bus has already left - it can no longer be cancelled.")
        pct = rules.refund_percent(hours, b["flexi"], t["operator_cancelled"])
        b["refund"] = rules.refund_amount(b["price"], hours, b["flexi"], t["operator_cancelled"])
        b["refund_percent"] = pct
        b["status"] = "CANCELLED"
        b["cancelled_at"] = now().isoformat(timespec="seconds")
        return b


reset()
