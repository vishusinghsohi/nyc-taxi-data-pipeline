# Local setup

Use Python 3.12 and Docker Desktop's Linux engine. On the tested 8 GB Windows host, Docker had about 3.7 GiB available. Run the processing container and Airflow separately when memory is tight. The images supply Java 17 and Spark 4.0.3.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -m "not spark and not airflow"
docker compose --profile jobs build ingestion processing airflow
docker compose run --rm ingestion python -m src.ingest_data --year 2024 --month 1 --local-only
docker compose run --rm processing python -m src.pipeline run --year 2024 --month 1 --local-only
docker compose run --rm processing python -m src.pipeline run --year 2024 --month 2 --local-only
```

A local CLI run validates source files, reconciles candidate Parquet and writes its manifest and report to `data/runs/YYYY-MM/`. Cloud stages report skipped. Compose binds `data/` for source files and CLI artifacts and uses a named volume for Airflow state and reports. On Linux, the pipeline UID 10001 needs write access to the data bind and Airflow UID 50000 needs write access to the raw cache.

The original learning workflow is available as `python src/clean_data.py` or the Dockerfile's `legacy` target. It reads and writes fixed January paths in the data directory.
