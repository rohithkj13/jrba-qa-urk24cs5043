"""Two example tests from the starter pack. Keep them, and add your own test files next to this one."""
import pytest
import requests


@pytest.mark.api
def test_health_says_ok(base_url):
    r = requests.get(base_url + "/api/health", timeout=5)
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["version"] == "1.0.0"


@pytest.mark.ui
def test_home_page_shows_search_form(page):
    page.goto("/")
    assert page.title() == "SeatBook – Aavaram Travels"
    assert page.get_by_test_id("search-btn").is_visible()
