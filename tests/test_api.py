
import pytest
import requests

# AI-assisted API tests for SeatBook 1.0
# Endpoints and expected behaviour derived from server.py and store.py.

TRIP_ID = "MDU-MAS-20261220"


def valid_booking():
    return {
        "trip_id": TRIP_ID,
        "phone": "9123456789",
        "email": "rohith@example.com",
        "passengers": [
            {"name": "Rohith Kumar", "age": 21, "seat": 3}
        ],
        "promo": None,
        "flexi": False
    }


@pytest.mark.api
def test_health_api(base_url):
    r = requests.get(base_url + "/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


@pytest.mark.api
def test_valid_trip_search(base_url):
    r = requests.get(
        base_url + "/api/trips",
        params={
            "from": "Madurai",
            "to": "Chennai",
            "date": "2026-12-20"
        }
    )
    assert r.status_code == 200
    assert len(r.json()["trips"]) >= 1


@pytest.mark.api
def test_missing_trip_search_field(base_url):
    r = requests.get(
        base_url + "/api/trips",
        params={"from": "Madurai"}
    )
    assert r.status_code == 400
    assert r.json()["error"] == "MISSING_FIELD"


@pytest.mark.api
def test_invalid_trip_date_format(base_url):
    r = requests.get(
        base_url + "/api/trips",
        params={
            "from": "Madurai",
            "to": "Chennai",
            "date": "20-12-2026"
        }
    )
    assert r.status_code == 400
    assert r.json()["error"] == "INVALID_DATE"


@pytest.mark.api
def test_past_trip_date(base_url):
    r = requests.get(
        base_url + "/api/trips",
        params={
            "from": "Madurai",
            "to": "Chennai",
            "date": "2026-12-14"
        }
    )
    assert r.status_code == 400
    assert r.json()["error"] == "DATE_OUT_OF_RANGE"


@pytest.mark.api
def test_seat_availability(base_url):
    r = requests.get(
        base_url + f"/api/trips/{TRIP_ID}/seats"
    )
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 40
    assert 1 in data["taken"]
    assert 2 in data["taken"]


@pytest.mark.api
def test_unknown_trip_seats(base_url):
    r = requests.get(
        base_url + "/api/trips/AAA-BBB-20261220/seats"
    )
    assert r.status_code == 404
    assert r.json()["error"] == "TRIP_NOT_FOUND"


@pytest.mark.api
def test_valid_booking_quote(base_url):
    r = requests.post(
        base_url + "/api/quote",
        json=valid_booking()
    )
    assert r.status_code == 200
    data = r.json()
    assert data["subtotal"] == 880
    assert data["gst"] == 44
    assert data["total"] == 924


@pytest.mark.api
def test_invalid_phone_booking_quote(base_url):
    body = valid_booking()
    body["phone"] = "12345"

    r = requests.post(
        base_url + "/api/quote",
        json=body
    )
    assert r.status_code == 400
    assert r.json()["error"] == "INVALID_PHONE"


@pytest.mark.api
def test_successful_booking(base_url):
    body = valid_booking()
    body["passengers"][0]["seat"] = 4

    r = requests.post(
        base_url + "/api/bookings",
        json=body
    )

    assert r.status_code == 201
    data = r.json()
    assert data["status"] == "CONFIRMED"
    assert data["pnr"].startswith("AV")


@pytest.mark.api
def test_get_existing_booking(base_url):
    r = requests.get(
        base_url + "/api/bookings/AV100001"
    )
    assert r.status_code == 200
    assert r.json()["pnr"] == "AV100001"


@pytest.mark.api
def test_cancel_existing_booking(base_url):
    r = requests.post(
        base_url + "/api/bookings/AV100001/cancel",
        json={}
    )
    assert r.status_code == 200
    assert r.json()["status"] == "CANCELLED"


@pytest.mark.api
def test_unknown_api_endpoint(base_url):
    r = requests.get(
        base_url + "/api/unknown"
    )
    assert r.status_code == 404
    assert r.json()["error"] == "NOT_FOUND"


@pytest.mark.api
def test_invalid_json_request(base_url):
    r = requests.post(
        base_url + "/api/quote",
        data="{invalid json",
        headers={"Content-Type": "application/json"}
    )
    assert r.status_code == 400
    assert r.json()["error"] == "INVALID_JSON"


@pytest.mark.api
def test_total_format(base_url):
    body = valid_booking()

    r = requests.post(
        base_url + "/api/quote",
        json=body
    )

    assert r.status_code == 200
    data = r.json()
    assert isinstance(data["total"], (int, float))
    assert data["total"] == 924

@pytest.mark.api
def test_booking_rejects_empty_passengers(base_url):
    body = valid_booking()
    body["passengers"] = []

    r = requests.post(
        base_url + "/api/bookings",
        json=body
    )

    assert r.status_code == 400
    assert r.json()["error"] == "INVALID_PASSENGER_COUNT"
