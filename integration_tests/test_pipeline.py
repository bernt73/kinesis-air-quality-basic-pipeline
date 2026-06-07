"""End-to-end integration tests for the kinesis-air-quality-basic-pipeline.

These tests run against a *deployed* environment (e.g. in the `deploy.yml`
`integration_test` job, after `terraform apply`). They are configured entirely
through environment variables so no secrets or endpoints are hard-coded:

    CLOUDFRONT_URL   Base URL of the CloudFront distribution, e.g.
                     "https://d111111abcdef8.cloudfront.net" (no trailing slash).
                     The deploy job sets this from `terraform output -raw cloudfront_url`.
    PAGES_ORIGIN     The GitHub Pages origin used for the CORS check, e.g.
                     "https://<username>.github.io". Optional; the CORS test is
                     skipped if it is not set.

If CLOUDFRONT_URL is not set, every test in this module is skipped, so the file
is safe to collect/run locally or in unit-test-only CI.

Run with:  pytest integration_tests/ -v
Requires:  pytest, requests
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone

import pytest
import requests

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #

CLOUDFRONT_URL = os.environ.get("CLOUDFRONT_URL", "").rstrip("/")
PAGES_ORIGIN = os.environ.get("PAGES_ORIGIN", "").rstrip("/")

LATEST_PATH = "/public/latest.json"

# Cities expected in latest.json (keys match the `city_key` / latest.json schema)
EXPECTED_CITIES = {"Tokyo", "Singapore", "London", "NewYork", "SanFrancisco"}

# Fields each parameter entry must carry
REQUIRED_PARAM_FIELDS = {"value", "unit", "measured_at"}

# How long to keep retrying the first successful fetch (CloudFront propagation /
# first Summary Lambda run can lag right after a fresh deploy).
FETCH_TIMEOUT_SECONDS = 120
FETCH_POLL_INTERVAL_SECONDS = 5

# Upper bound on how stale `generated_at` may be (soft freshness check).
MAX_FEED_AGE_SECONDS = 30 * 60  # 30 minutes


# Skip the whole module unless we have a CloudFront URL to test against.
pytestmark = pytest.mark.skipif(
    not CLOUDFRONT_URL,
    reason="CLOUDFRONT_URL not set; skipping deployed-environment integration tests.",
)


# --------------------------------------------------------------------------- #
# Helpers / fixtures
# --------------------------------------------------------------------------- #


def _latest_url() -> str:
    return f"{CLOUDFRONT_URL}{LATEST_PATH}"


def _get_latest_with_retry() -> requests.Response:
    """GET public/latest.json, retrying until it returns 200 or we time out."""
    deadline = time.monotonic() + FETCH_TIMEOUT_SECONDS
    last_status = None
    last_exc = None
    while time.monotonic() < deadline:
        try:
            resp = requests.get(_latest_url(), timeout=15)
            last_status = resp.status_code
            if resp.status_code == 200:
                return resp
        except requests.RequestException as exc:  # network blip during propagation
            last_exc = exc
        time.sleep(FETCH_POLL_INTERVAL_SECONDS)
    pytest.fail(
        f"latest.json never returned 200 within {FETCH_TIMEOUT_SECONDS}s "
        f"(last status={last_status}, last error={last_exc}) at {_latest_url()}"
    )


@pytest.fixture(scope="module")
def latest_response() -> requests.Response:
    return _get_latest_with_retry()


@pytest.fixture(scope="module")
def latest_payload(latest_response: requests.Response) -> dict:
    try:
        return latest_response.json()
    except json.JSONDecodeError as exc:
        pytest.fail(
            f"latest.json body is not valid JSON: {exc}\nBody: {latest_response.text[:500]}"
        )


# --------------------------------------------------------------------------- #
# Tests: CloudFront serves the feed
# --------------------------------------------------------------------------- #


def test_cloudfront_serves_latest_json_200(latest_response: requests.Response):
    """CloudFront returns 200 for public/latest.json."""
    assert latest_response.status_code == 200


def test_latest_json_content_type_is_json(latest_response: requests.Response):
    """Content-Type advertises JSON so the browser parses it correctly."""
    content_type = latest_response.headers.get("Content-Type", "")
    assert "json" in content_type.lower(), f"unexpected Content-Type: {content_type!r}"


def test_latest_json_top_level_schema(latest_payload: dict):
    """latest.json has the documented top-level shape."""
    assert "generated_at" in latest_payload, "missing 'generated_at'"
    assert "cities" in latest_payload, "missing 'cities'"
    assert isinstance(latest_payload["cities"], dict), "'cities' must be an object"


def test_latest_json_contains_all_cities(latest_payload: dict):
    """All five configured cities are present in the feed."""
    cities = set(latest_payload.get("cities", {}).keys())
    missing = EXPECTED_CITIES - cities
    assert (
        not missing
    ), f"latest.json missing cities: {sorted(missing)} (got {sorted(cities)})"


def test_each_city_has_well_formed_parameters(latest_payload: dict):
    """Every city exposes a non-empty parameters map, and each parameter entry
    carries value/unit/measured_at with a numeric value."""
    cities = latest_payload.get("cities", {})
    for city in EXPECTED_CITIES:
        city_obj = cities.get(city)
        assert city_obj is not None, f"city {city} absent"
        params = city_obj.get("parameters")
        assert isinstance(params, dict) and params, f"{city} has no parameters"
        for pname, pdata in params.items():
            missing = REQUIRED_PARAM_FIELDS - set(pdata.keys())
            assert not missing, f"{city}/{pname} missing fields: {sorted(missing)}"
            assert isinstance(
                pdata["value"], (int, float)
            ), f"{city}/{pname} value is not numeric: {pdata['value']!r}"


def test_feed_is_reasonably_fresh(latest_payload: dict):
    """`generated_at` is recent — proves the Summary Lambda is actively
    regenerating the feed (soft check with a generous window)."""
    raw = latest_payload.get("generated_at")
    assert raw, "missing 'generated_at'"
    # Accept trailing 'Z' or explicit offset.
    parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    age = (datetime.now(timezone.utc) - parsed).total_seconds()
    assert age >= 0, f"generated_at is in the future: {raw}"
    assert age <= MAX_FEED_AGE_SECONDS, (
        f"feed is stale: generated_at={raw} is {age:.0f}s old "
        f"(max {MAX_FEED_AGE_SECONDS}s)"
    )


# --------------------------------------------------------------------------- #
# Tests: CORS (so the GitHub Pages dashboard can fetch the feed)
# --------------------------------------------------------------------------- #


@pytest.mark.skipif(
    not PAGES_ORIGIN, reason="PAGES_ORIGIN not set; skipping CORS check."
)
def test_cors_allows_pages_origin():
    """A cross-origin GET from the Pages origin receives a permissive
    Access-Control-Allow-Origin header."""
    resp = requests.get(_latest_url(), headers={"Origin": PAGES_ORIGIN}, timeout=15)
    assert resp.status_code == 200
    allow_origin = resp.headers.get("Access-Control-Allow-Origin")
    assert allow_origin is not None, "no Access-Control-Allow-Origin header on response"
    assert allow_origin in (
        "*",
        PAGES_ORIGIN,
    ), f"Access-Control-Allow-Origin={allow_origin!r} does not permit {PAGES_ORIGIN!r}"


# --------------------------------------------------------------------------- #
# Tests: caching behaviour (the feed is meant to be edge-cached ~60s)
# --------------------------------------------------------------------------- #


def test_response_served_via_cloudfront(latest_response: requests.Response):
    """Response carries CloudFront's cache header (X-Cache: Hit/Miss from cloudfront),
    confirming the object is served through the distribution rather than direct S3."""
    x_cache = latest_response.headers.get("X-Cache", "")
    assert "cloudfront" in x_cache.lower(), f"unexpected X-Cache header: {x_cache!r}"
