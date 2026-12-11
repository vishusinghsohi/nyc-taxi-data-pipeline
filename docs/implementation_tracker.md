# Implementation tracker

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
| 10.5 Idempotency | PARTIAL | Same and distinct January run IDs passed. Bronze and Silver retained checks and isolated fixtures passed. Live warehouse replay, orphan inventory, February before/after and the revised audit merge are pending. |
| 10.6 Recovery | PASS LOCALLY | Network-free Spark restart and controlled failure fixtures passed. Retained Airflow evidence shows a live February retry recovered. |
| 10.7 Independent reconciliation | PARTIAL | All 5,972,150 local source rows reconciled. 20 independent KPI comparisons matched retained Gold evidence. Live cross-layer content reconciliation is pending. |
| 10.10 Power BI project | PASS OFFLINE | The provided reports and model are portable in `powerbi/report/`. Static checks passed for five pages, 14 tables, 16 relationships, 28 measures, synced slicers and the 263-zone Shape Map. |
| Power BI Desktop and Service | BLOCKED | Power BI Desktop could not launch here. Finish Import refresh, rendering, interaction checks and timings using the [Power BI guide](power_bi_guide.md). Service publishing requires authorization. |
| GitHub Actions workflow | VERIFIED | Local actionlint, test suites, builds, dbt parse, dependency audit and Gitleaks ran. |
| Hosted GitHub Actions and private publication | PASS | Published a release checkout with GitHub noreply author metadata. Python, Spark/dbt, containers/Airflow and security all passed on the hosted implementation commit. [Workflow run](https://github.com/vishusinghsohi/nyc-taxi-data-pipeline/actions/runs/48687787984) |
| Billing budget visibility | BLOCKED | Billing is enabled. The Budget API returned `SERVICE_DISABLED`, so existing alerts could not be confirmed. |
| 10.11 Deployment assessment | COMPLETE | See the release decisions and pending live checks. [Delivery report](final_project_report.md) |
| 11 Documentation and portfolio | COMPLETE LOCALLY | Setup, lineage, quality, idempotency, recovery, performance, security, troubleshooting, learning, interview guides and resume bullets are included. |
