# Airflow operations

```powershell
docker compose --profile jobs build airflow
docker compose up -d --wait airflow
docker compose exec airflow airflow dags list-import-errors --local
docker compose exec airflow airflow dags unpause nyc_taxi_monthly
```

Open http://localhost:8080. Airflow SimpleAuth Manager stores its generated password under the Airflow home volume. From the DAG's **Trigger** form, enter `2024-02` for `source_month` and `local` for `mode`. Start with the cloud Compose override and enter `cloud` to run the warehouse stages. Historical runs use one explicit month per trigger. For date-based Airflow backfills, set the max active run count to one and use the schedule lag to map interval end dates to source months.

The DAG starts paused. When unpaused, it schedules at 08:00 New York time on the 15th. TLC reports a typical two-month publishing delay. The default lag is three months to allow variation. `TAXI_SCHEDULE_LAG_MONTHS` accepts 2 through 12. Set `TAXI_AIRFLOW_SCHEDULE_ENABLED=false` before starting Compose to permit manual runs only. For scheduled cloud runs, set `TAXI_AIRFLOW_MODE=cloud` and start Airflow with the cloud Compose override. [TLC publication notes](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)

The local standalone instance uses SQLite, one LocalExecutor worker and a loopback-only API port. Twelve tasks run in order with two retries, a five-minute initial delay, exponential backoff capped at 20 minutes, and a 50-minute execution timeout per attempt. Catchup is disabled, and one active DAG run and task are allowed. A failed stage blocks dependent tasks. Inspect the task log and clear the failed task after correcting the cause. Airflow stores marked candidates and reports in the named volume under `/opt/airflow/taxi-runs`. Copy the reports out with `docker compose cp airflow:/opt/airflow/taxi-runs ./data/airflow-runs-export`. Coordinate access so a CLI run cannot overlap Airflow writes in the same namespace. [Pipeline workflow](pipeline_workflow.md) · [Failure recovery](testing_report.md#failure-recovery-verification)
