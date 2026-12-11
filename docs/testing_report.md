# Test report

## Current acceptance

| Check | Result |
|---|---|
| Current regression suite | **PASS**. Windows Python 37 passed in 6.29 s. Spark in the Java 17 processing image 2 passed in 55.68 s. Airflow DAG validation 1 passed in 9.15 s. The 40 tests include 11 added recovery and idempotency cases. |
| Build, parse and source checks | **PASS**. Python dependency consistency, Ruff lint and format, offline dbt parse, local and cloud-overlay Compose validation, and the ingestion, processing and Airflow builds. Cached local builds and a fresh hosted build passed. Base images are pinned by digest and the GCS connector has a verified checksum. Full transitive dependency locking remains open. |
| Git and workflow | **PASS**. Local actionlint, redacted Git history scan and all four hosted jobs passed on `8de47cc`. Hosted pytest runs recorded 26 Python passes, 39 Spark and pipeline passes, and one Airflow pass. The hosted dependency audit reported no known vulnerabilities and the history scan found no leaks. [Hosted workflow result](https://github.com/vishusinghsohi/nyc-taxi-data-pipeline/actions/runs/48687787984) |
| Local idempotency and recovery | **PASS**. Same-run reuse, full independent January logical equivalence and controlled failure fixtures. New warehouse and audit implementation remains **BLOCKED** for a live replay. |
| Power BI | **PASS** for the static five-page project, 14 Import tables, 16 relationships, 28 DAX measures, 56 visual definitions, synchronized Month slicers and the 263-shape resource. Desktop refresh, rendering, runtime interactions and performance remain **BLOCKED** in this environment. |

Evidence for this validation is under `.runtime/acceptance`, `.runtime/idempotency` and `.runtime/reconciliation`. The prior 196 passed checks are retained, including 66 warehouse dbt data tests. The changed Gold audit view parsed locally. Its updated timestamp behavior has no live test result yet. [Idempotency report](idempotency_report.md) · [Failure recovery report](failure_recovery_report.md)

## Independent reconciliation

Arrow read the actual January and February TLC and Silver Parquet rather than deriving results from stored counts. It compared every supported normalized source field with the original physical row, checked the complete sequence of source row numbers, and rebuilt the expected technical trip IDs using the file digest. It independently checked timezone conversion, elapsed time, reference joins, demand, distance and duration eligibility, quarantine, signed fares and quality flags. It rebuilt 6,032 SHA-256 record fingerprints from a deterministic sample using independently serialized raw rows. The same-month January candidate comparison checked every stored fingerprint and duplicate flag across two separate Spark runs.

The independent calculation used integer cents for financial totals, weighted denominators for averages, and pickup time and zone groupings for demand. Twenty comparisons matched the retained Gold KPI results. Money, keys, counts and the two-candidate logical comparison were exact. Floating-point averages matched within `1e-8`, and the fingerprint recomputation was sampled. An independent lookup of February's two flagged duplicate source rows confirmed identical raw records. Saved warehouse evidence supports Bronze object integrity, Silver manifest integrity, BigQuery staging and Core counts, dbt key and rule tests, an individually traced trip, and Gold aggregates. A live row-level staging-to-Core comparison, exhaustive independent fingerprint recomputation, warehouse payment-label revalidation and a post-change cloud rerun remain open. [Data dictionary](data_dictionary.md) · [Star schema](star_schema.md)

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
