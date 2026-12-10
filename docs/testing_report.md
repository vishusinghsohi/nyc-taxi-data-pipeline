# Test report

## Baseline

Before changes, the two ingestion test files contained no tests. Root collection additionally discovered `src/test_gcs.py`, which contacted GCS at import and failed after a network timeout. The existing January pandas verification and reference inspection ran successfully. The GCS diagnostic now runs explicitly and pytest discovers only `tests/`.

## Local verification

| Check | Executed result |
|---|---|
| Linux pipeline suite | 28 passed in 69.99 seconds, including local HTTP, mocked warehouse tests and Java 17 Spark tests. Spark checked stable identity, exact-row preservation, zone joins and both DST transitions. |
| Windows ingestion and warehouse suite | 26 passed in a separate host run. |
| Airflow 3.4 DAG parser test | 1 passed, covering all 12 task dependencies, retry settings and date selection. |
| Offline dbt parse | Passed with dbt Core 1.12.8 and BigQuery adapter 1.12.5. |
| Ruff lint and formatting | Passed for source, tests, DAG and map converter. |
| Docker | Ingestion, processing and Airflow images built. The ingestion image validated the cached January files. A local-only CLI smoke run reconciled two synthetic records and skipped cloud stages. Airflow passed its health check with zero DAG import errors. |
| Dependency audit | No known vulnerabilities reported for the resolved pipeline requirements by pip-audit. |
| GitHub Actions workflow | Passed local actionlint syntax and workflow checks. No GitHub remote is configured. |
| Secret scan | Gitleaks found no leaks in the scanned local Git history. |
| Power BI boundary file | 263 unique official shape keys matched the TLC lookup. Lookup IDs 264 and 265 have no polygons. |

The ingestion suite covers dynamic names, successful streaming, cache reuse, 429 and 503 with Retry-After, retry exhaustion, 404, interruption cleanup and recovery, corrupt cache repair, cache checksum validation, reference key failures, GCS integrity and conditional writes, and nonzero pipeline exit behavior. Warehouse unit tests check conflict recovery, terminal failure retry and dry-run rejection.

## Live warehouse validation

January preserved all 2,964,624 Bronze rows and February preserved all 3,007,526. BigQuery staging and the fact reconciled with Silver. Each month built nine Core and staging database models, passed 32 Core data tests, built 18 Gold database models and passed Gold reconciliation. An independent query verified that both fact partitions remained intact and Gold counted exactly the demand-eligible rows.

A January rerun reused the existing candidate and BigQuery load jobs. Initial live dbt runs exposed a Windows SQL byte order mark and an empty clustering clause. Both were fixed before the successful builds. February's first Airflow configuration step failed when its UID lacked write access to a sibling service's files. The artifact location moved to the Airflow-owned volume. Airflow retried the task successfully, and all 12 February tasks reached `success`.

Power BI Desktop report assembly and refresh are listed in [the setup guide](power_bi_guide.md).
