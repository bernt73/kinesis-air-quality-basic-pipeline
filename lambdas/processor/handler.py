"""Processor Lambda.

Event-source-mapped from the Kinesis Data Stream. Decodes each record,
validates required fields, stamps ingestion_timestamp + pipeline_version, and
forwards valid records to Firehose. Malformed records are logged and skipped so
a bad record never fails the whole batch.

Environment variables:
    FIREHOSE_STREAM   target Firehose delivery stream name
    PIPELINE_VERSION  version string stamped onto each record
"""

import base64
import json
import logging
import os
from datetime import datetime, timezone

logger = logging.getLogger()
logger.setLevel(logging.INFO)

_FIREHOSE = None

REQUIRED_FIELDS = (
    "source",
    "city_key",
    "location_id",
    "parameter",
    "value",
    "measurement_time",
)


def _firehose_client():
    global _FIREHOSE
    if _FIREHOSE is None:
        import boto3

        _FIREHOSE = boto3.client("firehose")
    return _FIREHOSE


def _utc_now_iso_ms():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def decode_record(b64_data):
    """Decode a base64 Kinesis record payload into a dict."""
    return json.loads(base64.b64decode(b64_data).decode("utf-8"))


def is_valid(record):
    """True if all required envelope fields are present and non-null."""
    if not isinstance(record, dict):
        return False
    return all(record.get(field) is not None for field in REQUIRED_FIELDS)


def enrich(record, ingestion_timestamp, version):
    """Return a copy of the record with ingestion_timestamp + pipeline_version."""
    enriched = dict(record)
    enriched["ingestion_timestamp"] = ingestion_timestamp
    enriched["pipeline_version"] = version
    return enriched


def lambda_handler(event, context):
    stream = os.environ["FIREHOSE_STREAM"]
    version = os.environ.get("PIPELINE_VERSION", "1.0.0")
    now = _utc_now_iso_ms()

    client = None
    processed = 0
    dropped = 0
    # Records whose delivery to Firehose failed are reported back to the
    # event-source mapping so ONLY those are retried (ReportBatchItemFailures),
    # avoiding duplicate redelivery of records already sent in this batch.
    batch_item_failures = []

    for rec in event.get("Records", []):
        kinesis = rec.get("kinesis", {})
        raw = kinesis.get("data")
        try:
            decoded = decode_record(raw)
        except (
            Exception
        ):  # noqa: BLE001 — undecodable payload; retrying won't help, drop it
            dropped += 1
            logger.warning("dropping undecodable record: %r", raw)
            continue

        if not is_valid(decoded):
            dropped += 1
            logger.warning("dropping invalid record: %s", json.dumps(decoded)[:500])
            continue

        enriched = enrich(decoded, now, version)
        data = (json.dumps(enriched) + "\n").encode("utf-8")
        if client is None:
            client = _firehose_client()
        try:
            client.put_record(DeliveryStreamName=stream, Record={"Data": data})
            processed += 1
        except Exception:  # noqa: BLE001 — transient Firehose error; report for retry
            seq = kinesis.get("sequenceNumber")
            logger.exception("firehose delivery failed for record %s", seq)
            if seq is not None:
                batch_item_failures.append({"itemIdentifier": seq})

    summary = {
        "processed": processed,
        "dropped": dropped,
        "batchItemFailures": batch_item_failures,
    }
    logger.info(
        "processor summary: processed=%d dropped=%d failed=%d",
        processed,
        dropped,
        len(batch_item_failures),
    )
    return summary
