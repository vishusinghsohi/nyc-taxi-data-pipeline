# Failure recovery verification

Controlled failures ran against loopback HTTP, temporary Parquet fixtures or mocked cloud APIs. Retained February orchestration evidence includes a real task retry. No fault injection targeted the validated cloud data.

| Scenario | Observed failure and recovery | Evidence |
|---|---|---|
| HTTP 503, HTTP 429 and interrupted body | Retries honored the bounded `Retry-After` setting. Interrupted bodies restarted from byte zero. Exhausting the retry budget left no partial file. | Ingestion tests and timings in `.runtime/acceptance/pytest-local-dev.log` |
| Corrupt source, invalid schema and missing lookup | Validation rejected broken Parquet and missing or incorrectly typed fields. Invalid refresh preserved the prior file. A missing lookup stopped the source stage before Spark. | Ingestion and pipeline fixtures |
| Spark startup and interrupted processing | The isolated full-month container first failed after 8.068 seconds because Java could not resolve its hostname. Providing a loopback hostname restarted the same run and completed in 534.317 seconds. A fixture interrupted a write and confirmed a clean restart. | Fresh January execution and recovery logs |
| Invalid Spark candidate | Same-row-count Parquet replacement failed the stored SHA-256 check. The retry rebuilt into a fresh candidate directory and retained the invalid completed candidate for inspection. | Pipeline recovery fixture |
| Partial Silver upload and GCS permission failure | A synthetic 403 during the second upload left the first object and no manifest. Restoring fixture permission let the retry reuse the first generation and commit all outputs. A race fixture adopted the winner. | Silver tests |
| BigQuery load failure and expired job history | The fixture preserved completed load checkpoints, retried the terminal failure with the next job ID, and reused the confirmed receipt when old job metadata disappeared. | Warehouse tests |
| Query budget violation | A dry-run estimate above the configured cap stopped the request before executing the query. | Warehouse test |
| dbt model, Core test or Gold failure | A synthetic dbt process exit marked its stage failed and prevented a successful audit. Fix the first reported dbt error, then retry from that stage or rerun with the same ID. | Three pipeline fixtures |
| Airflow task retry | In the retained live February run, an artifact-directory permission failure recovered after moving artifacts under the Airflow-owned volume. All 12 tasks then passed. Total DAG elapsed was 1,026.477 seconds and the report recorded 660.361 seconds since successful initialization. | Airflow guide and retained February report |
| Audit response failure | The report stayed pending and the next attempt submitted the same payload. Successful retry committed one local report. The fixture timed the whole scenario at about 0.10 seconds. | Pipeline audit test |

For a failed CLI run, identify `pipeline_failed` or the first failed `pipeline_stage`, inspect the matching `time_<stage>.json` and logs, then rerun the same month and run ID. Preserve the Bronze object generation and inspect any local candidate or Silver manifest before retrying. For a failed Airflow run, inspect the task log and retry or clear the failed task after addressing the cause. A quarantined trip row represents a source-quality condition and remains in the Silver trips and fact datasets. [Pipeline workflow](pipeline_workflow.md) · [Troubleshooting](troubleshooting.md) · [Airflow guide](airflow_guide.md)

The local recovery suite passed. Recovery from an actual abrupt JVM or host termination, cloud fault injection, and the changed live audit path remain pending. Fixture timings describe the recovery tests on this machine. Live service recovery time depends on retry delays, object size, warehouse scheduling and cloud availability.
