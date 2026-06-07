"""Summary Lambda — STUB.

Subsystem #3 will implement this: on S3 ObjectCreated under air-quality/, read
recent records, select the latest reading per parameter per city, and overwrite
public/latest.json. Runs at reserved concurrency 1 to serialize writes.

This stub exists so the Terraform `archive_file` packaging is valid.
"""


def lambda_handler(event, context):
    return {"statusCode": 501, "body": "summary not implemented yet"}
