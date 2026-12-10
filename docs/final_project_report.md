# Delivery report

The platform processed January and February 2024 NYC Yellow Taxi records through immutable GCS Bronze, local PySpark, reconciled GCS Silver, partitioned BigQuery staging, and a dbt fact, six dimensions and Gold marts. The February cloud run completed all 12 tasks in local Airflow after recovering from a workspace permissions failure. [Architecture](architecture.md) · [Implementation tracker](implementation_tracker.md)

## Validated results

| Metric | January 2024 | February 2024 |
|---|---:|---:|
| Source, Silver, BigQuery staging and fact rows | 2,964,624 | 3,007,526 |
| Demand-eligible records in Gold | 2,964,606 | 3,007,511 |
| Recorded charges | $79,455,941.50 | $80,073,233.72 |
| Average recorded fare | $18.18 | $18.05 |
| Average eligible distance | 3.29 mi | 3.22 mi |
| Average eligible duration | 15.60 min | 15.97 min |
| Peak hour in New York | 18:00, 212,788 pickups | 18:00, 224,885 pickups |
| Leading pickup zone | JFK Airport, 145,240 | Midtown Center, 147,086 |

February had 8.44% more demand-eligible records per calendar day than January, accounting for the different month lengths. Among zones with official polygons, Upper East Side South to Upper East Side North was the leading route in both months, with 21,883 January and 21,024 February records. The data captures recorded Yellow Taxi activity. It cannot estimate waiting passengers, empty cruising, driver earnings or the effect of allocation changes. [Metric definitions](data_dictionary.md)

Both months reconciled after the February incremental build. The fact held 5,972,150 records and the relevant Gold marts counted 5,972,117 reportable records. January reproduced its historical quality counts, and February retained both records in one exact-duplicate candidate group. [Quality results](data_quality_findings.md)

## Verification and resource use

The isolated suites passed 29 tests across the pipeline and Airflow containers. Each live month passed 32 dbt Core tests and one Gold reconciliation test. Ruff, dbt parse, actionlint, pip-audit and Gitleaks completed locally. [Testing report](testing_report.md)

February took 17 min 6 s from the initial Airflow run start through success, including the retry and scheduler overhead. Spark processing recorded 239.095 s, Silver publication recorded 149.149 s, the BigQuery trip load took 5.176 s of service time, and the benchmark query took 1.032 s. The two processed months occupy about 0.86 GiB in Bronze and Silver and 6.11 GiB of reported BigQuery table data. [Benchmarks](performance_report.md) · [Security and cost](security_and_cost.md)

## Repository deliverables

- `src/` contains ingestion, schema validation, Spark processing, Silver publication, BigQuery loads, orchestration entry points and query benchmarking.
- `tests/`, `pyproject.toml`, Docker and Compose, and `.github/workflows/ci.yml` cover local verification and the hosted CI definition.
- `dbt/` contains the staging models, fact, six dimensions, Gold marts, serving views, lineage and data tests.
- `powerbi/` contains Power Query, DAX, the report theme and the official TLC boundary converter. The converter verified 263 shape keys.
- `docs/` contains diagrams, setup, recovery, evidence, cost, a real-trip walkthrough and interview preparation.

The local commit history starts with `b6d2c83` for ingestion and `5dde972` for the Spark, BigQuery, dbt and Airflow platform. The delivery documentation follows those commits. [Local setup](local_setup.md) · [Full cloud commands](cloud_setup.md) · [Airflow commands](airflow_guide.md)

## Remaining release work

The data engineering pipeline is ready for a local portfolio demonstration. The Power BI report still needs to be assembled, connected and validated in Desktop. After review, a GitHub remote is needed for hosted Actions and publishing. Budget alert coverage remains unknown because the Billing Budgets API is disabled. The initial two winter months establish a validation baseline. Additional months are needed for seasonal analysis. [Power BI setup](power_bi_guide.md) · [Component statuses](implementation_tracker.md)
