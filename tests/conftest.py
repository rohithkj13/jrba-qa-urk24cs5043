"""Shared pytest set-up for testing SeatBook 1.0 – given in the starter pack. Do not change this file.

* base_url  – starts the app on a free port once per test run and gives its address,
              e.g. "http://127.0.0.1:53817". Playwright's page.goto("/") uses it too.
* every test starts from the same known data: the app is reset and its clock is set to
  15 Dec 2026 09:00 before each test (autouse fixture below).
* set_clock(base_url, "2026-12-18T15:30:00") moves the app's clock (for refund tests).
"""
import os
import sys

import pytest
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sut.server import start_in_thread  # noqa: E402


@pytest.fixture(scope="session")
def base_url():
    srv, url = start_in_thread(0)
    yield url
    srv.shutdown()


@pytest.fixture(autouse=True)
def fresh_app(base_url):
    requests.post(base_url + "/api/_test/reset", timeout=5)
    yield


def set_clock(base_url, iso_text):
    r = requests.post(base_url + "/api/_test/clock", json={"now": iso_text}, timeout=5)
    assert r.status_code == 200, r.text
