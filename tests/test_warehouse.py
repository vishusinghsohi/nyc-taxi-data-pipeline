from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from google.api_core.exceptions import Conflict, NotFound

pytest.importorskip("google.cloud.bigquery")
pytest.importorskip("pyspark")
from src import warehouse  # noqa: E402
from src.warehouse import query, stable_job  # noqa: E402


def test_stable_job_adopts_racing_job():
    client = Mock()
    client.get_job.side_effect = [NotFound("absent"), Mock()]
    submit = Mock(side_effect=Conflict("race"))
    job = stable_job(client, "nyc", submit)
    submit.assert_called_once_with("nyc_1")
    job.result.assert_called_once()


def test_stable_job_skips_failed_job():
    client = Mock()
    client.get_job.side_effect = [
        Mock(state="DONE", error_result={"reason": "backendError"}),
        NotFound("absent"),
    ]
    submit = Mock()
    assert stable_job(client, "nyc", submit) is submit.return_value
    submit.assert_called_once_with("nyc_2")


def test_estimate_rejects_query_before_execution(monkeypatch):
    monkeypatch.setenv("TAXI_BQ_MAX_BYTES", "100")
    client = Mock()
    client.query.return_value.total_bytes_processed = 101
    with pytest.raises(ValueError, match="dry run exceeded"):
        query(client, "select * from example", execute=True)
    assert client.query.call_count == 1
    assert client.query.call_args.kwargs["job_config"].dry_run


def test_partition_load_recovers_from_failure_and_replaces_stale_destination(tmp_path, monkeypatch):
    client = Mock(location="us-east1")
    now = datetime(2024, 3, 1, tzinfo=timezone.utc)
    jan = date(2024, 1, 1)
    prefix = "fixture-project.nyc_taxi"
    trips = f"{prefix}_staging.silver_trips"
    tables, jobs = {}, {}
    rows = {f"{trips}$20240201": ("feb-1", "feb-2")}
    february_baseline = rows.copy()
    revision = "fixture-revision"
    failure = True

    def ensure(_, table_id, types, partitioned=False, clusters=()):
        if table_id not in tables:
            table = warehouse.bigquery.Table(table_id, schema=warehouse.schema(types))
            if partitioned:
                table.time_partitioning = warehouse.bigquery.TimePartitioning(field="source_month")
            table.clustering_fields = list(clusters) or None
            table._properties.update(
                etag="initial", lastModifiedTime=str(int(now.timestamp() * 1000))
            )
            tables[table_id] = table
        return tables[table_id]

    def get_job(job_id, **kwargs):
        if job_id not in jobs:
            raise NotFound(job_id)
        return jobs[job_id]

    def load(uris, destination, *, job_config, job_id, **kwargs):
        nonlocal failure
        table_id = destination.split("$")[0]
        assert job_config.write_disposition == "WRITE_TRUNCATE"
        kind = uris[0].split("/")[-1]
        payloads = {
            "trips": ("jan-1", "jan-2"),
            "quality": ("quality",),
            "quarantine": (),
            "zones": ("zones",),
        }
        if kind == "quarantine" and failure:
            failure = False
            job = Mock(state="DONE", error_result={"reason": "backendError"})
            job.result.side_effect = RuntimeError("synthetic BigQuery load failure")
        else:
            rows[destination] = payloads[kind]
            tables[table_id]._properties["etag"] = job_id
            job = Mock(
                state="DONE",
                error_result=None,
                job_id=job_id,
                output_rows=len(rows[destination]),
                started=now,
                ended=now + timedelta(seconds=1),
            )
        jobs[job_id] = job
        return job

    def count(_, statement, parameters, **kwargs):
        table = statement.split("`")[1]
        destination = f"{table}${parameters[0].value:%Y%m%d}" if parameters else table
        return [{"records": len(rows[destination])}]

    client.get_job.side_effect = get_job
    client.get_table.side_effect = lambda name, **kwargs: tables[name]
    client.load_table_from_uri.side_effect = load
    monkeypatch.setenv("TAXI_BQ_PREFIX", "nyc_taxi")
    monkeypatch.setattr(warehouse.storage, "Client", Mock())
    monkeypatch.setattr(warehouse, "client_for", lambda _: client)
    monkeypatch.setattr(warehouse, "ensure_table", ensure)
    monkeypatch.setattr(warehouse, "verify_manifest", Mock())
    monkeypatch.setattr(warehouse, "query", count)
    config = SimpleNamespace(project="fixture-project", bucket="fixture-bucket")
    manifest = {
        "source_month": jan.isoformat(),
        "revision": revision,
        "metrics": {"source_rows": 2, "is_quarantined": 0},
        "input_generations": {"reference_sha256": "reference"},
        "objects": {kind: [{"name": kind}] for kind in ("trips", "zones", "quality", "quarantine")},
    }

    checkpoint = tmp_path / "first.json"
    with pytest.raises(RuntimeError, match="synthetic BigQuery load failure"):
        warehouse.load_month(config, manifest, jan, "first", checkpoint)
    first = warehouse.load_month(config, manifest, jan, "first", checkpoint)
    assert client.load_table_from_uri.call_count == 5
    assert first["quarantine"]["job_id"].endswith("_2")
    jobs.clear()  # Job history expired while durable table and local receipt remained.
    assert first == warehouse.load_month(config, manifest, jan, "first", checkpoint)
    assert client.load_table_from_uri.call_count == 5
    destination = f"{trips}$20240101"
    rows[destination] = ("wrong-1", "wrong-2")  # A count-only check could pass this change.
    tables[trips]._properties["etag"] = "out-of-band-update"
    repaired = warehouse.load_month(config, manifest, jan, "first", checkpoint)
    assert repaired["trips"]["job_id"] != first["trips"]["job_id"]
    assert rows[destination] == ("jan-1", "jan-2")
    different = warehouse.load_month(config, manifest, jan, "second", tmp_path / "other.json")
    assert different["trips"]["job_id"] != repaired["trips"]["job_id"]
    assert rows[destination] == ("jan-1", "jan-2")
    assert rows[f"{trips}$20240201"] == february_baseline[f"{trips}$20240201"]
    assert len(set(rows[destination])) == len(rows[destination]) == 2


def test_audit_uses_insert_only_merge_after_job_history_expires(monkeypatch):
    client = Mock(location="us-east1")
    client.get_job.side_effect = NotFound("expired job history")
    dry_run = Mock()
    monkeypatch.setattr(warehouse, "client_for", lambda _: client)
    monkeypatch.setattr(warehouse, "ensure_table", Mock())
    monkeypatch.setattr(warehouse, "query", dry_run)
    report = {
        "run_id": "same-run",
        "source_month": "2024-01-01",
        "stages": {},
        "warehouse": {},
        "finished_at": "2024-03-01T00:00:00+00:00",
        "total_seconds": 10.0,
    }
    config = SimpleNamespace(project="fixture-project")
    warehouse.record_run(config, report)
    warehouse.record_run(config, report)
    warehouse.record_run(config, {**report, "run_id": "different-run"})
    a, b, c = client.query.call_args_list
    assert a.kwargs["job_id"] == b.kwargs["job_id"] != c.kwargs["job_id"]
    sql = a.args[0].lower()
    assert "when not matched then insert" in sql and "when matched" not in sql
    assert a.kwargs["job_config"].maximum_bytes_billed == 5_000_000_000
    assert a.kwargs["job_config"].query_parameters[0].value == "same-run"
    assert dry_run.call_count == 3
