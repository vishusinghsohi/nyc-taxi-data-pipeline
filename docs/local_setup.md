# Local setup

Use Python 3.12 and Docker Desktop's Linux engine. On the tested 8 GB Windows host, Docker had about 3.7 GiB available. Run the processing container and Airflow separately when memory is tight. The images supply Java 17 and Spark 4.0.3.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-pipeline.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -m "not spark and not airflow"
docker compose --profile jobs build ingestion processing airflow
docker compose run --rm ingestion python -m src.ingest_data --year 2024 --month 1 --local-only
docker compose run --rm processing python -m src.pipeline run --year 2024 --month 1 --local-only
docker compose run --rm processing python -m src.pipeline run --year 2024 --month 2 --local-only
```

A local CLI run validates source files, reconciles candidate Parquet and writes its manifest and report to `data/runs/YYYY-MM/`. Cloud stages report skipped. Compose binds `data/` for source files and CLI artifacts and uses a named volume for Airflow state and reports. On Linux, the pipeline UID 10001 needs write access to the data bind and Airflow UID 50000 needs write access to the raw cache.

Use an explicit `--run-id` to retry a run. Let the CLI assign a new ID when testing fresh processing. For independent Raw-to-Silver verification, substitute a candidate directory from its `candidate.json`. The command writes evidence and temporary Parquet shards beneath the evidence directory. Allow several GiB of free disk for a full month and run large checks sequentially on a small host.

```powershell
.\.venv\Scripts\python.exe -m src.reconcile_local --month 2024-01-01 `
  --raw data/raw/yellow_tripdata_2024-01.parquet --reference data/raw/taxi_zone_lookup.csv `
  --candidate data/runs/2024-01/<run-directory>/<candidate-directory> `
  --evidence .runtime/reconciliation/january-content.json
```

Pass `--compare-candidate` with a second candidate directory to compare all deterministic content without assuming identical Parquet file layout.

The original learning workflow is available as `python src/clean_data.py` or the Dockerfile's `legacy` target. It reads and writes fixed January paths in the data directory.
