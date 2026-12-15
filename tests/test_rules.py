
import pytest
from datetime import date, timedelta, datetime

from sut.rules import (
    RuleError,
    round_half_up,
    fare_category,
    seat_fare,
    validate_name,
    validate_age,
    validate_phone,
    validate_email,
    validate_passengers,
    check_travel_date,
    promo_discount,
    price,
    refund_percent,
    refund_amount,
    hours_between,
)

pytestmark = pytest.mark.unit


def test_round_half_up_normal():
    assert round_half_up(125) == 1


def test_round_half_up_half():
    assert round_half_up(250) == 3


def test_round_half_up_zero():
    assert round_half_up(0) == 0


@pytest.mark.parametrize(
    "age, expected",
    [
        (5, "child"),
        (11, "child"),
        (12, "adult"),
        (30, "adult"),
        (59, "adult"),
        (60, "adult"),
        (61, "senior"),
        (99, "senior"),
    ],
)
def test_fare_category(age, expected):
    assert fare_category(age) == expected


@pytest.mark.parametrize(
    "age, expected",
    [
        (5, 50),
        (11, 50),
        (12, 100),
        (30, 100),
        (60, 100),
        (61, 75),
    ],
)
def test_seat_fare(age, expected):
    assert seat_fare(100, age) == expected


def test_validate_name_valid():
    validate_name("Rohith Kumar")


@pytest.mark.parametrize("name", ["", "A", "12345", "Rohith@"])
def test_validate_name_invalid(name):
    with pytest.raises(RuleError) as exc:
        validate_name(name)
    assert exc.value.code == "INVALID_NAME"


def test_validate_age_valid():
    validate_age(21)


@pytest.mark.parametrize("age", [4, 100, True, 21.5, "21"])
def test_validate_age_invalid(age):
    with pytest.raises(RuleError) as exc:
        validate_age(age)
    assert exc.value.code == "INVALID_AGE"


def test_validate_phone_valid():
    validate_phone("9123456789")


@pytest.mark.parametrize(
    "phone",
    ["1234567890", "91234", "abcdefghij", ""],
)
def test_validate_phone_invalid(phone):
    with pytest.raises(RuleError) as exc:
        validate_phone(phone)
    assert exc.value.code == "INVALID_PHONE"


def test_validate_email_valid():
    validate_email("rohith@example.com")


def test_validate_email_optional():
    validate_email(None)
    validate_email("")


@pytest.mark.parametrize(
    "email",
    ["wrong", "abc@", "a b@example.com"],
)
def test_validate_email_invalid(email):
    with pytest.raises(RuleError) as exc:
        validate_email(email)
    assert exc.value.code == "INVALID_EMAIL"


def test_validate_passengers_valid():
    validate_passengers([
        {"name": "Rohith Kumar", "age": 21, "seat": 3}
    ])


@pytest.mark.parametrize(
    "passengers",
    [[], None, "invalid", [1]],
)
def test_validate_passengers_invalid(passengers):
    with pytest.raises(RuleError):
        validate_passengers(passengers)


def test_duplicate_passenger_seat_invalid():
    passengers = [
        {"name": "Rohith Kumar", "age": 21, "seat": 3},
        {"name": "Arun Kumar", "age": 22, "seat": 3},
    ]

    with pytest.raises(RuleError) as exc:
        validate_passengers(passengers)

    assert exc.value.code == "INVALID_SEAT"


def test_check_travel_date_today():
    today = date(2026, 12, 14)
    check_travel_date(today, today)


def test_check_travel_date_past_invalid():
    today = date(2026, 12, 14)

    with pytest.raises(RuleError) as exc:
        check_travel_date(today - timedelta(days=1), today)

    assert exc.value.code == "DATE_OUT_OF_RANGE"


def test_check_travel_date_day_30_boundary():
    today = date(2026, 12, 14)

    with pytest.raises(RuleError) as exc:
        check_travel_date(today + timedelta(days=30), today)

    assert exc.value.code == "DATE_OUT_OF_RANGE"


def test_promo_aavaram10():
    assert promo_discount("AAVARAM10", 1000, True) == 100


def test_promo_first50_valid():
    assert promo_discount("FIRST50", 500, True) == 50


def test_promo_first50_invalid():
    with pytest.raises(RuleError) as exc:
        promo_discount("FIRST50", 400, True)

    assert exc.value.code == "PROMO_NOT_APPLICABLE"


def test_invalid_promo():
    with pytest.raises(RuleError) as exc:
        promo_discount("UNKNOWN", 1000, True)

    assert exc.value.code == "INVALID_PROMO"


def test_price_breakdown():
    result = price(100, [21], flexi=True)

    assert result["subtotal"] == 100
    assert result["gst"] == 5
    assert result["flexi_fee"] == 99
    assert result["total"] == 204


@pytest.mark.parametrize(
    "hours, expected",
    [
        (48, 90),
        (24, 75),
        (6, 50),
        (5, 0),
    ],
)
def test_refund_percent(hours, expected):
    assert refund_percent(hours, False, False) == expected


def test_flexi_refund_percent():
    assert refund_percent(5, True, False) == 100


def test_operator_cancel_refund_percent():
    assert refund_percent(5, False, True) == 100


def test_refund_amount_operator_cancel():
    booking_price = {
        "taxable": 100,
        "gst": 5,
        "total": 204,
    }

    assert refund_amount(booking_price, 5, False, True) == 204


def test_hours_between():
    now = date(2026, 12, 14)
    departure = date(2026, 12, 15)

    assert hours_between(
        datetime.combine(now, datetime.min.time()),
        datetime.combine(departure, datetime.min.time()),
    ) == 24
