from unittest.mock import Mock

import pytest
from google.api_core.exceptions import Conflict, NotFound

pytest.importorskip("google.cloud.bigquery")
pytest.importorskip("pyspark")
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
