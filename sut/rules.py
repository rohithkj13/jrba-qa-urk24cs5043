"""SeatBook 1.0 – business rules (fares, promo codes, GST, validation, refunds).

Aavaram Travels (fictional). See docs/SRS_v1.0.md for the requirements.
"""
import re
from datetime import date, datetime, timedelta

GST_PERCENT = 5
FLEXI_FEE = 99
MAX_PASSENGERS = 6
BOOKING_WINDOW_DAYS = 30
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .]{0,38}[A-Za-z.]$")
PHONE_RE = re.compile(r"^[5-9]\d{9}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


class RuleError(Exception):
    """A request that breaks a business rule. code is the API error code."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def round_half_up(numerator, denominator=100):
    """Integer division rounded to the nearest whole number, .5 going up (inputs are >= 0)."""
    return (numerator * 2 + denominator) // (denominator * 2)


def fare_category(age):
    """R5: 'child' for 5-11, 'adult' for 12-59, 'senior' for 60-99."""
    if age < 12:
        return "child"
    if age > 60:
        return "senior"
    return "adult"


def seat_fare(base_fare, age):
    """R5: child pays 50 %, adult 100 %, senior 75 % of the base fare (whole rupees)."""
    cat = fare_category(age)
    if cat == "child":
        return base_fare * 50 // 100
    if cat == "senior":
        return base_fare * 75 // 100
    return base_fare


def validate_name(name):
    if not isinstance(name, str) or not NAME_RE.match(name.strip()) or len(name.strip()) < 2:
        raise RuleError("INVALID_NAME", "Name must be 2-40 characters: letters, spaces and dots only.")


def validate_age(age):
    if isinstance(age, bool) or not isinstance(age, int):
        raise RuleError("INVALID_AGE", "Age must be a whole number.")
    if age < 5:
        raise RuleError("INVALID_AGE", "Children under 5 travel free on a parent's lap - do not book a seat for them.")
    if age > 99:
        raise RuleError("INVALID_AGE", "Age must be between 5 and 99.")


def validate_phone(phone):
    if not isinstance(phone, str) or not PHONE_RE.match(phone):
        raise RuleError("INVALID_PHONE", "Phone must be a 10-digit Indian mobile number starting with 6, 7, 8 or 9.")


def validate_email(email):
    if email in (None, ""):
        return
    if not isinstance(email, str) or not EMAIL_RE.match(email):
        raise RuleError("INVALID_EMAIL", "Email address is not valid.")


def validate_passengers(passengers):
    if not isinstance(passengers, list) or not 1 <= len(passengers) <= MAX_PASSENGERS:
        raise RuleError("INVALID_PASSENGER_COUNT", "A booking must have 1 to 6 passengers.")
    seats = []
    for p in passengers:
        if not isinstance(p, dict):
            raise RuleError("INVALID_PASSENGER_COUNT", "Each passenger must be an object.")
        validate_name(p.get("name"))
        validate_age(p.get("age"))
        seat = p.get("seat")
        if isinstance(seat, bool) or not isinstance(seat, int) or not 1 <= seat <= 40:
            raise RuleError("INVALID_SEAT", "Seat must be a number from 1 to 40.")
        seats.append(seat)
    if len(set(seats)) != len(seats):
        raise RuleError("INVALID_SEAT", "The same seat appears twice in this booking.")


def check_travel_date(travel_date, today):
    """R1: a trip can be searched and booked from today up to today + 30 days (both included)."""
    if travel_date < today or travel_date >= today + timedelta(days=BOOKING_WINDOW_DAYS):
        raise RuleError("DATE_OUT_OF_RANGE", "Travel date must be from today up to 30 days ahead.")


def promo_discount(code, subtotal, first_booking):
    """R6: returns the discount in whole rupees (0 when no code is given)."""
    if code is None:
        return 0
    code = str(code).strip()
    if code == "":
        return 0
    if code == "AAVARAM10":
        return subtotal * 10 // 100
    if code == "FIRST50":
        if subtotal >= 500 and first_booking:
            return 50
        raise RuleError("PROMO_NOT_APPLICABLE", "FIRST50 needs a subtotal of at least Rs.500 and must be your first booking.")
    raise RuleError("INVALID_PROMO", "This promo code does not exist.")


def price(base_fare, ages, promo=None, flexi=False, first_booking=True):
    """R5-R7: full price breakdown for one booking."""
    lines = [seat_fare(base_fare, a) for a in ages]
    subtotal = sum(lines)
    discount = promo_discount(promo, subtotal, first_booking)
    taxable = subtotal - discount
    gst = round_half_up(taxable * GST_PERCENT)
    flexi_fee = FLEXI_FEE if flexi else 0
    return {"lines": lines, "subtotal": subtotal, "discount": discount, "taxable": taxable,
            "gst": gst, "flexi_fee": flexi_fee, "total": taxable + gst + flexi_fee}


def refund_percent(hours_before, flexi, operator_cancelled):
    """R10 decision table: percentage of (taxable + GST) refunded on cancellation."""
    if operator_cancelled:
        return 100
    if flexi:
        return 100
    if hours_before >= 48:
        return 90
    if hours_before >= 24:
        return 75
    if hours_before >= 6:
        return 50
    return 0


def refund_amount(booking_price, hours_before, flexi, operator_cancelled):
    """R10: rupees refunded. Operator cancellation refunds the full total incl. the Flexi fee."""
    if operator_cancelled:
        return booking_price["total"]
    pct = refund_percent(hours_before, flexi, operator_cancelled)
    return round_half_up((booking_price["taxable"] + booking_price["gst"]) * pct)


def hours_between(now, departure):
    return (departure - now).total_seconds() / 3600
