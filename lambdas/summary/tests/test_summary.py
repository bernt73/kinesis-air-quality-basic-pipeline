import gzip
import importlib.util
import io
import json
import os
from unittest import mock

_spec = importlib.util.spec_from_file_location(
    "summary_handler",
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "handler.py"
    ),
)
handler = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(handler)


def _rec(city, param, value, unit, when, location="Station", country="JP"):
    return {
        "city_key": city,
        "location_name": location,
        "country": country,
        "parameter": param,
        "value": value,
        "unit": unit,
        "measurement_time": when,
    }


def _gzip_ndjson(records):
    body = "\n".join(json.dumps(r) for r in records).encode("utf-8")
    return gzip.compress(body)


def test_parse_ndjson_gzip_roundtrips_records():
    records = [_rec("Tokyo", "pm25", 12.4, "µg/m³", "2026-06-05T11:55:00Z")]
    assert handler.parse_ndjson_gzip(_gzip_ndjson(records)) == records


def test_aggregate_picks_latest_per_parameter():
    records = [
        _rec("Tokyo", "pm25", 10.0, "µg/m³", "2026-06-05T11:00:00Z"),
        _rec("Tokyo", "pm25", 12.4, "µg/m³", "2026-06-05T11:55:00Z"),  # newer
        _rec("Tokyo", "no2", 18.3, "ppm", "2026-06-05T11:55:00Z"),
    ]
    cities = handler.aggregate(records)
    assert cities["Tokyo"]["parameters"]["pm25"] == {
        "value": 12.4,
        "unit": "µg/m³",
        "measured_at": "2026-06-05T11:55:00Z",
    }
    assert cities["Tokyo"]["parameters"]["no2"]["value"] == 18.3
    assert cities["Tokyo"]["location_name"] == "Station"
    assert cities["Tokyo"]["country"] == "JP"


def test_merge_preserves_other_cities():
    existing = {
        "generated_at": "2026-06-05T11:00:00Z",
        "cities": {"Tokyo": {"location_name": "S", "country": "JP", "parameters": {}}},
    }
    partial = {"London": {"location_name": "L", "country": "GB", "parameters": {}}}
    merged = handler.merge_latest(existing, partial, "2026-06-05T12:00:00Z")
    assert merged["generated_at"] == "2026-06-05T12:00:00Z"
    assert set(merged["cities"].keys()) == {"Tokyo", "London"}


def test_lambda_handler_reads_event_objects_and_writes_feed():
    from botocore.exceptions import ClientError

    raw_key = "air-quality/city=Tokyo/year=2026/month=06/day=05/hour=11/file.gz"
    raw_bytes = _gzip_ndjson(
        [_rec("Tokyo", "pm25", 12.4, "µg/m³", "2026-06-05T11:55:00Z")]
    )

    fake_s3 = mock.MagicMock()

    def get_object(Bucket, Key):
        if Key == raw_key:
            return {"Body": io.BytesIO(raw_bytes)}
        raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")

    fake_s3.get_object.side_effect = get_object

    event = {
        "Records": [
            {"s3": {"bucket": {"name": "data-bucket"}, "object": {"key": raw_key}}}
        ]
    }
    env = {
        "DATA_BUCKET": "data-bucket",
        "PUBLIC_FEED_KEY": "public/latest.json",
        "RAW_PREFIX": "air-quality/",
    }
    with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(
        handler, "_s3_client", return_value=fake_s3
    ):
        result = handler.lambda_handler(event, None)

    assert fake_s3.put_object.called
    kwargs = fake_s3.put_object.call_args.kwargs
    assert kwargs["Bucket"] == "data-bucket"
    assert kwargs["Key"] == "public/latest.json"
    written = json.loads(kwargs["Body"])
    assert written["cities"]["Tokyo"]["parameters"]["pm25"]["value"] == 12.4
    assert "generated_at" in written
    assert result["cities_updated"] == 1
