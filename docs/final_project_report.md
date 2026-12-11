# Delivery report

The platform processed January and February 2024 NYC Yellow Taxi records through immutable GCS Bronze, local PySpark, reconciled GCS Silver, partitioned BigQuery staging, and a dbt fact, six dimensions and Gold marts. The February cloud run completed all 12 tasks in local Airflow after recovering from a workspace permissions failure. [Architecture](architecture.md) · [Implementation tracker](implementation_tracker.md)

## Validated results

| Metric | January 2024 | February 2024 |
|---|---:|---:|
| Source, Silver, BigQuery staging and fact rows | 2,964,624 | 3,007,526 |
| Demand-eligible records in Gold | 2,964,606 | 3,007,511 |
| Flagged source records | 210,280 | 255,013 |
| Quarantined source records | 90 | 34 |
| Recorded charges | $79,455,941.50 | $80,073,233.72 |
| Average recorded fare | $18.18 | $18.05 |
| Average eligible distance | 3.29 mi | 3.22 mi |
| Average eligible duration | 15.60 min | 15.97 min |
| Peak hour in New York | 18:00, 212,788 pickups | 18:00, 224,885 pickups |
| Leading pickup zone | JFK Airport, 145,240 | Midtown Center, 147,086 |

February had 8.44% more demand-eligible records per calendar day than January, accounting for the different month lengths. Among zones with official polygons, Upper East Side South to Upper East Side North was the leading route in both months, with 21,883 January and 21,024 February records. The data captures recorded Yellow Taxi activity. It cannot estimate waiting passengers, empty cruising, driver earnings or the effect of allocation changes. [Metric definitions](data_dictionary.md)

Both months reconciled after the February incremental build. The fact held 5,972,150 rows and Gold counted 5,972,117 eligible trips and $159,529,175.22 in recorded charges. Combined weighted averages were $18.11 fare, 3.26 miles and 15.79 minutes. Across the source rows, 465,293 were flagged and 124 were quarantined. February retained both records in one duplicate candidate group. [Quality results](data_quality_findings.md)

## Verification and resource use

The current regression suite passed 40 tests across Windows, Spark and Airflow. Hosted CI passed all four jobs and recorded 66 pytest passes across overlapping suites. The retained baseline has 196 successes across regression tests, cloud integrity, dbt and KPI checks, including 66 warehouse dbt data tests. Adding the 12 saved same-ID checks and 20 new independent KPI comparisons gives 334 successful test and check executions across these reported suites. The sum counts repeated executions across versions and environments. It excludes build, lint, hash and offline report checks. [Testing report](testing_report.md) · [Idempotency report](testing_report.md#idempotency-verification) · [Hosted CI](https://github.com/vishusinghsohi/nyc-taxi-data-pipeline/actions/runs/48687787984)

February took 17 min 6 s from the initial Airflow run start through success, including the retry and scheduler overhead. Spark processing recorded 239.095 s, Silver publication recorded 149.149 s, the BigQuery trip load took 5.176 s of service time, and the benchmark query took 1.032 s. The two processed months occupy about 0.86 GiB in Bronze and Silver and 6.11 GiB of reported BigQuery table data. [Benchmarks](performance_report.md) · [Security and cost](security_and_cost.md)

The post-change January retry completed in 1.999 seconds and preserved the candidate and report. An independent January run completed in 534.317 seconds after resolving an isolated container hostname problem. The full validation used the retained cloud evidence. No new GCP costs were incurred by query or write execution. [Failure and recovery evidence](testing_report.md#failure-recovery-verification)

## Repository deliverables

- `src/` contains ingestion, schema validation, Spark processing, Silver publication, BigQuery loads, orchestration entry points and query benchmarking.
- `tests/`, `pyproject.toml`, Docker and Compose, and `.github/workflows/ci.yml` cover local verification and the hosted CI definition.
- `dbt/` contains the staging models, fact, six dimensions, Gold marts, serving views, lineage and data tests.
- `powerbi/` contains the five-page PBIP, Power Query, DAX, the report theme, static validation and the official TLC boundary converter.
- `docs/` contains diagrams, setup, recovery, evidence, cost, a real-trip walkthrough and interview preparation.

The local commit history starts with `b6d2c83` for ingestion and `5dde972` for the Spark, BigQuery, dbt and Airflow platform. The delivery documentation follows those commits. [Local setup](local_setup.md) · [Full cloud commands](cloud_setup.md) · [Airflow commands](airflow_guide.md)

## Release readiness

| Environment | Decision | Evidence or blocker |
|---|---|---|
| Local development | PASS | Cached full-month pipeline, recovery fixtures, local setup and Docker builds verified. |
| Cloud batch processing | CONDITIONAL | The historical two-month pipeline and data checks passed. Replay the changed warehouse checkpoint and audit paths before relying on them in cloud operations. |
| Automated orchestration | PASS for local operation | DAG dependencies, two retries, one active run, no catchup and a three-month lag verified. Unattended cloud activation and operating controls remain pending. |
| Business intelligence | PASS for offline model, BLOCKED for release | The portable PBIP preserves the five pages and adds the packaged Shape Map. Desktop refresh, values, visual interactions, analysis timings and screenshots still need verification. |
| Recruiter portfolio | PASS for private review | Architecture, working pipeline, editable report and hosted CI evidence are available in the approved private repository. Recruiter access can be granted separately. [Private repository](https://github.com/vishusinghsohi/nyc-taxi-data-pipeline) |
| General production | BLOCKED | Requires changed-path cloud verification, current least-privilege and billing review, monitoring and recovery exercises, and production operating ownership. |

[Power BI setup and acceptance](power_bi_guide.md) · [Component statuses](implementation_tracker.md)

## Resume bullets

- Built a monthly NYC TLC batch pipeline using Python, Docker, GCS, PySpark, BigQuery, dbt Core and Airflow. Reconciled 5.97 million January and February 2024 source records across Silver and the warehouse fact.
- Implemented conditional cloud publication, deterministic trip identities and retry-safe warehouse checkpoints. Verified logical equality across 2.96 million January rows from independent Spark executions and passed 40 regression tests.
- Modeled a BigQuery star schema and Gold reporting layer. Independently reproduced 20 saved KPI checks, including 5.97 million eligible recorded trips and $159.53 million in recorded passenger charges, and prepared an editable five-page Power BI project.
