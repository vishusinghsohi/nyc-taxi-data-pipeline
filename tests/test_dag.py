from pathlib import Path

import pytest

pytestmark = pytest.mark.airflow


def test_dag_import_and_dependencies():
    pytest.importorskip("airflow")
    import pendulum
    from airflow.dag_processing.dagbag import BundleDagBag

    from dags.nyc_taxi_monthly import processing_period
    from src.stages import STAGES

    bundle_path = Path(__file__).resolve().parents[1] / "dags"
    dag_bag = BundleDagBag(bundle_path=bundle_path)
    dag_bag.process_file(str(bundle_path / "nyc_taxi_monthly.py"))
    assert not dag_bag.import_errors
    dag = dag_bag.dags["nyc_taxi_monthly"]
    assert set(dag.task_ids) == set(STAGES)
    assert dag.max_active_runs == 1 and not dag.catchup
    for index, name in enumerate(STAGES):
        expected = {STAGES[index - 1]} if index else set()
        assert dag.get_task(name).upstream_task_ids == expected
        assert dag.get_task(name).retries == 2
    assert processing_period({}, pendulum.datetime(2024, 4, 15, 12, tz="UTC"), 3) == "2024-01"
    assert processing_period({"source_month": "2024-02"}, None, 3) == "2024-02"
    with pytest.raises(ValueError):
        processing_period({"source_month": "2024-13"}, None, 3)
