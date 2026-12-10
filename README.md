# NYC Taxi Demand Intelligence & Data Engineering Platform

This project turns official NYC Yellow Taxi trip records into measures of recorded activity, geographic patterns, passenger charges and trip performance. It demonstrates monthly batch ingestion, distributed processing, warehouse modeling, operational recovery, and a Power BI semantic model. The first validation window is January and February 2024. [NYC Taxi and Limousine Commission data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)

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

Bronze retains exact source bytes. Spark assigns one technical identity per physical record and preserves signed fare corrections. Silver makes a complete month visible through a reconciled manifest. BigQuery and dbt rebuild the specified month and preserve adjacent partitions. The quality model differentiates source records, flagged rows, quarantine, demand counts and metric-specific eligibility.

## Start locally

```powershell
docker compose --profile jobs build ingestion processing
docker compose run --rm ingestion python -m src.ingest_data --year 2024 --month 1 --local-only
docker compose run --rm processing python -m src.pipeline run --year 2024 --month 1 --local-only
```

For the full cloud run, use the read-only ADC mount and bootstrap in [Cloud setup](docs/cloud_setup.md). For scheduling and manual runs, see [Airflow operations](docs/airflow_guide.md). [Local setup](docs/local_setup.md) covers Python, Docker and the original pandas learning workflow.

## Verified results

All 5,972,150 January and February source records reconciled through BigQuery Core. Gold counted 2,964,606 reportable January records and 3,007,511 in February. The 18:00 New York hour led both months, with 212,788 and 224,885 pickups. Recorded passenger charges totaled $79.46 million in January and $80.07 million in February. Those amounts include signed corrections in the eligible population. Trip data measures recorded activity and cannot quantify unmet demand, cruising, driver profit or dispatch impact.

| Topic | Read |
|---|---|
| Business question and source | [Business problem](docs/business_problem.md) · [Data dictionary](docs/data_dictionary.md) |
| Warehouse, lineage and recovery | [Architecture](docs/architecture.md) · [Star schema](docs/star_schema.md) · [Pipeline workflow](docs/pipeline_workflow.md) |
| Quality, tests and performance | [Findings](docs/data_quality_findings.md) · [Rules](docs/data_quality_rules.md) · [Testing](docs/testing_report.md) · [Benchmarks](docs/performance_report.md) |
| Access and costs | [Security and cost](docs/security_and_cost.md) · [Troubleshooting](docs/troubleshooting.md) |
| Dashboard | [Power BI connection, measures and five-page layout](docs/power_bi_guide.md) |
| Learning and portfolio | [Record walkthrough](docs/learning_guide.md) · [Interview preparation](docs/interview_preparation.md) · [Implementation tracker](docs/implementation_tracker.md) · [Delivery report](docs/final_project_report.md) |

Power BI report assembly and validation are pending. The repository includes the serving views, model instructions, measures, theme and official zone map converter. Two winter months provide a baseline for reliability and activity patterns. Additional seasons, revision handling and account-level alerts are future work.
