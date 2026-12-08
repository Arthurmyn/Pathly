"""Expiry dates, page fingerprints and the fetcher's address checks (DIP-31). No database."""

import urllib.error
from datetime import date, timedelta

import pytest

from app.domain.freshness import (
    admission_cycle_end,
    deadline_valid_until,
    is_expired,
    requirement_valid_until,
    snapshot_hash,
)
from app.jobs import fetch
from app.jobs.fetch import FetchError, check_url, fetch_page

PUBLIC = "93.184.216.34"


@pytest.mark.parametrize(
    "day, end",
    [
        (date(2027, 1, 15), date(2027, 8, 31)),
        (date(2026, 10, 1), date(2027, 8, 31)),
        (date(2027, 8, 31), date(2027, 8, 31)),
        (date(2027, 9, 1), date(2028, 8, 31)),
    ],
)
def test_admission_cycle_ends_on_31_august(day, end):
    assert admission_cycle_end(day) == end


def test_a_requirement_is_valid_for_180_days_by_default():
    assert requirement_valid_until(date(2026, 12, 10), None) == date(2026, 12, 10) + timedelta(180)
    assert requirement_valid_until(date(2026, 12, 10), date(2027, 1, 1)) == date(2027, 1, 1)
    assert requirement_valid_until(None, None) is None


def test_a_deadline_is_valid_until_the_end_of_its_cycle_by_default():
    assert deadline_valid_until(date(2027, 1, 15), None) == date(2027, 8, 31)
    assert deadline_valid_until(date(2027, 1, 15), date(2027, 2, 1)) == date(2027, 2, 1)
    assert deadline_valid_until(None, None) is None


def test_the_last_valid_day_is_still_valid():
    last = date(2027, 6, 8)
    assert not is_expired(last, last)
    assert is_expired(last, last + timedelta(days=1))
    assert not is_expired(None, date(2100, 1, 1))


def test_the_fingerprint_ignores_markup_scripts_and_whitespace():
    page = b"<html><body><h1>Admission</h1><p>IELTS 6.5</p></body></html>"
    same = (
        b"<html>\n<head><script>var t = 1765000000;</script><style>p{}</style></head>"
        b"<body class='new'>  <h1>Admission</h1>\n<!-- build 42 --><div>IELTS   6.5</div></body>"
        b"</html>"
    )
    assert snapshot_hash(page) == snapshot_hash(same)
    assert len(snapshot_hash(page)) == 64


def test_the_fingerprint_changes_with_the_text():
    assert snapshot_hash(b"<p>IELTS 6.5</p>") != snapshot_hash(b"<p>IELTS 7.0</p>")
    assert snapshot_hash(b"<p>Fee &amp; dates</p>") == snapshot_hash(b"<p>Fee & dates</p>")


def _resolver(*addresses):
    return lambda host: list(addresses)


@pytest.mark.parametrize(
    "url", ["ftp://example.edu/a", "file:///etc/passwd", "https:///no-host", "example.edu"]
)
def test_only_http_urls_with_a_host_are_fetched(url):
    with pytest.raises(FetchError, match="http"):
        check_url(url, _resolver(PUBLIC))


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.5",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",
        "0.0.0.0",
        "::1",
        "fd00::1",
        "::ffff:127.0.0.1",
        "224.0.0.1",
    ],
)
def test_non_public_addresses_are_refused(address):
    with pytest.raises(FetchError, match="non-public"):
        check_url("https://example.edu/page", _resolver(PUBLIC, address))


def test_a_public_address_is_accepted():
    check_url("https://example.edu/page", _resolver(PUBLIC, "2606:2800:220:1::1"))


def test_an_unresolvable_host_is_refused():
    def fail(host):
        raise OSError("no such host")

    with pytest.raises(FetchError, match="resolved"):
        check_url("https://missing.example/page", fail)


def test_a_redirect_to_a_private_address_is_refused(monkeypatch):
    hosts = {"example.edu": [PUBLIC], "internal.example": ["10.0.0.5"]}
    opened = []

    def fake_open(request, timeout):
        opened.append(request.full_url)
        raise urllib.error.HTTPError(
            request.full_url, 302, "Found", {"Location": "http://internal.example/admin"}, None
        )

    monkeypatch.setattr(fetch._OPENER, "open", fake_open)
    with pytest.raises(FetchError, match="non-public"):
        fetch_page("https://example.edu/page", resolve=lambda host: hosts[host])
    assert opened == ["https://example.edu/page"]
