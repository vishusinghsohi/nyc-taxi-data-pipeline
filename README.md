# NYC Taxi Demand Intelligence & Data Engineering Platform

This project uses official NYC Yellow Taxi trip records to help transportation analysts see when and where recorded trips concentrate, how trip characteristics vary, and how source quality affects the results. It implements monthly batch ingestion, PySpark processing, a BigQuery warehouse, dbt Core models, and a five-page Power BI project. The validation window is January and February 2024. [NYC Taxi and Limousine Commission data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)

```mermaid
flowchart LR
    TLC[NYC TLC] --> Ingest[Python ingestion in Docker]
    Ingest --> Bronze[(GCS Bronze)]
    Bronze --> Spark[PySpark in Docker]
    Spark --> Silver[(GCS Silver)]
    Silver --> BQ[(BigQuery staging and audit)]
    BQ --> dbt[dbt fact and dimensions]
    dbt --> Gold[(BigQuery Gold marts)]
    Gold --> PBI[Power BI Import]
    Airflow[Local Airflow] -. orchestrates .-> Spark
```

Bronze retains exact source bytes. PySpark assigns one technical identity per physical record and preserves signed fare corrections. Silver publishes a complete month through a manifest that records object generations and checksums. BigQuery staging replaces the selected partition, and dbt Core builds a trip fact, six dimensions and Gold marts. Airflow runs the same stages as the CLI. GitHub Actions defines Python, Spark, dbt, Docker, Airflow and security checks. [Star schema](docs/star_schema.md) · [Pipeline stages](docs/pipeline_workflow.md)

## Technology stack

| Layer | Technology |
|---|---|
| Ingestion | Python, Docker |
| Data lake | Google Cloud Storage (Bronze and Silver) |
| Processing | PySpark |
| Warehouse and modeling | BigQuery, SQL, dbt Core |
| Orchestration | Apache Airflow |
| Analytics | Power BI Desktop |
| CI and security | GitHub Actions, dependency and image scans |

## Dashboard walkthrough

| Page | Analytical purpose |
|---|---|
| Executive Overview | Recorded trips, charges and daily trends |
| Demand Intelligence | Hourly and weekday pickup patterns |
| Geographic Analysis | Taxi zones and origin–destination flows |
| Revenue and Trip Performance | Recorded fares, charges and trip characteristics |
| Data Quality and Pipeline Monitoring | Quality rules and execution metrics |

The five pages have been visually reviewed using supplied Desktop screenshots. Monthly execution metrics currently repeat combined totals; this visual requires a filter-context correction. The negative fare record count also needs non-currency formatting. These are outstanding report issues, not evidence of a warehouse reconciliation failure. Interactive acceptance remains pending.

### Executive Overview

![Executive Overview dashboard](docs/images/executive-overview.webp)

### Demand Intelligence

![Demand Intelligence dashboard](docs/images/demand-intelligence.webp)

### Geographic Analysis

![Geographic Analysis dashboard](docs/images/geographic-analysis.webp)

### Revenue and Trip Performance

![Revenue and Trip Performance dashboard](docs/images/revenue-trip-performance.webp)

### Data Quality and Pipeline Monitoring

![Data Quality and Pipeline Monitoring dashboard](docs/images/data-quality-monitoring.webp)

## Start locally

```powershell
docker compose --profile jobs build ingestion processing
docker compose run --rm ingestion python -m src.ingest_data --year 2024 --month 1 --local-only
docker compose run --rm processing python -m src.pipeline run --year 2024 --month 1 --local-only
```

For the full cloud run, use the read-only ADC mount and bootstrap in [Cloud setup](docs/cloud_setup.md). For scheduling and manual runs, see [Airflow operations](docs/airflow_guide.md). [Local setup](docs/local_setup.md) covers Python, Docker and the original pandas learning workflow.

## Verified results

All 5,972,150 source records reconciled through BigQuery Core. Across both months, 5,972,117 records qualified for the trip analysis and recorded passenger charges totaled $159,529,175.22, including signed corrections. The 18:00 New York hour led both months. JFK Airport led January pickups and Midtown Center led February pickups. The data describes recorded rides and posted charges. Estimating unmet demand or driver earnings requires additional data. [Verified KPIs](docs/final_project_report.md)

An exact comparison matched 2,964,624 January trip rows across independent Spark runs. A same-ID retry reused the original candidate in 1.999 seconds. The independently recalculated KPIs matched the saved Gold benchmark for 20 checks across both months. Forty regression tests passed across Windows and the Docker Spark and Airflow environments. [Idempotency](docs/testing_report.md#idempotency-verification) · [Recovery](docs/testing_report.md#failure-recovery-verification) · [Performance](docs/performance_report.md)

| Topic | Read |
|---|---|
| Business question and source | [Business problem](docs/business_problem.md) · [Data dictionary](docs/data_dictionary.md) |
| Warehouse, lineage and recovery | [Architecture](docs/architecture.md) · [Star schema](docs/star_schema.md) · [Pipeline workflow](docs/pipeline_workflow.md) |
| Quality, tests and performance | [Findings](docs/data_quality_findings.md) · [Rules](docs/data_quality_rules.md) · [Testing](docs/testing_report.md) · [Benchmarks](docs/performance_report.md) |
| Access and costs | [Security and cost](docs/security_and_cost.md) · [Troubleshooting](docs/troubleshooting.md) |
| Dashboard | [Five-page Power BI Desktop report](powerbi/NYC%20PIPELINE.pbix) · [Desktop validation guide](docs/power_bi_guide.md) |
| Learning and portfolio | [Record walkthrough](docs/learning_guide.md) · [Interview preparation](docs/interview_preparation.md) · [Implementation tracker](docs/implementation_tracker.md) · [Delivery report](docs/final_project_report.md) |

The live cloud replay exercised BigQuery checkpoint reuse, stale receipt recovery and partition replacement under a new run ID. Independent SQL matched every staging and Core trip in the original and isolated warehouses. Both original months remained intact, and all 66 live dbt data tests passed. The isolated replay used 44.02 GiB of billed query bytes, equivalent to about $0.269 at the on-demand list rate. [Phase 12 acceptance](docs/final_project_report.md#phase-12-final-cloud-and-portfolio-acceptance)

All four hosted CI jobs passed on `1b2aff5`, including the Docker builds, Airflow test, image scans, Python dependency audit and secret scan. Image scan findings and the operating requirements are in the [security and cost review](docs/security_and_cost.md). [Hosted CI run](https://github.com/vishusinghsohi/nyc-taxi-data-pipeline/actions/runs/48873077394)

The editable PBIX contains all five pages and 56 visuals. Offline inspection verified 14 Import tables, 16 relationships, 28 DAX formulas and the January–February cached KPIs. CI checks the PBIX archive integrity. Dashboard screenshots are available above. A Desktop refresh and interactive tests still require the [Desktop acceptance checklist](docs/power_bi_guide.md#phase-12-manual-desktop-checklist). The two winter months provide a seasonal baseline. Budget-alert verification, least-privilege workload access and image vulnerability remediation remain open for production use. [Security and cost](docs/security_and_cost.md)

## Project scope

The development scope is frozen at advanced data engineering and business intelligence. AI and ML are outside this project's scope. The remaining work is report acceptance, portfolio presentation and production-readiness review.
