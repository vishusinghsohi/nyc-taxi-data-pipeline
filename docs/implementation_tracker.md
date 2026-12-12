# Implementation tracker

**December 11, 2026 · Halifax** — Private review only. The [security and cost review](final_project_report.md#security-and-cost-review) records the evidence, open risks and release decision. Public release requires security sign-off and explicit owner approval.

| Component | Status | Evidence or remaining step |
|---|---|---|
| Repository audit and original exploration | VERIFIED | Baseline inventory, existing January pandas output and raw file metadata checked. |
| Monthly ingestion and recovery | VERIFIED | Fresh January and February transfers, repeated cache checks, HTTP fault tests and conditional storage write tests. |
| Docker and local CLI | VERIFIED | Built ingestion, processing and Airflow images. Ran containerized ingestion, real-data Spark and a local-only pipeline smoke test. |
| GCS Bronze and Silver | VERIFIED | Both Bronze partitions and the zone CSV matched the local inputs. Reconciled Silver manifests name their exact objects and generations. |
| Spark processing and quality | VERIFIED | All 5,972,150 source rows retained; DST and duplicate identity tested. |
| BigQuery and dbt Core | VERIFIED | Both months coexist in the partitioned staging and fact tables. All 32 Core tests passed per month. |
| Gold analytical marts | VERIFIED | 18 database models and the Gold reconciliation test passed per month. Benchmarked both months and traced a real record. |
| Airflow orchestration | VERIFIED | Healthy local deployment, zero import errors, one passing DAG parser test, and all 12 February tasks succeeded after recovery. Calendar selection was tested without triggering another source month. |
| 10.5 Idempotency | PASS | Live GCS manifest reuse, January same-ID and different-ID load handling, February before/after, and audit MERGE uniqueness passed in Phase 12. |
| 10.6 Recovery | PASS | The isolated live replay recovered from a stale BigQuery receipt. An injected incomplete stage left the real audit timestamp unchanged. Earlier local Spark and Airflow recovery evidence remains in the testing report. |
| 10.7 Independent reconciliation | PASS | Local and live BigQuery checks reconciled 5,972,150 records. Phase 12 matched all staging and Core trip content and payment keys in both namespaces. |
| 10.8 Private GitHub release and CI | PASS | [Run 48902146106](https://github.com/vishusinghsohi/nyc-taxi-data-pipeline/actions/runs/48902146106) passed all four jobs on [`65fc79c`](https://github.com/vishusinghsohi/nyc-taxi-data-pipeline/commit/65fc79c00a562ec6f6701d9b0489bee9feeada71), including PBIX integrity. The [release review](final_project_report.md#private-release-evidence) separates the tested commit from the documentation update. |
| 10.9 Access and data protection | REVIEWED WITH GAPS | One direct project owner, eight dataset access lists and 64 table or view policies inspected. No direct public grants found in that scope. Least privilege and storage recovery remain open. [Access evidence](final_project_report.md#access-and-recovery) |
| 10.9 Budget and cost exposure | COVERAGE GAP | The console showed a monthly CA$1 Cloud Run cap with 50%, 80% and 100% alerts. BigQuery and Cloud Storage lack confirmed coverage. All 32 temporary objects have expiries. [Cost evidence](final_project_report.md#billing-and-cost-exposure) |
| 10.9 Software security and monitoring | OPEN RISKS | Hosted dependency and secret checks passed. Critical and High image findings remain. The project returned zero monitoring policies and notification channels. [Triage and controls](final_project_report.md#container-triage) |
| 10.10 Power BI file | PASS OFFLINE | [Published PBIX](../powerbi/NYC%20PIPELINE.pbix) downloaded and hashed. Five pages, 56 visuals, 14 imports, 16 relationships, 28 measures and 28 cached KPI comparisons verified. [File evidence](final_project_report.md#private-release-evidence) |
| Power BI Desktop and Service | PENDING | No interactive validation in this review. Use the [Desktop checklist](power_bi_guide.md#phase-12-manual-desktop-checklist) for approved refresh, rendering, interactions, timings and screenshots. Service publication requires separate approval. |
| 10.11 Deployment assessment | COMPLETE | See the release decisions and pending live checks. [Delivery report](final_project_report.md) |
| 11 Documentation and portfolio | COMPLETE FOR PRIVATE REVIEW | Setup, lineage, quality, recovery, benchmarks, troubleshooting, interview guides and resume bullets are included. The [delivery report](final_project_report.md) records the latest review. |
| 12 Final acceptance | PARTIALLY COMPLETE | [Cloud replay and reconciliation](final_project_report.md#phase-12-final-cloud-and-portfolio-acceptance) passed. Desktop acceptance and production controls remain open. |
| Public release | ON HOLD | Keep GitHub private. Review resource identifiers and cached aggregates, close or explicitly accept the security findings, then obtain the owner's separate public-release approval. |
