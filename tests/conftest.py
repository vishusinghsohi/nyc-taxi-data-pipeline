from datetime import datetime

import pytest


@pytest.fixture
def config(tmp_path):
    from src.ingest_data import Settings

    return Settings(raw_dir=tmp_path, attempts=3, backoff=0, max_backoff=0)


def trip_data(pickup=None, dropoff=None):
    return {
        "VendorID": 1,
        "tpep_pickup_datetime": pickup or datetime(2024, 1, 1, 14, 10),
        "tpep_dropoff_datetime": dropoff or datetime(2024, 1, 1, 14, 40),
        "passenger_count": 2,
        "PULocationID": 1,
        "DOLocationID": 2,
        "payment_type": 1,
        "trip_distance": 4.0,
        "fare_amount": 12.0,
        "tip_amount": 2.0,
        "total_amount": 14.0,
    }


@pytest.fixture
def trip_file(tmp_path):
    import pyarrow as pa
    import pyarrow.parquet as pq

    path = tmp_path / "source.parquet"
    pq.write_table(pa.Table.from_pylist([trip_data()]), path)
    return path
