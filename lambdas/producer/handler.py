"""Producer Lambda — STUB.

Subsystem #3 will implement this: read CITY_LOCATION_MAP + OPENAQ_API_KEY from
the environment, call OpenAQ v3 (GET /v3/locations/{id}/latest, X-API-Key header),
map readings into the standard record envelope, and PutRecords to Kinesis.

This stub exists so the Terraform `archive_file` packaging is valid.
"""


def lambda_handler(event, context):
    return {"statusCode": 501, "body": "producer not implemented yet"}
