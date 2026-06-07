import importlib.util
import os
from unittest import mock

_spec = importlib.util.spec_from_file_location(
    "producer_handler",
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "handler.py"
    ),
)
handler = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(handler)


LOCATION_OBJ = {
    "id": 1214510,
    "name": "Chuo-ku Shinkawa",
    "country": {"id": 190, "code": "JP", "name": "Japan"},
    "sensors": [
        {"id": 6516386, "parameter": {"id": 2, "name": "pm25", "units": "µg/m³"}},
        {"id": 6516563, "parameter": {"id": 7, "name": "no2", "units": "ppm"}},
    ],
}

LATEST_OBJ = {
    "results": [
        {
            "sensorsId": 6516386,
            "value": 12.4,
            "datetime": {"utc": "2026-06-05T11:55:00Z"},
        },
        {
            "sensorsId": 6516563,
            "value": 18.3,
            "datetime": {"utc": "2026-06-05T11:55:00Z"},
        },
    ]
}


def test_build_sensor_map_maps_sensor_ids_to_parameter_and_unit():
    smap = handler.build_sensor_map(LOCATION_OBJ)
    assert smap[6516386] == {"parameter": "pm25", "unit": "µg/m³"}
    assert smap[6516563] == {"parameter": "no2", "unit": "ppm"}


def test_build_envelope_maps_reading_into_standard_shape():
    smap = handler.build_sensor_map(LOCATION_OBJ)
    env = handler.build_envelope(
        "Tokyo", LOCATION_OBJ, smap, LATEST_OBJ["results"][0], "2026-06-05T12:00:00Z"
    )
    assert env == {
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


def test_build_envelope_returns_none_for_unknown_sensor():
    smap = handler.build_sensor_map(LOCATION_OBJ)
    reading = {
        "sensorsId": 999999,
        "value": 1.0,
        "datetime": {"utc": "2026-06-05T11:55:00Z"},
    }
    assert (
        handler.build_envelope(
            "Tokyo", LOCATION_OBJ, smap, reading, "2026-06-05T12:00:00Z"
        )
        is None
    )


def test_chunked_splits_into_max_size_batches():
    assert list(handler.chunked([1, 2, 3, 4, 5], 2)) == [[1, 2], [3, 4], [5]]


def test_lambda_handler_puts_records_for_each_city():
    fake_kinesis = mock.MagicMock()
    fake_kinesis.put_records.return_value = {"FailedRecordCount": 0}

    def fake_fetch(url, api_key):
        if url.endswith("/latest"):
            return LATEST_OBJ
        return {"results": [LOCATION_OBJ]}

    env = {
        "CITY_LOCATION_MAP": '{"Tokyo": "1214510", "London": "148"}',
        "OPENAQ_API_KEY": "k",
        "OPENAQ_BASE_URL": "https://api.openaq.org/v3",
        "KINESIS_STREAM": "kinesis-aq-stream",
    }
    with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(
        handler, "fetch_json", side_effect=fake_fetch
    ), mock.patch.object(handler, "_kinesis_client", return_value=fake_kinesis):
        result = handler.lambda_handler({}, None)

    assert fake_kinesis.put_records.called
    # 2 cities x 2 readings = 4 envelopes sent
    assert result["records_sent"] == 4
    sent_records = []
    for call in fake_kinesis.put_records.call_args_list:
        sent_records.extend(call.kwargs["Records"])
    assert len(sent_records) == 4
    assert all("PartitionKey" in r and "Data" in r for r in sent_records)


def test_records_sent_excludes_kinesis_partial_failures():
    fake_kinesis = mock.MagicMock()
    # one of the four records fails inside an otherwise-200 PutRecords response
    fake_kinesis.put_records.return_value = {
        "FailedRecordCount": 1,
        "Records": [
            {},
            {"ErrorCode": "ProvisionedThroughputExceededException"},
            {},
            {},
        ],
    }

    def fake_fetch(url, api_key):
        if url.endswith("/latest"):
            return LATEST_OBJ
        return {"results": [LOCATION_OBJ]}

    env = {
        "CITY_LOCATION_MAP": '{"Tokyo": "1214510", "London": "148"}',
        "OPENAQ_API_KEY": "k",
        "OPENAQ_BASE_URL": "https://api.openaq.org/v3",
        "KINESIS_STREAM": "kinesis-aq-stream",
    }
    with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(
        handler, "fetch_json", side_effect=fake_fetch
    ), mock.patch.object(handler, "_kinesis_client", return_value=fake_kinesis):
        result = handler.lambda_handler({}, None)

    # 4 attempted, 1 failed -> 3 actually delivered
    assert result["records_sent"] == 3
    assert result["records_failed"] == 1
