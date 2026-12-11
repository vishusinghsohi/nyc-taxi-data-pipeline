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

The pre-Phase 12 January retry completed in 1.999 seconds and preserved the candidate and report. An independent January run completed in 534.317 seconds after resolving an isolated container hostname problem. That review reused retained cloud evidence. The subsequent live replay and its usage are recorded below. [Failure and recovery evidence](testing_report.md#failure-recovery-verification)

## Repository deliverables

- `src/` contains ingestion, schema validation, Spark processing, Silver publication, BigQuery loads, orchestration entry points and query benchmarking.
- `tests/`, `pyproject.toml`, Docker and Compose, and `.github/workflows/ci.yml` cover local verification and the hosted CI definition.
- `dbt/` contains the staging models, fact, six dimensions, Gold marts, serving views, lineage and data tests.
- `powerbi/` contains the five-page PBIX, Power Query, DAX, the report theme, a standalone map and the official TLC boundary converter.
- `docs/` contains diagrams, setup, recovery, evidence, cost, a real-trip walkthrough and interview preparation.

The local commit history starts with `b6d2c83` for ingestion and `5dde972` for the Spark, BigQuery, dbt and Airflow platform. The delivery documentation follows those commits. [Local setup](local_setup.md) · [Full cloud commands](cloud_setup.md) · [Airflow commands](airflow_guide.md)

## Release readiness

| Environment | Decision | Evidence or blocker |
|---|---|---|
| Local development | PASS | Cached full-month pipeline, recovery fixtures, local setup and Docker builds verified. |
| Cloud batch processing | PASS for isolated acceptance | The live January warehouse replay passed checkpoint recovery, monthly replacement and reconciliation. February and both original months were preserved. |
| Automated orchestration | PASS for local operation | DAG dependencies, two retries, one active run, no catchup and a three-month lag verified. Unattended cloud activation and operating controls remain pending. |
| Business intelligence | PASS for offline model, BLOCKED for Desktop sign-off | The PBIX preserves the five pages and the packaged Shape Map. Desktop refresh, rendered values, visual interactions, analysis timings and screenshots still need verification. |
| Recruiter portfolio | PASS for private review | Architecture, working pipeline, editable report and hosted CI evidence are available in the approved private repository. Recruiter access can be granted separately. [Private repository](https://github.com/vishusinghsohi/nyc-taxi-data-pipeline) |
| General production | BLOCKED | Requires least-privilege workload access, billing alerts, image vulnerability triage, monitoring, independent recovery exercises and production operating ownership. |

[Power BI setup and acceptance](power_bi_guide.md) · [Component statuses](implementation_tracker.md)

## Resume bullets

- Built a monthly NYC TLC batch pipeline using Python, Docker, GCS, PySpark, BigQuery, dbt Core and Airflow. Reconciled 5.97 million January and February 2024 source records across Silver and the warehouse fact.
- Implemented conditional cloud publication, deterministic trip identities and retry-safe warehouse checkpoints. Verified logical equality across 2.96 million January rows from independent Spark executions and passed 40 regression tests.
- Modeled a BigQuery star schema and Gold reporting layer. Independently reproduced 20 saved KPI checks, including 5.97 million eligible recorded trips and $159.53 million in recorded passenger charges, and prepared an editable five-page Power BI project.
- Replayed the hardened BigQuery load and audit paths in an isolated warehouse. Verified same-ID reuse, recovery from a stale receipt, February partition preservation, and zero trip content or payment-key discrepancies across 5.97 million rows.

## Phase 12 final cloud and portfolio acceptance

### Checkpoint decisions

| Checkpoint | Result | Basis |
|---|---|---|
| Cloud configuration and storage inventory | PASS | Live Billing, Service Usage, IAM, GCS and BigQuery metadata checks. Budget and least-privilege gaps are listed separately. |
| Billing budgets, alerts and actual account charges | BLOCKED | Billing is enabled and the linked account is open. The Cloud Billing Budgets API is disabled, and the evidence contains no budget configuration, alert-delivery proof or invoice. |
| IAM least privilege and recoverable storage | PARTIALLY COMPLETE | Live grants inspected, including one project owner, inherited bucket permissions and project-group dataset grants. Dedicated least-privilege workload identity and a storage recovery policy still need owner review. |
| Bronze integrity and Silver manifest reuse | PASS | Confirmed original generations and source hashes, exercised the production publish function against its existing immutable manifest, and verified storage metadata again after replay. |
| Same-ID retry, stale receipt recovery and different-ID replacement | PASS | BigQuery load jobs and saved receipts confirmed all three branches. |
| Original month and isolated February preservation | PASS | Original snapshot equality, including 32 table versions. Isolated February content and partition metadata were identical. |
| Independent row reconciliation and payment mapping | PASS | Actual BigQuery compared 5,972,150 rows per namespace. Counts, identity, mapped keys and compared content matched for both months. |
| Isolated January Gold equality | PASS | Rounded KPIs and all 20,370 daily mart keys matched. Two FLOAT64 aggregates required the tolerance described below. |
| dbt models and data tests | PASS | 27 January models built and all 66 January and February tests passed on BigQuery. |
| Audit uniqueness and incomplete-run behavior | PASS | Real audit writes with an injected incomplete-stage condition. One record per successful run ID, zero for the incomplete run, and no movement of the success timestamp. |
| Full live Airflow and Spark rerun | NOT STARTED | Phase 12 reused verified Silver. Retained evidence covers a previous real February cloud Airflow run and independent local January Spark runs. |
| Concurrent writers and failures between independent commits | NOT STARTED | The run used a single writer and exercised a stale receipt and an incomplete stage. |
| Power BI definition and BigQuery source resolution | PASS | Static structure and 14 Import sources checked. |
| Power BI Desktop acceptance and screenshots | BLOCKED | Native app launched, but Desktop accessibility and screen capture were unavailable. Use the [Desktop checklist](power_bi_guide.md#phase-12-manual-desktop-checklist). |
| Power BI Service publishing and public GitHub visibility | NOT STARTED | The report is delivered as PBIX and GitHub remains private. |
| Original data and separate SupportIQ stack | PASS | Original taxi cloud evidence matched before and after. A final read-only Docker inspection confirmed all three SupportIQ containers running with their prior start times and zero restarts. |
| Canonical synchronization and hosted CI | PASS | Private repository, sanitized append-only release, verified Git trees and four successful hosted jobs. |
| Container and dependency hardening | PARTIALLY COMPLETE | Available updates applied and all three images scanned. Dependency and secret checks passed. OS and bundled Java findings remain. |

### Live replay and recovery

The BigQuery acceptance window started at `2026-12-11 01:42:43 UTC`. Eleven temporary table clones used four `nyc_taxi_acceptance_*` datasets in `us-east1` with 72-hour default table expiry. The originals supplied read-only baselines. For the GCS check, the pinned Silver manifests supplied source SHA-256 values for comparison against the original TLC bytes. The older Bronze objects expose size, generation and CRC32C. A second inventory confirmed all three Bronze generations, the two original manifest hashes and generations, and all 30 referenced Silver objects remained unchanged. The read-only listing found zero orphan candidates.

| Original GCS object | Generation | Identity evidence |
|---|---:|---|
| January Bronze Yellow Taxi Parquet | 1795556504289176 | `c4d59da7bbc8abaeeeb1727947ee93d9891a71acb42854bd80db1571b2030510` |
| February Bronze Yellow Taxi Parquet | 1795560809155745 | `c76c43c18c6c6664080dd920baab4928988d5786a6b65980792ca7cd796f9f20` |
| Shared Bronze zone lookup | 1795559046809701 | `1a99e105092230f8620f301edcca7f80d3080642ff404d28ed957d3fa222c8ed` |
| January Silver manifest | 1796738296460912 | `6b7681aa11dbef0f4c2aef23e15dcfeb4cb44682ad9a1d36b10400ac12da8363` |
| February Silver manifest | 1796926590995263 | `44ce4a392faa576b4cb586ce3fcfe948b929f49dd0abca63b6a9b210b190a1c5` |

The replay called the hardened warehouse function on the existing January Silver. The saved trip, zone, quality and quarantine checkpoints all reused their original jobs with the same run ID. A description edit to the isolated trip table deliberately made its receipt stale and forced another job. A distinct run ID then replaced the same monthly partition with its own job. Each trip load had 2,964,624 rows.

| Run or condition | BigQuery trip load job | BigQuery service time | Client stage time |
|---|---|---:|---:|
| Initial `phase12-jan-2024` | `nyc_tlc_01453034b89311306932ef2488938722_1` | 8.309 s | 14.983 s |
| Same valid run ID | Reused `nyc_tlc_01453034b89311306932ef2488938722_1` | No new job | See load log for retry timing |
| Stale receipt recovery | `nyc_tlc_fc55bf23b89f092986f3f681fda032e9_1` | 7.294 s | 20.781 s |
| `phase12-jan-2024-different` | `nyc_tlc_d9bb287d1fda722d88a45a761b04199e_1` | 6.758 s | 12.743 s |

The original snapshot matched before and after on 32 table versions and ETags, partition metadata, recorded audit runs, and queried content and Gold metrics. The isolated February partition metadata and fingerprints matched throughout. January rebuilt with matching reviewed fingerprints except for `mart_daily_performance`. A separate full join completed in 0.639 seconds and matched all 20,370 keys, with zero missing keys, non-FLOAT column differences or FLOAT null mismatches. There were 7,885 distance differences of at most `1.3096723705530167e-10` and 8,413 duration differences of at most `7.275957614183426e-10`. These are consistent with FLOAT64 aggregation order and within the comparison tolerance of `1e-8`. The exact binary fingerprint for that mart differed.

An independent BigQuery full join compared normalized staging and Core business columns for every trip in both namespaces. Each namespace matched all 2,964,624 January and 3,007,526 February distinct IDs with zero unmatched IDs, content differences or payment-key mismatches. January and February comparisons took 1.908 s and 1.917 s in the original warehouse and 1.885 s and 1.893 s in the isolate. All eight payment dimension labels matched. January retained 37,448 negative fares totaling −$714,257.24 and 35,504 negative charges totaling −$893,379.04. February retained 40,655 negative fares totaling −$738,537.10 and 36,080 negative charges totaling −$919,232.51. The Gold volumes, charges, rounded weighted averages and peaks matched the figures in [Validated results](#validated-results).

| dbt invocation on BigQuery | Executed | Duration |
|---|---|---:|
| January Core build | 9 models passed | 33.67 s |
| January Core tests | 32 passed | 24.94 s |
| January Gold build and test | 18 models and 1 test passed | 30.27 s |
| February Core and Gold tests | 33 passed | 28.92 s |

The live audit MERGE kept one row for each successful run ID. A duplicate audit request retained a single row. To exercise the failure guard, the runner marked `test_dbt` incomplete locally and called the same report entry point. It refused the audit write, and real BigQuery reads confirmed zero rows for `phase12-incomplete` and an unchanged Gold latest-success value of `2026-12-11 01:53:42.654812 UTC`. The injection did not intentionally break a remote dbt model. GCS publication, the monthly warehouse loads, dbt and the audit update commit independently. Cross-process concurrent writers and atomic rollback across stages remain outside the tested behavior. Serialize monthly writers and verify the final receipt and audit state when recovering. [Recovery procedures](troubleshooting.md)

### Usage, access and evidence

BigQuery recorded 47,262,466,048 billed bytes (44.0166015625 GiB) across 190 completed acceptance query jobs. The cumulative limit was 80 GiB and the per-query ceiling was 5,000,000,000 bytes. At $6.25 per TiB, those billed bytes correspond to about $0.269 USD for queries before free usage or account adjustments. The $0.75 approved validation ceiling also covered temporary tables and a single possible Power BI Import refresh. The Cloud Storage metadata inspection had its own $0.05 approval. Request costs, temporary clone storage and account invoice totals were unavailable. The Desktop refresh did not run. [BigQuery pricing](https://cloud.google.com/bigquery/pricing) · [Cloud Storage pricing](https://cloud.google.com/storage/pricing)

The live bucket has uniform bucket-level access and public access prevention. It reported soft delete disabled and no retention or lifecycle policy. The original bucket contained 100,323,256 Bronze bytes and 822,786,873 Silver bytes. Original BigQuery table metadata reported 6,565,663,388 logical bytes. Budget alerts remain unverified and no IAM or cloud security configuration was changed. [Cloud access, billing and recovery controls](security_and_cost.md)

Raw receipts remain local under `.runtime/phase12/`. For GCS see `cloud-metadata.json` and `gcs-after.json`. For replay and integrity see `original-before.json`, `original-after.json`, `isolated-before.json`, `isolated-after.json`, `before-after-verdict.json`, `real-load-receipts.json`, `query-january-daily-mart-delta.json` and `exact-row-level-reconciliation.json`. Test evidence is in `acceptance-dbt.log`, `audit-verification.json` and `incomplete-stage-refusal.json`. Costs and account checks are in `usage.json`, `gcloud-billing.json`, `billing-open.json` and `project-iam-summarized.json`.

The SupportIQ frontend, backend and PostgreSQL containers kept their December 10, 2026, 23:20:52 UTC start times and zero restarts. Both backend and PostgreSQL reported healthy. Frontend was running. No actions targeted that application. This is container-status evidence in `.runtime/phase12/supportiq-status.txt`.

### Power BI acceptance

Offline checks passed for five named pages, 14 tables, 16 relationships, 28 DAX formulas, 56 visuals and 263 packaged boundary features. A BigQuery dry run covered all 14 Import queries at 39,090,806 estimated processed bytes. The largest individual estimate was 16,692,600 bytes for Routes. Desktop automation reached the native window but could not read or capture it. The Warehouse figures are verified. Desktop refresh, slicer sync, the geographic map, route interactions, weighted measures, quality cards, timestamps, rendered page checks, Performance Analyzer and screenshots still require the interactive checklist. [Power BI Desktop acceptance checklist](power_bi_guide.md#phase-12-manual-desktop-checklist)

### Private release and next actions

The private repository uses `main` and a sanitized history. At the start of Phase 12, local `4370aff5a29ea7163bc741666c01ce8cbaa20ef3` and published `be25afa2d2e4d295debfd0a14a7a9b77940cbe88` both resolved to tree `267e1293a27dab8c763790e9b1ea7b295caa3ede`. The Phase 12 release appended sanitized commits to private `main` through a separate release checkout. Published authors and committers use a GitHub noreply identity. History and the earlier successful hosted CI run were preserved. Future changes should start from private `main` in the canonical release checkout. Review file changes, scan staged content and published history, push normally, and verify the resulting tree and hosted workflow. [Release procedure](local_setup.md#private-github-release-workflow) · [Private repository](https://github.com/vishusinghsohi/nyc-taxi-data-pipeline)

The first Phase 12 hosted run failed while fetching an inherited MariaDB APT repository. The next build succeeded using the signed Debian archives, then the advisory scanner filled the runner's disk while exporting an image. The follow-up keeps the smoke tests ahead of scans, discards unused BuildKit cache only on the disposable hosted runner, and leaves scanner findings advisory. [Mirror failure](https://github.com/vishusinghsohi/nyc-taxi-data-pipeline/actions/runs/48693894784) · [Runner disk failure](https://github.com/vishusinghsohi/nyc-taxi-data-pipeline/actions/runs/48694596175)

The final hosted implementation commit is `1b2aff58ee64fcf330c3e557cd90db7740977841`, corresponding to original-checkout commit `0c5946d3731c619cb958537a68f116c8441e29fa`. All four hosted jobs passed. The container job took approximately 8 min 33 s, including building three images, running both CLI entry points and Airflow, and completing all three Grype scans. [Final workflow run 48873077394](https://github.com/vishusinghsohi/nyc-taxi-data-pipeline/actions/runs/48873077394)

| Hosted job | Result | Executed checks |
|---|---|---|
| Python | PASS | Package consistency, Ruff lint and format, Power BI definition, 26 pytest passes in 1.26 s, 2 skipped and 3 deselected. |
| Spark/dbt | PASS | Package consistency, 39 pytest passes in 16.56 s with 1 deselected, and offline dbt parse. |
| Containers/Airflow | PASS | Three Docker builds, two CLI help commands, one Airflow DAG test in 5.26 s and three Grype image scans. |
| Security | PASS | `pip-audit` reported no known pipeline Python dependency vulnerabilities. Gitleaks found zero leaks in 12 sanitized commits. |

The hosted Python suites overlap and the dbt parse is separate from the live warehouse tests. Hosted Grype reported 3 Critical and 66 High matches in ingestion, 10 Critical and 162 High in processing, and 25 Critical and 337 High in Airflow. The findings count packages and copies and require triage before general production deployment. [Scan comparison and remaining risks](security_and_cost.md#phase-12-container-and-build-security)

Phase 12 added `constraints-ingestion.txt` and `constraints-pipeline.txt`. It modified `.dockerignore`, `.github/workflows/ci.yml`, `Dockerfile`, `docker/Dockerfile.airflow`, `README.md` and the existing delivery, implementation, setup, Power BI and security documents under `docs/`. No tracked files were removed. Raw validation receipts and the previous untracked handover remain in the original workspace.

**Private technical portfolio review — PASS.** The repository contains an editable report project, reproducible setup, code, tested recovery procedures, live data verification and resume bullets. **Public portfolio release and Desktop sign-off — BLOCKED** on the requested interactive checks, portfolio screenshots and explicit approval for public visibility. **General production — BLOCKED** on operating and security controls.

1. Complete one approved Power BI Desktop Import refresh, compare the exact KPIs and UTC timestamps, record visual timings, and capture five validated screenshots. [Manual acceptance checklist](power_bi_guide.md#phase-12-manual-desktop-checklist)
2. Have the account owner verify invoice access, billing budgets and alert recipients. Have the project owner review inherited grants, short-lived workload credentials, retention and recovery coverage. [Cloud controls](security_and_cost.md)
3. Triage remaining OS and bundled Java findings against vendor advisories and runtime exposure. Test base-image, Spark and connector changes together before operating unattended. Define monitoring, locking for independent writers, and a recovery exercise covering a failure between commits. [Testing and recovery](testing_report.md)
4. Review screenshots and the private deliverables before approving any change to GitHub visibility or Power BI Service publication.

### Power BI Desktop file release

The report is delivered as [NYC PIPELINE.pbix](../powerbi/NYC%20PIPELINE.pbix). The 3,363,481-byte file passed archive integrity and embedded model inspection. The offline review matched the previous report's five pages and 56 visuals by page and visual type, all 14 Import table expressions, 16 active many-to-one relationships and all 28 DAX formulas. It also matched the packaged theme and map and reproduced both months' KPIs from the imported data. The PBIX contains cached Gold aggregates and cloud resource names. Credential and personal-information pattern checks found no matches in the inspected report definitions, semantic metadata and cached text. CI verifies PBIX archive integrity. Desktop refresh, DAX execution in Desktop and rendered interactions remain separate acceptance steps. [Desktop guide](power_bi_guide.md)
