"""Summary Lambda.

Triggered by S3 ObjectCreated under the raw prefix. Reads the triggering
object(s), aggregates the latest reading per parameter per city, merges the
result into the existing public/latest.json (so cities not in this batch are
preserved), and writes the feed back. Runs at reserved concurrency 1 so writes
to latest.json are serialized.

Environment variables:
    DATA_BUCKET      bucket holding raw data + the public feed
    PUBLIC_FEED_KEY  key for the public feed (default public/latest.json)
    RAW_PREFIX       raw data prefix (default air-quality/)
"""

import gzip
import json
import logging
import os
from datetime import datetime, timezone

logger = logging.getLogger()
logger.setLevel(logging.INFO)

_S3 = None


def _s3_client():
    global _S3
    if _S3 is None:
        import boto3

        _S3 = boto3.client("s3")
    return _S3


def _utc_now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_ndjson_gzip(raw_bytes):
    """Decompress GZIP bytes and parse newline-delimited JSON into a list of dicts."""
    text = gzip.decompress(raw_bytes).decode("utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def aggregate(records):
    """Group records by city_key, keeping the latest reading per parameter.

    Returns a partial `cities` map (no generated_at wrapper).
    """
    cities = {}
    for rec in records:
        city = rec.get("city_key")
        param = rec.get("parameter")
        if city is None or param is None:
            continue
        city_obj = cities.setdefault(
            city,
            {
                "location_name": rec.get("location_name"),
                "country": rec.get("country"),
                "parameters": {},
            },
        )
        measured_at = rec.get("measurement_time")
        existing = city_obj["parameters"].get(param)
        if existing is None or (measured_at or "") > (
            existing.get("measured_at") or ""
        ):
            city_obj["parameters"][param] = {
                "value": rec.get("value"),
                "unit": rec.get("unit"),
                "measured_at": measured_at,
            }
    return cities


def merge_latest(existing, partial, generated_at):
    """Merge a partial cities map into the existing feed; partial cities win."""
    cities = dict((existing or {}).get("cities", {}))
    cities.update(partial)
    return {"generated_at": generated_at, "cities": cities}


def _read_existing_feed(client, bucket, key):
    from botocore.exceptions import ClientError

    try:
        resp = client.get_object(Bucket=bucket, Key=key)
        return json.loads(resp["Body"].read().decode("utf-8"))
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code")
        if code in ("NoSuchKey", "404", "NotFound"):
            return {}
        raise


def lambda_handler(event, context):
    bucket = os.environ["DATA_BUCKET"]
    feed_key = os.environ.get("PUBLIC_FEED_KEY", "public/latest.json")
    client = _s3_client()

    keys = [
        rec["s3"]["object"]["key"]
        for rec in event.get("Records", [])
        if rec.get("s3", {}).get("object", {}).get("key")
    ]

    records = []
    for key in keys:
        resp = client.get_object(Bucket=bucket, Key=key)
        records.extend(parse_ndjson_gzip(resp["Body"].read()))

    partial = aggregate(records)
    existing = _read_existing_feed(client, bucket, feed_key)
    feed = merge_latest(existing, partial, _utc_now_iso())

    client.put_object(
        Bucket=bucket,
        Key=feed_key,
        Body=json.dumps(feed).encode("utf-8"),
        ContentType="application/json",
        CacheControl="max-age=60",
    )

    summary = {
        "objects_read": len(keys),
        "records": len(records),
        "cities_updated": len(partial),
    }
    logger.info("summary: %s", summary)
    return summary
