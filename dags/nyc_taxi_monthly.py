"""Schedule one conservative TLC publication window at a time."""

import logging
import os
import re
import subprocess
import sys
from datetime import timedelta

import pendulum
from airflow.sdk import DAG, Param, get_current_context, task
from airflow.timetables.trigger import CronTriggerTimetable

from src.stages import STAGES

LOGGER = logging.getLogger(__name__)
NYC = "America/New_York"
SCHEDULE = (
    CronTriggerTimetable("0 8 15 * *", timezone=NYC)
    if os.getenv("TAXI_AIRFLOW_SCHEDULE_ENABLED", "true").lower() == "true"
    else None
)


def processing_period(settings, interval_end, lag_months):
    explicit = settings.get("source_month")
    if explicit:
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", explicit):
            raise ValueError("source_month must be YYYY-MM")
        return explicit
    if not 2 <= lag_months <= 12:
        raise ValueError("TAXI_SCHEDULE_LAG_MONTHS must be between 2 and 12")
    return interval_end.in_timezone(NYC).subtract(months=lag_months).format("YYYY-MM")


def run_stage(stage_name):
    context = get_current_context()
    settings = context["params"]
    interval_end = context.get("data_interval_end") or pendulum.now(NYC)
    period = processing_period(
        settings, interval_end, int(os.getenv("TAXI_SCHEDULE_LAG_MONTHS", "3"))
    )
    mode = settings.get("mode") or os.getenv("TAXI_AIRFLOW_MODE", "local")
    if mode not in {"local", "cloud"}:
        raise ValueError("mode must be local or cloud")
    cmd = [
        os.getenv("TAXI_PIPELINE_PYTHON", sys.executable),
        "-m",
        "src.pipeline",
        stage_name,
        "--year",
        period[:4],
        "--month",
        period[5:],
        "--run-id",
        context["run_id"],
    ]
    if mode == "local":
        cmd.append("--local-only")
    subprocess.run(cmd, check=True)


def log_failure(context):
    LOGGER.error(
        "task_failed dag=%s run=%s task=%s",
        context["dag"].dag_id,
        context["run_id"],
        context["task_instance"].task_id,
    )


with DAG(
    dag_id="nyc_taxi_monthly",
    description="TLC Bronze to Silver, BigQuery and Gold",
    start_date=pendulum.datetime(2024, 4, 15, tz=NYC),
    schedule=SCHEDULE,
    catchup=False,
    max_active_runs=1,
    max_active_tasks=1,
    params={
        "source_month": Param(None, type=["null", "string"], pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
        "mode": Param(None, type=["null", "string"], enum=[None, "local", "cloud"]),
    },
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=5),
        "retry_exponential_backoff": True,
        "max_retry_delay": timedelta(minutes=20),
        "execution_timeout": timedelta(minutes=50),
        "on_failure_callback": log_failure,
    },
    tags=["nyc", "taxi", "monthly"],
) as dag:
    tasks = [task(task_id=stage, do_xcom_push=False)(run_stage)(stage) for stage in STAGES]
    for previous, current in zip(tasks, tasks[1:]):
        previous >> current
