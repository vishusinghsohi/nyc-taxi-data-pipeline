# Google Cloud setup

The existing project is `nyc-taxi-data-pipeline-515708`, the bucket is `nyc-taxi-data-lake-515708`, and the warehouse location is `us-east1`. The project needs BigQuery and Cloud Storage available. See [.env.example](../.env.example) for configuration.

```powershell
$env:TAXI_ADC_FILE = (Join-Path $env:APPDATA 'gcloud/application_default_credentials.json').Replace('\','/')
docker compose -f compose.yml -f compose.cloud.yml run --rm processing python -m src.warehouse inspect
docker compose -f compose.yml -f compose.cloud.yml run --rm processing python -m src.warehouse bootstrap
docker compose -f compose.yml -f compose.cloud.yml run --rm processing python -m src.pipeline run --year 2024 --month 1 --run-id cloud-2024-01
docker compose -f compose.yml -f compose.cloud.yml run --rm processing python -m src.pipeline run --year 2024 --month 2 --run-id cloud-2024-02
docker compose -f compose.yml -f compose.cloud.yml run --rm processing python -m src.benchmark --year 2024 --month 1
docker compose -f compose.yml -f compose.cloud.yml run --rm processing python -m src.benchmark --year 2024 --month 1 --execute
```

Bootstrap creates four BigQuery datasets and the audit table using the existing project. Inspect before creating datasets. Set `TAXI_BQ_MAX_BYTES` for the on-demand per-job cap. The benchmark dry-runs before execution, and analytics queries should filter `source_month`. Rerun with the same ID and month to reuse the Spark candidate and stable load jobs.

Use the existing external ADC file through the read-only Compose mount. To set up an authorized developer account, run `gcloud auth application-default login` and configure a quota project if required. Automated environments can use approved impersonation or Workload Identity Federation. [Application Default Credentials](https://cloud.google.com/docs/authentication/application-default-credentials)
