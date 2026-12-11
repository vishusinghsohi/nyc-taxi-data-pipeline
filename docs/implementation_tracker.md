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
| 10.5 Idempotency | PASS | Live GCS manifest reuse, January same-ID and different-ID load handling, February before/after, and audit MERGE uniqueness passed in Phase 12. |
| 10.6 Recovery | PASS | The isolated live replay recovered from a stale BigQuery receipt. An injected incomplete stage left the real audit timestamp unchanged. Earlier local Spark and Airflow recovery evidence remains in the testing report. |
| 10.7 Independent reconciliation | PASS | Local and live BigQuery checks reconciled 5,972,150 records. Phase 12 matched all staging and Core trip content and payment keys in both namespaces. |
| 10.10 Power BI Desktop file | PASS OFFLINE | `powerbi/NYC PIPELINE.pbix` contains five pages, 56 visuals, 14 Import tables, 16 relationships, 28 measures, synced month slicers and the 263-zone Shape Map. Embedded metadata and both months' cached KPIs were checked offline. |
| Power BI Desktop and Service | BLOCKED | Desktop launched, but its window was unavailable to the automation layer. Use the [Power BI acceptance checklist](power_bi_guide.md#phase-12-manual-desktop-checklist) for Import refresh, rendering, interactions, timings and screenshots. Service publishing requires authorization. |
| GitHub Actions workflow | VERIFIED | Local actionlint, test suites, builds, dbt parse, dependency audit and Gitleaks ran. |
| Hosted GitHub Actions and private publication | PASS | Published with GitHub noreply metadata. Python, Spark/dbt, containers/Airflow and security all passed on Phase 12 implementation commit `1b2aff5`. [Workflow run](https://github.com/vishusinghsohi/nyc-taxi-data-pipeline/actions/runs/48873077394) |
| Billing budget visibility | BLOCKED | Billing is enabled. The Budget API returned `SERVICE_DISABLED`, so existing alerts could not be confirmed. |
| 10.11 Deployment assessment | COMPLETE | See the release decisions and pending live checks. [Delivery report](final_project_report.md) |
| 11 Documentation and portfolio | COMPLETE LOCALLY | Setup, lineage, quality, idempotency, recovery, performance, security, troubleshooting, learning, interview guides and resume bullets are included. |
| 12 Final acceptance and private release | PARTIALLY COMPLETE | Cloud replay and reconciliation passed. Private release and security evidence are in the [Phase 12 report](final_project_report.md#phase-12-final-cloud-and-portfolio-acceptance). Desktop validation, budget alerts and production operating controls remain open. |
