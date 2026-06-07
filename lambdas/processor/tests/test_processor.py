import base64
import importlib.util
import json
import os
from unittest import mock

_spec = importlib.util.spec_from_file_location(
    "processor_handler",
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "handler.py"
    ),
)
handler = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(handler)


VALID_RECORD = {
    "source": "openaq",
    "ingested_at": "2026-06-05T12:00:00Z",
    "city_key": "Tokyo",
    "location_id": 1214510,
    "location_name": "Chuo-ku Shinkawa",
    "city": "Tokyo",
    "country": "JP",
    "parameter": "pm25",
    "value": 12.4,
    "unit": "µg/m³",
    "measurement_time": "2026-06-05T11:55:00Z",
}


def _b64(obj):
    return base64.b64encode(json.dumps(obj).encode("utf-8")).decode("ascii")


def test_decode_record_parses_base64_json():
    assert handler.decode_record(_b64(VALID_RECORD)) == VALID_RECORD


def test_is_valid_accepts_complete_record():
    assert handler.is_valid(VALID_RECORD) is True


def test_is_valid_rejects_missing_field():
    bad = {k: v for k, v in VALID_RECORD.items() if k != "parameter"}
    assert handler.is_valid(bad) is False


def test_enrich_adds_ingestion_timestamp_and_version():
    enriched = handler.enrich(VALID_RECORD, "2026-06-05T12:00:01.123Z", "1.0.0")
    assert enriched["ingestion_timestamp"] == "2026-06-05T12:00:01.123Z"
    assert enriched["pipeline_version"] == "1.0.0"
    # original fields preserved
    assert enriched["parameter"] == "pm25"


def test_lambda_handler_forwards_valid_and_skips_malformed():
    fake_firehose = mock.MagicMock()
    incomplete = {k: v for k, v in VALID_RECORD.items() if k != "value"}
    event = {
        "Records": [
            {"kinesis": {"data": _b64(VALID_RECORD)}},  # good
            {"kinesis": {"data": "!!!not-base64-json!!!"}},  # undecodable
            {"kinesis": {"data": _b64(incomplete)}},  # invalid (missing field)
        ]
    }
    env = {"FIREHOSE_STREAM": "kinesis-aq-firehose", "PIPELINE_VERSION": "1.0.0"}
    with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(
        handler, "_firehose_client", return_value=fake_firehose
    ):
        result = handler.lambda_handler(event, None)

    assert result["processed"] == 1
    assert result["dropped"] == 2
    assert fake_firehose.put_record.call_count == 1
    sent = fake_firehose.put_record.call_args.kwargs["Record"]["Data"]
    # forwarded record is JSON, newline-terminated, and carries the enrichment
    assert sent.endswith(b"\n")
    forwarded = json.loads(sent)
    assert forwarded["pipeline_version"] == "1.0.0"
    assert "ingestion_timestamp" in forwarded


def test_value_zero_is_forwarded():
    fake_firehose = mock.MagicMock()
    zero = {**VALID_RECORD, "value": 0.0}
    event = {"Records": [{"kinesis": {"data": _b64(zero), "sequenceNumber": "s1"}}]}
    env = {"FIREHOSE_STREAM": "kinesis-aq-firehose", "PIPELINE_VERSION": "1.0.0"}
    with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(
        handler, "_firehose_client", return_value=fake_firehose
    ):
        result = handler.lambda_handler(event, None)
    assert result["processed"] == 1
    assert result["dropped"] == 0
    assert fake_firehose.put_record.call_count == 1


def test_firehose_failure_reported_as_batch_item_failure():
    fake_firehose = mock.MagicMock()
    # first delivery succeeds, second raises -> only the second is reported for retry
    fake_firehose.put_record.side_effect = [
        {"RecordId": "1"},
        RuntimeError("throttled"),
    ]
    event = {
        "Records": [
            {"kinesis": {"data": _b64(VALID_RECORD), "sequenceNumber": "seq-1"}},
            {"kinesis": {"data": _b64(VALID_RECORD), "sequenceNumber": "seq-2"}},
        ]
    }
    env = {"FIREHOSE_STREAM": "kinesis-aq-firehose", "PIPELINE_VERSION": "1.0.0"}
    with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(
        handler, "_firehose_client", return_value=fake_firehose
    ):
        result = handler.lambda_handler(event, None)
    assert result["processed"] == 1
    assert result["batchItemFailures"] == [{"itemIdentifier": "seq-2"}]
