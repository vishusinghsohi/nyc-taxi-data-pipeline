"""Load committed Silver objects into colocated, reconciled BigQuery partitions."""

import argparse
import hashlib
import json
import logging
import os
import re
import time
from datetime import date, datetime

from google.api_core.exceptions import Conflict, NotFound
from google.cloud import bigquery, storage

from .ingest_data import Settings
from .silver import read_json, verify_manifest, write_json
from .source_schema import FIELDS
from .spark_processing import FLAG_COLUMNS

logger = logging.getLogger(__name__)
LOCATION = "us-east1"


def schema(fields):
    return [bigquery.SchemaField(name, kind) for name, kind in fields.items()]


def flag_types():
    return dict.fromkeys(FLAG_COLUMNS, "BOOLEAN")


TRIP_TYPES = {
    **{
        target: {
            "integer": "INTEGER",
            "number": "FLOAT",
            "timestamp": "DATETIME",
            "string": "STRING",
        }[kind]
        for target, kind, _ in FIELDS.values()
    },
    "trip_id": "STRING",
    "source_month": "DATE",
    "source_row_number": "INTEGER",
    "record_fingerprint": "STRING",
    "pickup_at_utc": "TIMESTAMP",
    "dropoff_at_utc": "TIMESTAMP",
    "pickup_date": "DATE",
    "pickup_hour": "INTEGER",
    "pickup_day_of_week": "INTEGER",
    "is_weekend": "BOOLEAN",
    "wall_duration_minutes": "FLOAT",
    "trip_duration_minutes": "FLOAT",
    "trip_speed_mph": "FLOAT",
    "charge_less_recorded_tip": "FLOAT",
    "pickup_zone_key": "INTEGER",
    "dropoff_zone_key": "INTEGER",
    "pickup_borough": "STRING",
    "dropoff_borough": "STRING",
    "pickup_zone_name": "STRING",
    "dropoff_zone_name": "STRING",
    **flag_types(),
    **dict.fromkeys(
        (
            "is_flagged",
            "is_quarantined",
            "demand_eligible",
            "duration_eligible",
            "distance_eligible",
        ),
        "BOOLEAN",
    ),
}
ZONE_TYPES = {
    "zone_key": "INTEGER",
    "borough": "STRING",
    "zone_name": "STRING",
    "service_zone": "STRING",
}
QUALITY_TYPES = {
    "source_month": "DATE",
    "transform_version": "STRING",
    "spark_application_id": "STRING",
    "processing_seconds": "FLOAT",
    "spark_driver_cpu_seconds": "FLOAT",
    **dict.fromkeys(
        (
            "source_rows",
            "records",
            "unflagged",
            "spark_parallelism",
            "is_flagged",
            "is_quarantined",
            "demand_eligible",
            "duration_eligible",
            "distance_eligible",
            *FLAG_COLUMNS,
        ),
        "INTEGER",
    ),
}
QUARANTINE_TYPES = {
    "source_month": "DATE",
    "trip_id": "STRING",
    "source_row_number": "INTEGER",
    **flag_types(),
}
RUN_TYPES = {
    "run_id": "STRING",
    "source_month": "DATE",
    "finished_at": "TIMESTAMP",
    "total_seconds": "FLOAT",
    "stages": "STRING",
    "warehouse": "STRING",
}


def dataset_prefix():
    prefix = os.getenv("TAXI_BQ_PREFIX", "nyc_taxi")
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,40}", prefix):
        raise ValueError("TAXI_BQ_PREFIX must be a lowercase BigQuery namespace")
    return prefix


def location():
    return os.getenv("TAXI_BQ_LOCATION", LOCATION).lower()


def client_for(config):
    return bigquery.Client(project=config.project, location=location())


def inspect_locations(config):
    client = client_for(config)
    bucket = storage.Client(project=config.project).get_bucket(config.bucket, timeout=20)
    if bucket.location.lower() != location():
        raise ValueError(
            f"GCS location {bucket.location} differs from BigQuery location {location()}"
        )
    for suffix in ("staging", "core", "marts", "audit"):
        dataset_id = f"{config.project}.{dataset_prefix()}_{suffix}"
        try:
            dataset = client.get_dataset(dataset_id, timeout=20)
        except NotFound:
            logger.info("dataset_absent dataset=%s", dataset_id)
            continue
        if dataset.location.lower() != location():
            raise ValueError(f"Existing dataset has incompatible location: {dataset_id}")
    return location()


def bootstrap(config):
    inspect_locations(config)
    client = client_for(config)
    for suffix in ("staging", "core", "marts", "audit"):
        dataset = bigquery.Dataset(f"{config.project}.{dataset_prefix()}_{suffix}")
        dataset.location = location()
        dataset.description = f"NYC TLC taxi portfolio project {suffix}"
        dataset.labels = {"workload": "nyc-taxi-portfolio"}
        client.create_dataset(dataset, exists_ok=True, timeout=30)
        logger.info("dataset_available dataset=%s", dataset.dataset_id)
    ensure_table(
        client, f"{config.project}.{dataset_prefix()}_audit.pipeline_runs", RUN_TYPES, True
    )


def ensure_table(client, table_id, types, partitioned=False, clusters=()):
    definition = bigquery.Table(table_id, schema=schema(types))
    if partitioned:
        definition.time_partitioning = bigquery.TimePartitioning(field="source_month", type_="DAY")
    definition.clustering_fields = list(clusters) or None
    table = client.create_table(definition, exists_ok=True, timeout=30)
    validate_table(table, types, partitioned, clusters)
    return table


def validate_table(table, types, partitioned, clusters):
    fields = {column.name: column.field_type for column in table.schema}
    if fields != types:
        raise ValueError(
            f"BigQuery table schema differs: {table.full_table_id}: {fields.keys() ^ types.keys()}"
        )
    partition = table.time_partitioning
    if partitioned and (
        not partition or partition.field != "source_month" or partition.type_ != "DAY"
    ):
        raise ValueError(f"Unexpected BigQuery partition configuration: {table.full_table_id}")
    if not partitioned and (partition or table.range_partitioning):
        raise ValueError(f"Unexpected partitioning for {table.full_table_id}")
    if (table.clustering_fields or []) != list(clusters):
        raise ValueError(f"Unexpected clustering for {table.full_table_id}")


def stable_job(client, job_root, submit):
    """Recover an in-flight/completed job, using another ID only after terminal failure."""
    for number in range(1, 6):
        job_id = f"{job_root}_{number}"
        try:
            job = client.get_job(job_id, location=client.location, timeout=20)
        except NotFound:
            try:
                job = submit(job_id)
            except Conflict:
                job = client.get_job(job_id, location=client.location, timeout=20)
            job.result(timeout=900)
            return job
        if job.state == "DONE" and job.error_result:
            logger.warning(
                "previous_bigquery_job_failed job=%s reason=%s",
                job_id,
                job.error_result.get("reason"),
            )
            continue
        job.result(timeout=900)
        return job
    raise ValueError(f"BigQuery job attempts exhausted: {job_root}")


def query(client, sql, parameters=(), *, execute=False):
    limit = int(os.getenv("TAXI_BQ_MAX_BYTES", "5000000000"))
    if limit <= 0:
        raise ValueError("TAXI_BQ_MAX_BYTES must be a positive integer")
    estimate = client.query(
        sql,
        job_config=bigquery.QueryJobConfig(
            dry_run=True,
            use_query_cache=False,
            query_parameters=parameters,
        ),
        location=client.location,
        timeout=30,
    ).total_bytes_processed
    logger.info("bigquery_dry_run bytes=%s max_bytes=%d", estimate, limit)
    if estimate is None or estimate > limit:
        raise ValueError(
            f"BigQuery dry run exceeded budget or did not return an estimate: {estimate}"
        )
    if not execute:
        return estimate
    started = time.perf_counter()
    job = client.query(
        sql,
        job_config=bigquery.QueryJobConfig(
            maximum_bytes_billed=limit,
            use_query_cache=False,
            query_parameters=parameters,
        ),
        location=client.location,
        timeout=30,
    )
    rows = [dict(row) for row in job.result(timeout=300)]
    logger.info(
        "bigquery_query job=%s billed_bytes=%s seconds=%.3f",
        job.job_id,
        job.total_bytes_billed,
        time.perf_counter() - started,
    )
    return rows


def table_version(table):
    if not table.etag or table.modified is None:
        raise ValueError(f"BigQuery table version unavailable: {table.full_table_id}")
    return {"etag": table.etag, "modified": table.modified.isoformat()}


def load_month(config, manifest, period, run_id, checkpoint_path):
    if manifest["source_month"] != period.isoformat():
        raise ValueError("Silver manifest and requested month differ")
    bucket = storage.Client(project=config.project).bucket(config.bucket)
    verify_manifest(bucket, manifest)
    client = client_for(config)
    prefix = f"{config.project}.{dataset_prefix()}"
    metrics = manifest["metrics"]
    specifications = [
        (
            "trips",
            f"{prefix}_staging.silver_trips",
            TRIP_TYPES,
            True,
            ("pickup_zone_key", "dropoff_zone_key"),
            metrics["source_rows"],
        ),
        ("zones", f"{prefix}_staging.taxi_zones", ZONE_TYPES, False, (), None),
        ("quality", f"{prefix}_audit.silver_quality", QUALITY_TYPES, True, (), 1),
        (
            "quarantine",
            f"{prefix}_audit.silver_quarantine",
            QUARANTINE_TYPES,
            True,
            (),
            metrics["is_quarantined"],
        ),
    ]
    results = read_json(checkpoint_path) if checkpoint_path.is_file() else {}
    for kind, table_id, types, partitioned, clusters, expected in specifications:
        started = time.perf_counter()
        table = ensure_table(client, table_id, types, partitioned, clusters)
        version = table_version(table)
        destination = f"{table_id}${period:%Y%m%d}" if partitioned else table_id
        uris = [f"gs://{config.bucket}/{entry['name']}" for entry in manifest["objects"][kind]]
        if kind == "zones":
            revision = manifest["input_generations"]["reference_sha256"]
        else:
            revision = manifest["revision"]
        previous = results.get(kind, {})
        if (
            previous.get("destination") == destination
            and previous.get("revision") == revision
            and previous.get("table_version") == version
        ):
            logger.info("bigquery_load_checkpoint_reused destination=%s", destination)
            continue
        # Scope job recovery to this run and the destination version before the write.
        # A lost local checkpoint can repeat an atomic replacement safely.
        identity = [destination, revision, run_id, version]
        key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:32]
        load = bigquery.LoadJobConfig(
            source_format=bigquery.SourceFormat.PARQUET,
            schema=schema(types),
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
            create_disposition=bigquery.CreateDisposition.CREATE_NEVER,
        )
        job = stable_job(
            client,
            "nyc_tlc_" + key,
            lambda job_id: client.load_table_from_uri(
                uris,
                destination,
                job_config=load,
                job_id=job_id,
                location=client.location,
                timeout=30,
            ),
        )
        current = client.get_table(table_id, timeout=30)
        validate_table(current, types, partitioned, clusters)
        if current.modified > job.ended:
            raise ValueError(f"BigQuery destination changed after load: {destination}")
        params = [bigquery.ScalarQueryParameter("month", "DATE", period)] if partitioned else []
        predicate = "where source_month = @month" if partitioned else ""
        actual = query(
            client,
            f"select count(*) as records from `{table_id}` {predicate}",
            params,
            execute=True,
        )[0]["records"]
        if actual != job.output_rows or (expected is not None and actual != expected):
            raise ValueError(
                f"{kind} load reconciliation failed: actual={actual}, expected={expected}, job={job.output_rows}"
            )
        if table_version(client.get_table(table_id, timeout=30)) != table_version(current):
            raise ValueError(f"BigQuery destination changed during reconciliation: {destination}")
        results[kind] = {
            "destination": destination,
            "revision": revision,
            "table_version": table_version(current),
            "rows": actual,
            "job_id": job.job_id,
            "seconds": round(time.perf_counter() - started, 3),
            "job_seconds": (job.ended - job.started).total_seconds(),
        }
        write_json(checkpoint_path, results)
    return results


def estimate_dbt_input(config, period):
    """Bound the full staging partition before dbt submits its model and test jobs."""
    client = client_for(config)
    table = f"{config.project}.{dataset_prefix()}_staging.silver_trips"
    return query(
        client,
        f"select * from `{table}` where source_month = @month",
        [bigquery.ScalarQueryParameter("month", "DATE", period)],
    )


def record_run(config, report):
    client = client_for(config)
    table_id = f"{config.project}.{dataset_prefix()}_audit.pipeline_runs"
    ensure_table(client, table_id, RUN_TYPES, True)
    params = [
        bigquery.ScalarQueryParameter("run_id", "STRING", report["run_id"]),
        bigquery.ScalarQueryParameter(
            "source_month", "DATE", date.fromisoformat(report["source_month"])
        ),
        bigquery.ScalarQueryParameter(
            "finished_at", "TIMESTAMP", datetime.fromisoformat(report["finished_at"])
        ),
        bigquery.ScalarQueryParameter("total_seconds", "FLOAT64", report["total_seconds"]),
        *(
            bigquery.ScalarQueryParameter(key, "STRING", json.dumps(report[key], sort_keys=True))
            for key in ("stages", "warehouse")
        ),
    ]
    sql = f"""
        merge `{table_id}` as existing
        using (select @source_month as source_month, @run_id as run_id) as incoming
        on existing.source_month = @source_month and existing.run_id = incoming.run_id
        when not matched then insert (run_id, source_month, finished_at, total_seconds, stages, warehouse)
        values (incoming.run_id, incoming.source_month, @finished_at, @total_seconds, @stages, @warehouse)
    """
    query(client, sql, params)
    job_id = hashlib.sha256(
        f"{table_id}/{report['source_month']}/{report['run_id']}".encode()
    ).hexdigest()[:32]
    stable_job(
        client,
        "nyc_tlc_audit_merge_" + job_id,
        lambda stable_id: client.query(
            sql,
            job_config=bigquery.QueryJobConfig(
                maximum_bytes_billed=int(os.getenv("TAXI_BQ_MAX_BYTES", "5000000000")),
                query_parameters=params,
            ),
            job_id=stable_id,
            job_retry=None,
            location=client.location,
            timeout=30,
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("inspect", "bootstrap"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    config = Settings.from_env()
    if args.action == "bootstrap":
        bootstrap(config)
    else:
        logger.info("location=%s", inspect_locations(config))


if __name__ == "__main__":
    main()
