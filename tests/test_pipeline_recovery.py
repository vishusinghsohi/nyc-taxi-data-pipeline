import subprocess
from datetime import date
from unittest.mock import Mock

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

pytest.importorskip("google.cloud.bigquery")
pytest.importorskip("pyspark")
from src import pipeline, spark_processing, warehouse  # noqa: E402
from src.stages import STAGES  # noqa: E402


@pytest.fixture
def monthly_run(tmp_path, monkeypatch, trip_file):
    monkeypatch.setenv("TAXI_WORK_DIR", str(tmp_path / "runs"))
    monkeypatch.setenv("TAXI_RAW_DIR", str(tmp_path))
    run = pipeline.MonthlyRun(date(2024, 1, 1), "recovery-test", local_only=True)
    trip_file.rename(run.files[0][1])
    run.files[1][1].write_text("LocationID,Borough,Zone,service_zone\n1,EWR,Airport,EWR\n")
    run.validate_config()
    return run


def test_restart_after_spark_interruption_and_corrupt_candidate(monthly_run, monkeypatch):
    run = monthly_run
    metrics = {"source_rows": 1, "is_quarantined": 0, "unflagged": 1, "is_flagged": 0}

    def process(*args):
        output = args[-2]
        for kind, rows in (("trips", 1), ("quarantine", 0), ("zones", 1), ("quality", 1)):
            folder = output / kind
            folder.mkdir()
            pq.write_table(pa.table({"value": list(range(rows))}), folder / "part-0.parquet")
        return metrics

    def interrupted(*args):
        (args[-2] / "partial").write_bytes(b"incomplete")
        raise RuntimeError("Spark worker interrupted")

    monkeypatch.setattr(spark_processing, "process", interrupted)
    with pytest.raises(RuntimeError, match="Spark worker interrupted"):
        run.execute("transform_spark")
    assert run.state("time_transform_spark")["status"] == "failed"
    assert not list(run.work.glob("candidate*"))

    replacement = pipeline.MonthlyRun(run.period, run.run_id, local_only=True)
    transform = Mock(side_effect=process)
    monkeypatch.setattr(spark_processing, "process", transform)
    replacement.execute("transform_spark")
    first = replacement.state("candidate")
    replacement.execute("transform_spark")
    assert replacement.state("candidate") == first
    assert transform.call_count == 1

    # Valid Parquet, identical row count, different bytes.
    trips = replacement.work / first["directory"] / "trips" / "part-0.parquet"
    pq.write_table(pa.table({"value": [99]}), trips)
    replacement.execute("transform_spark")
    assert replacement.state("candidate")["directory"] != first["directory"]
    replacement.validate_processed()
    assert transform.call_count == 2 and trips.exists()


def test_missing_reference_blocks_spark(monthly_run, monkeypatch):
    monthly_run.files[1][1].unlink()
    transform = Mock()
    monkeypatch.setattr(spark_processing, "process", transform)
    with pytest.raises(FileNotFoundError):
        monthly_run.execute("validate_source")
    assert monthly_run.state("time_validate_source")["status"] == "failed"
    transform.assert_not_called()


@pytest.mark.parametrize("stage", ["transform_dbt", "test_dbt", "refresh_marts"])
def test_dbt_failures_prevent_success_audit(monthly_run, monkeypatch, stage):
    monthly_run.local_only = False
    monkeypatch.setattr(warehouse, "estimate_dbt_input", Mock(return_value=100))
    subprocess_run = Mock(side_effect=subprocess.CalledProcessError(1, "dbt"))
    audit = Mock()
    monkeypatch.setattr(pipeline.subprocess, "run", subprocess_run)
    monkeypatch.setattr(warehouse, "record_run", audit)
    with pytest.raises(subprocess.CalledProcessError):
        monthly_run.execute(stage)
    assert monthly_run.state(f"time_{stage}")["status"] == "failed"
    with pytest.raises(ValueError, match="incomplete stages"):
        monthly_run.generate_report()
    audit.assert_not_called()


def test_audit_failure_retries_same_payload_and_preserves_success(monthly_run, monkeypatch):
    monthly_run.local_only = False
    for stage in STAGES[:-1]:
        monthly_run.save(f"time_{stage}", {"status": "success", "seconds": 1.0})
    monthly_run.save("silver", {"metrics": {"records": 1}})
    monthly_run.save("warehouse", {})
    audit = Mock(side_effect=[RuntimeError("audit response interrupted"), None])
    monkeypatch.setattr(warehouse, "record_run", audit)
    with pytest.raises(RuntimeError, match="audit response interrupted"):
        monthly_run.execute("generate_report")
    pending = monthly_run.state("report_pending")
    assert not (monthly_run.work / "report.json").exists()
    monthly_run.execute("generate_report")
    monthly_run.execute("generate_report")
    assert monthly_run.state("report") == pending
    assert pending["successful_stage_seconds"] == len(STAGES) - 1
    assert [call.args[1] for call in audit.call_args_list] == [pending, pending]
    assert not (monthly_run.work / "report_pending.json").exists()
