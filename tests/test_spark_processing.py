from datetime import date, datetime

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from .conftest import trip_data

pytestmark = pytest.mark.spark


@pytest.fixture(scope="module")
def spark(tmp_path_factory):
    pytest.importorskip("pyspark")
    from src.spark_processing import spark_session

    session = spark_session(tmp_path_factory.mktemp("spark"))
    yield session
    session.stop()


def test_flags_and_stable_identity(spark, tmp_path):
    from src.spark_processing import REFERENCE_SCHEMA, transform

    first = trip_data(datetime(2024, 3, 10, 1, 55), datetime(2024, 3, 10, 3, 5))
    nonexistent = trip_data(datetime(2024, 3, 10, 2, 10), datetime(2024, 3, 10, 3, 15))
    negative = {**first, "fare_amount": -9.0, "PULocationID": 99, "trip_distance": 0.0}
    file = tmp_path / "fixture.parquet"
    pq.write_table(
        pa.Table.from_pylist([first, first, nonexistent, negative]), file, row_group_size=2
    )
    zones = spark.createDataFrame(
        [(1, "A", "Origin", None), (2, "B", "Destination", None)], REFERENCE_SCHEMA
    )
    raw = spark.read.parquet(str(file))
    result = transform(raw, zones, date(2024, 3, 1), "test-digest")
    rows = result.orderBy("source_row_number").collect()
    assert {row.source_row_number for row in rows} == {0, 1, 2, 3}
    assert len({row.trip_id for row in rows}) == 4
    assert rows[0].exact_duplicate and rows[1].exact_duplicate
    assert rows[0].trip_duration_minutes == 10
    assert rows[0].wall_duration_minutes == 70
    assert rows[0].pickup_zone_name == "Origin"
    assert rows[0].dropoff_zone_name == "Destination"
    assert rows[2].nonexistent_local_time and rows[2].is_quarantined
    assert not rows[2].demand_eligible
    assert rows[3].negative_fare and rows[3].zero_distance
    assert rows[3].pickup_zone_key == 0 and rows[3].demand_eligible


def test_fall_back_hour_is_ambiguous(spark):
    from pyspark.sql import functions as F

    from src.spark_processing import local_to_utc

    raw = spark.sql("select timestamp_ntz '2024-11-03 01:20:00' as wall")
    utc, ambiguous, nonexistent = local_to_utc(F.col("wall"))
    row = raw.select(
        utc.alias("instant"), ambiguous.alias("ambiguous"), nonexistent.alias("nonexistent")
    ).first()
    assert row.instant is None and row.ambiguous and not row.nonexistent
