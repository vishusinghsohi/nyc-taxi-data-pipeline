"""Create a reconciled Silver candidate with one row per physical Bronze record."""

import logging
import os
import time
from pathlib import Path

import psutil
import pyarrow.parquet as pq
from pyspark import StorageLevel
from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.types import (
    DecimalType,
    DoubleType,
    FloatType,
    IntegralType,
    StringType,
    TimestampNTZType,
)

from .ingest_data import read_reference
from .source_schema import FIELDS

logger = logging.getLogger(__name__)
NYC = "America/New_York"
TRANSFORM_VERSION = "v1"
FLAG_COLUMNS = (
    "missing_timestamp",
    "ambiguous_local_time",
    "nonexistent_local_time",
    "negative_duration",
    "zero_duration",
    "duration_over_24h",
    "pickup_outside_month",
    "missing_distance",
    "negative_distance",
    "zero_distance",
    "distance_over_100",
    "missing_fare",
    "negative_fare",
    "zero_fare",
    "negative_total",
    "missing_total",
    "missing_passenger_count",
    "missing_vendor",
    "missing_rate_code",
    "missing_payment",
    "missing_store_and_fwd",
    "missing_congestion_surcharge",
    "missing_airport_fee",
    "unknown_pickup_zone",
    "unknown_dropoff_zone",
    "exact_duplicate",
)
REFERENCE_SCHEMA = "zone_key long, borough string, zone_name string, service_zone string"


def spark_session(workspace, cloud=False):
    local_root = Path(workspace).resolve()
    local_root.mkdir(parents=True, exist_ok=True)
    events = local_root / "spark-events"
    events.mkdir(exist_ok=True)
    builder = (
        SparkSession.builder.appName("nyc-taxi-silver")
        .master(os.getenv("TAXI_SPARK_MASTER", "local[2]"))
        .config("spark.driver.memory", os.getenv("TAXI_SPARK_MEMORY", "2g"))
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.timestampType", "TIMESTAMP_NTZ")
        .config("spark.sql.parquet.inferTimestampNTZ.enabled", "true")
        .config("spark.sql.parquet.outputTimestampType", "TIMESTAMP_MICROS")
        .config("spark.sql.parquet.compression.codec", "snappy")
        .config("spark.sql.shuffle.partitions", os.getenv("TAXI_SPARK_SHUFFLE_PARTITIONS", "12"))
        .config("spark.sql.adaptive.coalescePartitions.enabled", "false")
        .config("spark.ui.enabled", "false")
        .config("spark.eventLog.enabled", "true")
        .config("spark.eventLog.dir", events.as_uri())
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.local.dir", os.getenv("TAXI_SPARK_SCRATCH", str(local_root)))
    )
    if cloud:
        connector = Path(os.environ["TAXI_GCS_CONNECTOR"])
        if not connector.is_file():
            raise FileNotFoundError("Missing GCS Hadoop connector JAR")
        builder = (
            builder.config("spark.jars", str(connector))
            .config(
                "spark.hadoop.fs.gs.impl", "com.google.cloud.hadoop.fs.gcs.GoogleHadoopFileSystem"
            )
            .config("spark.hadoop.fs.gs.auth.type", "APPLICATION_DEFAULT")
        )
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark


def normalize_source(raw):
    fields = {field.name: field.dataType for field in raw.schema}
    missing = {name for name, (_, _, required) in FIELDS.items() if required} - fields.keys()
    if missing:
        raise ValueError(f"Missing Spark source fields: {sorted(missing)}")
    extra = fields.keys() - FIELDS.keys()
    if extra:
        logger.warning("unmapped_bronze_columns columns=%s", sorted(extra))
    canonical_types = {
        "integer": "long",
        "number": "double",
        "timestamp": "timestamp_ntz",
        "string": "string",
    }
    accepted = {
        "integer": (IntegralType,),
        "number": (IntegralType, FloatType, DoubleType, DecimalType),
        "timestamp": (TimestampNTZType,),
        "string": (StringType,),
    }
    columns = []
    for source, (target, kind, _) in FIELDS.items():
        if source in fields and not isinstance(fields[source], accepted[kind]):
            raise ValueError(f"Unexpected Spark type for {source}: {fields[source]}")
        canonical = F.col(source) if source in fields else F.lit(None)
        if kind == "number":
            canonical = F.when(~F.isnan(canonical) & (F.abs(canonical) != float("inf")), canonical)
        columns.append(canonical.cast(canonical_types[kind]).alias(target))
    row_json = F.to_json(
        F.struct(*(F.col(name) for name in sorted(fields))),
        options={"ignoreNullFields": "false", "timestampNTZFormat": "yyyy-MM-dd'T'HH:mm:ss.SSSSSS"},
    )
    return raw.select(
        F.col("_metadata.row_index").alias("source_row_number"),
        F.sha2(row_json, 256).alias("record_fingerprint"),
        *columns,
    )


def local_to_utc(local):
    """Reject ambiguous fall-back times and nonexistent spring-forward wall times."""
    candidate = F.to_utc_timestamp(local.cast("timestamp_ltz"), NYC)
    roundtrip = F.from_utc_timestamp(candidate, NYC).cast("timestamp_ntz")
    ambiguous = (
        F.from_utc_timestamp(candidate - F.expr("INTERVAL 1 HOUR"), NYC).cast("timestamp_ntz")
        == local
    ) | (
        F.from_utc_timestamp(candidate + F.expr("INTERVAL 1 HOUR"), NYC).cast("timestamp_ntz")
        == local
    )
    nonexistent = roundtrip != local
    return F.when(~ambiguous & ~nonexistent, candidate), ambiguous, nonexistent


def transform(raw, zones, period, source_sha):
    trips = normalize_source(raw)
    pickup_utc, pickup_ambiguous, pickup_nonexistent = local_to_utc(F.col("pickup_local"))
    dropoff_utc, dropoff_ambiguous, dropoff_nonexistent = local_to_utc(F.col("dropoff_local"))
    trips = trips.withColumns(
        {
            "trip_id": F.concat(F.lit(f"{period:%Y-%m}:{source_sha}:"), F.col("source_row_number")),
            "source_month": F.lit(period),
            "pickup_at_utc": pickup_utc,
            "dropoff_at_utc": dropoff_utc,
            "pickup_date": F.to_date("pickup_local"),
            "pickup_hour": F.hour("pickup_local"),
            "pickup_day_of_week": F.weekday("pickup_local") + 1,
            "is_weekend": F.weekday("pickup_local") >= 5,
            "wall_duration_minutes": F.timestamp_diff(
                "MICROSECOND", "pickup_local", "dropoff_local"
            )
            / 60_000_000,
            "exact_duplicate": F.count("*").over(Window.partitionBy("record_fingerprint")) > 1,
        }
    )
    trips = trips.withColumn(
        "trip_duration_minutes",
        (F.unix_micros("dropoff_at_utc") - F.unix_micros("pickup_at_utc")) / 60_000_000,
    )
    for role in ("pickup", "dropoff"):
        lookup = F.broadcast(
            zones.select(
                F.col("zone_key").alias(f"{role}_zone_id"),
                F.col("zone_key").alias(f"{role}_zone_key"),
                F.col("borough").alias(f"{role}_borough"),
                F.col("zone_name").alias(f"{role}_zone_name"),
            )
        )
        trips = trips.join(lookup, f"{role}_zone_id", "left")

    duration = F.col("trip_duration_minutes")
    distance = F.col("trip_distance")
    fare = F.col("fare_amount")
    total = F.col("total_amount")
    flags = {
        "missing_timestamp": F.col("pickup_local").isNull() | F.col("dropoff_local").isNull(),
        "ambiguous_local_time": F.coalesce(pickup_ambiguous, F.lit(False))
        | F.coalesce(dropoff_ambiguous, F.lit(False)),
        "nonexistent_local_time": F.coalesce(pickup_nonexistent, F.lit(False))
        | F.coalesce(dropoff_nonexistent, F.lit(False)),
        "negative_duration": duration < 0,
        "zero_duration": duration == 0,
        "duration_over_24h": duration > 1440,
        "pickup_outside_month": F.trunc("pickup_date", "month") != F.col("source_month"),
        "missing_distance": distance.isNull(),
        "negative_distance": distance < 0,
        "zero_distance": distance == 0,
        "distance_over_100": distance > 100,
        "missing_fare": fare.isNull(),
        "negative_fare": fare < 0,
        "zero_fare": fare == 0,
        "negative_total": total < 0,
        "missing_total": total.isNull(),
        "missing_passenger_count": F.col("passenger_count").isNull(),
        "missing_vendor": F.col("vendor_id").isNull(),
        "missing_rate_code": F.col("rate_code").isNull(),
        "missing_payment": F.col("payment_type").isNull(),
        "missing_store_and_fwd": F.col("store_and_fwd_flag").isNull(),
        "missing_congestion_surcharge": F.col("congestion_surcharge").isNull(),
        "missing_airport_fee": F.col("airport_fee").isNull(),
        "unknown_pickup_zone": F.col("pickup_zone_key").isNull(),
        "unknown_dropoff_zone": F.col("dropoff_zone_key").isNull(),
    }
    trips = trips.withColumns(
        {name: F.coalesce(flag, F.lit(False)) for name, flag in flags.items()}
    )
    trips = trips.withColumns(
        {
            "is_flagged": F.greatest(*(F.col(name) for name in FLAG_COLUMNS)),
            "is_quarantined": F.greatest(
                *(
                    F.col(name)
                    for name in (
                        "missing_timestamp",
                        "nonexistent_local_time",
                        "negative_duration",
                        "duration_over_24h",
                        "pickup_outside_month",
                        "negative_distance",
                    )
                )
            ),
            "demand_eligible": F.col("pickup_date").isNotNull()
            & ~F.col("pickup_outside_month")
            & ~F.coalesce(pickup_nonexistent, F.lit(False)),
            "duration_eligible": (duration > 0) & (duration <= 1440),
            "distance_eligible": (distance > 0) & (distance <= 100),
            "charge_less_recorded_tip": total - F.col("tip_amount"),
        }
    )
    trips = trips.withColumns(
        {
            "duration_eligible": F.coalesce(
                F.col("duration_eligible") & ~F.col("is_quarantined"), F.lit(False)
            ),
            "distance_eligible": F.coalesce(
                F.col("distance_eligible") & ~F.col("is_quarantined"), F.lit(False)
            ),
            "pickup_zone_key": F.coalesce("pickup_zone_key", F.lit(0)),
            "dropoff_zone_key": F.coalesce("dropoff_zone_key", F.lit(0)),
        }
    )
    return trips.withColumn(
        "trip_speed_mph",
        F.when(F.col("duration_eligible") & F.col("distance_eligible"), distance * 60 / duration),
    )


def parquet_metadata(path):
    files = sorted(path.glob("part-*.parquet"))
    if not files:
        raise ValueError(f"Missing Parquet output: {path}")
    return sum(pq.read_metadata(file).num_rows for file in files), sum(
        file.stat().st_size for file in files
    )


def process(trip_uri, reference_path, period, sha, source_path, output, scratch):
    started = time.perf_counter()
    expected = pq.read_metadata(source_path).num_rows
    reference = read_reference(reference_path)
    spark = spark_session(scratch, cloud=str(trip_uri).startswith("gs://"))
    try:
        driver = psutil.Process(spark.sparkContext._gateway.proc.pid)
        cpu_started = driver.cpu_times()
        zones = spark.createDataFrame(reference, REFERENCE_SCHEMA)
        trips = transform(spark.read.parquet(str(trip_uri)), zones, period, sha).persist(
            StorageLevel.DISK_ONLY
        )
        counted = (
            *FLAG_COLUMNS,
            "is_flagged",
            "is_quarantined",
            "demand_eligible",
            "duration_eligible",
            "distance_eligible",
        )
        stats = (
            trips.agg(
                F.count("*").alias("records"),
                F.min("source_row_number").alias("first_row"),
                F.max("source_row_number").alias("last_row"),
                *(F.sum(F.col(name).cast("long")).alias(name) for name in counted),
            )
            .first()
            .asDict()
        )
        if (stats["records"], stats["first_row"], stats["last_row"]) != (expected, 0, expected - 1):
            raise ValueError(
                f"Bronze row count or physical row index bounds did not reconcile: {stats}"
            )

        # Shuffle partition outputs are bounded further by maxRecordsPerFile.
        trips.write.mode("errorifexists").option("maxRecordsPerFile", 500000).parquet(
            str(output / "trips")
        )
        trips.where("is_quarantined").select(
            "source_month", "trip_id", "source_row_number", *FLAG_COLUMNS
        ).coalesce(1).write.mode("errorifexists").parquet(str(output / "quarantine"))
        zones.coalesce(1).write.mode("errorifexists").parquet(str(output / "zones"))
        trips.unpersist()
        stats.pop("first_row")
        stats.pop("last_row")
        cpu_finished = driver.cpu_times()
        metrics = {
            "source_month": period,
            "transform_version": TRANSFORM_VERSION,
            "source_rows": expected,
            **stats,
            "unflagged": expected - stats["is_flagged"],
            "processing_seconds": round(time.perf_counter() - started, 3),
            "spark_driver_cpu_seconds": round(
                cpu_finished.user + cpu_finished.system - cpu_started.user - cpu_started.system, 3
            ),
            "spark_parallelism": spark.sparkContext.defaultParallelism,
            "spark_application_id": spark.sparkContext.applicationId,
        }
        schema = """source_month date, transform_version string, source_rows long,
            records long, is_flagged long, is_quarantined long, demand_eligible long,
            duration_eligible long, distance_eligible long, unflagged long,
            processing_seconds double, spark_driver_cpu_seconds double,
            spark_parallelism long, spark_application_id string"""
        schema += "".join(f", {name} long" for name in FLAG_COLUMNS)
        spark.createDataFrame([metrics], schema).coalesce(1).write.mode("errorifexists").parquet(
            str(output / "quality")
        )
        for directory, rows in {
            "trips": expected,
            "quarantine": stats["is_quarantined"],
            "zones": len(reference),
            "quality": 1,
        }.items():
            actual, size = parquet_metadata(output / directory)
            if actual != rows:
                raise ValueError(
                    f"Parquet reconciliation failed for {directory}: {actual} != {rows}"
                )
            logger.info("parquet_output name=%s rows=%d bytes=%d", directory, rows, size)
        logger.info("spark_finished metrics=%s", metrics)
        metrics["source_month"] = period.isoformat()
        return metrics
    finally:
        spark.stop()
