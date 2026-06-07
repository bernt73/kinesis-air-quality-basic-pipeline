"""Producer Lambda.

Triggered by EventBridge every 5 minutes. For each configured city it calls the
OpenAQ v3 API (location metadata + latest values), maps each reading into the
standard record envelope, and PutRecords them to the Kinesis Data Stream.

Environment variables:
    CITY_LOCATION_MAP  JSON map of city_key => OpenAQ location_id (string)
    OPENAQ_API_KEY     OpenAQ v3 API key (sent as X-API-Key)
    OPENAQ_BASE_URL    e.g. https://api.openaq.org/v3
    KINESIS_STREAM     target Kinesis Data Stream name
"""

import json
import logging
import os
import urllib.request
from datetime import datetime, timezone

logger = logging.getLogger()
logger.setLevel(logging.INFO)

_KINESIS = None
PUT_RECORDS_BATCH = 500


def _kinesis_client():
    """Lazily create the Kinesis client (kept out of import so tests can patch)."""
    global _KINESIS
    if _KINESIS is None:
        import boto3

        _KINESIS = boto3.client("kinesis")
    return _KINESIS


def _utc_now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_json(url, api_key):
    """GET a URL with the OpenAQ API key header and return parsed JSON."""
    req = urllib.request.Request(url, headers={"X-API-Key": api_key})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_sensor_map(location_obj):
    """Map each sensor id at a location to its parameter name + unit."""
    smap = {}
    for sensor in location_obj.get("sensors", []):
        param = sensor.get("parameter", {})
        smap[sensor["id"]] = {
            "parameter": param.get("name"),
            "unit": param.get("units"),
        }
    return smap


def build_envelope(city_key, location_obj, sensor_map, reading, ingested_at):
    """Map a single latest reading into the standard record envelope.

    Returns None if the reading's sensor is not in the sensor map.
    """
    sensor = sensor_map.get(reading.get("sensorsId"))
    if sensor is None:
        return None
    country = (location_obj.get("country") or {}).get("code")
    return {
        "source": "openaq",
        "ingested_at": ingested_at,
        "city_key": city_key,
        "location_id": location_obj.get("id"),
        "location_name": location_obj.get("name"),
        "city": city_key,
        "country": country,
        "parameter": sensor["parameter"],
        "value": reading.get("value"),
        "unit": sensor["unit"],
        "measurement_time": (reading.get("datetime") or {}).get("utc"),
    }


def chunked(seq, size):
    """Yield successive lists of up to `size` items from `seq`."""
    seq = list(seq)
    for i in range(0, len(seq), size):
        yield seq[i : i + size]


def _envelopes_for_city(city_key, location_id, base_url, api_key, ingested_at):
    location_resp = fetch_json(f"{base_url}/locations/{location_id}", api_key)
    location_obj = (location_resp.get("results") or [None])[0]
    if location_obj is None:
        logger.warning("no location metadata for %s (%s)", city_key, location_id)
        return []
    sensor_map = build_sensor_map(location_obj)
    latest_resp = fetch_json(f"{base_url}/locations/{location_id}/latest", api_key)
    envelopes = []
    for reading in latest_resp.get("results", []):
        env = build_envelope(city_key, location_obj, sensor_map, reading, ingested_at)
        if env is not None:
            envelopes.append(env)
    return envelopes


def lambda_handler(event, context):
    city_map = json.loads(os.environ["CITY_LOCATION_MAP"])
    api_key = os.environ["OPENAQ_API_KEY"]
    base_url = os.environ.get("OPENAQ_BASE_URL", "https://api.openaq.org/v3").rstrip(
        "/"
    )
    stream = os.environ["KINESIS_STREAM"]
    ingested_at = _utc_now_iso()

    all_envelopes = []
    errors = 0
    for city_key, location_id in city_map.items():
        try:
            envs = _envelopes_for_city(
                city_key, location_id, base_url, api_key, ingested_at
            )
            logger.info("fetched %d readings for %s", len(envs), city_key)
            all_envelopes.extend(envs)
        except Exception:  # noqa: BLE001 — one city failing must not abort the rest
            errors += 1
            logger.exception("failed to fetch city %s (%s)", city_key, location_id)

    sent = 0
    failed = 0
    if all_envelopes:
        client = _kinesis_client()
        for batch in chunked(all_envelopes, PUT_RECORDS_BATCH):
            records = [
                {"Data": json.dumps(e).encode("utf-8"), "PartitionKey": e["city_key"]}
                for e in batch
            ]
            resp = client.put_records(StreamName=stream, Records=records)
            # PutRecords can partially fail while returning HTTP 200; account for it.
            batch_failed = resp.get("FailedRecordCount", 0) or 0
            failed += batch_failed
            sent += len(records) - batch_failed
            if batch_failed:
                logger.warning(
                    "%d/%d records failed in PutRecords batch",
                    batch_failed,
                    len(records),
                )

    summary = {
        "cities": len(city_map),
        "records_sent": sent,
        "records_failed": failed,
        "errors": errors,
    }
    logger.info("producer summary: %s", summary)
    return summary
