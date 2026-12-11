# Test report

## Current acceptance

| Check | Result |
|---|---|
| Current regression suite | **PASS**. Windows Python 37 passed in 6.29 s. Spark in the Java 17 processing image 2 passed in 55.68 s. Airflow DAG validation 1 passed in 9.15 s. The 40 tests include 11 added recovery and idempotency cases. |
| Build, parse and source checks | **PASS**. Python dependency consistency, Ruff lint and format, offline dbt parse, local and cloud-overlay Compose validation, and the ingestion, processing and Airflow builds. Cached local builds and a fresh hosted build passed. Base images are pinned by digest and the GCS connector has a verified checksum. Full transitive dependency locking remains open. |
| Git and workflow | **PASS**. Local actionlint, redacted Git history scan and all four hosted jobs passed on `8de47cc`. Hosted pytest runs recorded 26 Python passes, 39 Spark and pipeline passes, and one Airflow pass. The hosted dependency audit reported no known vulnerabilities and the history scan found no leaks. [Hosted workflow result](https://github.com/vishusinghsohi/nyc-taxi-data-pipeline/actions/runs/48687787984) |
| Local idempotency and recovery | **PASS**. Same-run reuse, full independent January logical equivalence and controlled failure fixtures. New warehouse and audit implementation remains **BLOCKED** for a live replay. |
| Power BI | **PASS** for the static five-page project, 14 Import tables, 16 relationships, 28 DAX measures, 56 visual definitions, synchronized Month slicers and the 263-shape resource. Desktop refresh, rendering, runtime interactions and performance remain **BLOCKED** in this environment. |

Evidence for this validation is under `.runtime/acceptance`, `.runtime/idempotency` and `.runtime/reconciliation`. The prior 196 passed checks are retained, including 66 warehouse dbt data tests. The changed Gold audit view parsed locally. Its updated timestamp behavior has no live test result yet. [Idempotency report](#idempotency-verification) · [Failure recovery report](#failure-recovery-verification)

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

## Idempotency verification

The January local, Bronze fixture, Silver fixture and warehouse fixture checks passed. Live warehouse and audit replay on the changed implementation remain **BLOCKED**. The cloud results below use the retained evidence selected for this review. The validated January and February warehouse partitions were left in place.

| Check | Expected result | Observed result | Assessment |
|---|---|---|---|
| 10.5.3 Same local run ID | Reuse the candidate, inputs, and report with no new candidate | All 12 original assertions passed for `8f88443e-b5eb-4322-8824-2bbf7763a32a`. The post-change retry reused `candidate-bo1ge4je` and revision `v1-c4d59da7bbc8abaeeeb1-1a99e105092230f8`. All 17 raw and Parquet file SHA-256 digests and the report and candidate metadata matched. | PASS |
| 10.5.4 Different local run ID | Produce the same logical data and technical identities | `verification-2024-01-fresh-dec10` matched all 2,964,624 trip rows and every trip column, including source row numbers, fingerprints and all flags. Quarantine, zones and deterministic quality fields also matched. The old and new Spark application IDs differed. | PASS |
| 10.5.5 Bronze | Reuse verified bytes and reject any conflict | Retained evidence passed integrity for the two source objects and shared lookup. Tests cover existing objects, conditional creation, creation races and conflicting bytes. Client reuse skips uploads after size and CRC32C match, and checks SHA-256 when present. | PASS for retained integrity and fixtures |
| 10.5.6 Silver | Commit one immutable manifest per revision and recover incomplete publication | Retained evidence verified 30 object references. Fixtures preserved existing generations, recovered from an interrupted upload, rejected changed object generations and incomplete manifests, and deterministically interleaved two publishers. One manifest won. The losing fixture left three unreferenced objects. | PASS for retained integrity and fixtures. Live orphan inventory pending. |
| 10.5.7 BigQuery | Replace only the selected partition, recover lost or failed jobs, preserve schema and counts | The fixture retried a terminal load failure, reused a valid checkpoint after job history expired, replaced a stale destination with the same row count, and kept a distinct run distinguishable. It exercised four destinations and checked load dispositions, model schemas, identities and adjacent month data. | PASS in fixtures. Live replay BLOCKED. |
| 10.5.8 Cross-month isolation | January replay preserves February content and metadata | Saved warehouse results show both months after the February build. The January overwrite fixture preserved February exactly. Full February before/after counts, identities, quality, financial aggregates, partition metadata and content fingerprints still need a live January replay. | BLOCKED for live verification |
| 10.5.9 Audit | Preserve one success per month and run ID while separating distinct run IDs | Failure fixture recovered with identical pending audit payload. Warehouse tests checked the run key, budget cap, insert-only `MERGE` and historical job lookup loss. The Gold definition requires successful dbt Core, Core-test and Gold stages for a timestamp. Existing audit rows and the changed Gold view still require live verification. | PASS in fixtures. Live replay BLOCKED. |

### Timings and evidence

| Measurement | Seconds | Source |
|---|---:|---|
| Original January local report elapsed | 274.659 | Preserved report |
| Original same-ID retry wall clock | 6.476 | Saved host timer |
| Post-change same-ID retry wall clock | 1.999 | Host timer, excluding subsequent file hashing |
| Independent January run wall clock after loopback fix | 534.317 | Docker CLI timer |
| Independent Spark transformation | 513.664 | Spark metrics |
| Independent January run report elapsed | 565.223 | First initialization through successful report creation, including the interruption and restart gap |
| January cloud report elapsed | 214,917.315 | Dec 8 06:20:43 UTC through Dec 10 18:02:40 UTC |
| Last recorded successful January cloud stage timings | 181.075 | Sum of the 11 saved stage durations before reporting |
| Initial January cloud Spark processing | 631.737 | Spark candidate metrics from the earlier attempt |

The January cloud report spans about 59 hours and 42 minutes. Individual stages were replaced or reused as work resumed across sessions. The 181.075-second sum measures the latest saved stage executions. The original Spark work and other earlier attempts also consumed processing time. The logs establish the recovery gaps and selected stage durations, while active time across all attempts remains incomplete.

Local evidence is under `.runtime/idempotency`, `.runtime/reconciliation` and `.runtime/acceptance`. The preserved checkpoint contains `candidate-before.json`, `report-before.json`, `execution.log` and `summary.json`. The independent January directory retains the failed startup and successful retry logs and separate wall-clock records.

The retained Bronze generation and input digests are recorded per month in `.runtime/reconciliation/retained-cloud-manifests.json`. The January upload log lists 15 Silver shards. All 15 names, sizes and generations matched committed manifest entries. This comparison covers logged uploads and cannot establish a complete inventory of unreferenced objects.

### Warehouse and audit guarantees

The staging checkpoint stores the destination, revision, table ETag and modification timestamp after reconciliation. A matching receipt can survive expired job metadata. A distinct run or changed table version derives a new deterministic job ID, and a lost receipt can safely repeat an atomic `WRITE_TRUNCATE` on the same partition. Table metadata covers the whole table, so activity in another month can force a conservative reload of the selected month. Zones are a shared reference table. The staging, Core and Gold writes are separate commits. Use one cloud writer for the same data namespace, including when working outside Airflow. [BigQuery write retry semantics](https://docs.cloud.google.com/bigquery/docs/reliability-intro) · [BigQuery job metadata retention](https://docs.cloud.google.com/bigquery/docs/information-schema-jobs)

The audit uses an insert-only merge keyed by source month and run ID, with a deterministic BigQuery job ID to coordinate concurrent submission. Repeating it after job history expires preserves the original successful row. A pending local file preserves its payload across an ambiguous audit response. `finished_at` marks the first report after all upstream stages succeeded and precedes audit acknowledgment. The latest successful refresh in Gold is the maximum qualifying timestamp for the month. A new run ID records a distinct refresh. Historical duplicate rows, if any, require a separate review.

## Failure recovery verification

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
