"""Processor Lambda — STUB.

Subsystem #3 will implement this: decode the Kinesis batch, validate required
fields, add ingestion_timestamp + pipeline_version, drop/log malformed records,
and PutRecord each valid record to Firehose.

This stub exists so the Terraform `archive_file` packaging is valid.
"""


def lambda_handler(event, context):
    return {"statusCode": 501, "body": "processor not implemented yet"}
