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

## Python dependency resolution

The Docker and CI ingestion and pipeline environments use `constraints-ingestion.txt` and `constraints-pipeline.txt`, captured from the corresponding Linux amd64 Python 3.12 images. Keep direct dependencies in `requirements-*.txt`. Refresh the relevant constraint file from a reviewed clean build when changing dependencies. Compare `pip freeze`, run `pip check`, and rerun the dependency and image scans for the changed image. The constraint files lock package versions. Debian updates and platform-specific wheel selection can still differ across builds.

## Private GitHub release workflow

The original checkout retains its full local history. The private GitHub repository has a separate published history using the GitHub noreply identity. The Phase 12 comparison verified equal Git trees at the synchronization point. Use a fresh clone of the [private repository](https://github.com/vishusinghsohi/nyc-taxi-data-pipeline), or the existing `.runtime/publication/nyc-taxi-data-pipeline` checkout, as the canonical source for future releases.

1. In the release checkout, run `git fetch github main` if using the existing checkout. A fresh clone uses `origin` instead. Start from the fetched `main`, then create a topic branch.
2. Set `user.name` and `user.email` locally for that checkout. Use the verified GitHub noreply identity shown under GitHub **Settings → Emails**. Check the pending author with `git var GIT_AUTHOR_IDENT` before committing. Preserve the earlier local checkout as historical evidence.
3. Transfer an outstanding change from the original checkout as a reviewed patch against its last synchronized tree. Inspect `git diff` in the release checkout and stage only the intended paths. Keep `data/`, `.runtime/`, `.venv/`, credentials, temporary Power BI files and screenshots containing account information out of staged changes. Only `powerbi/NYC PIPELINE.pbix` is tracked as a report. Review its embedded model and cached data before publishing changes to it. Review `git diff --cached` and run the redacted secret scan.
4. Commit from the release checkout and push the topic branch to the private repository, or push a fast-forward to `main` if working directly on the release branch. Use normal GitHub merge or fast-forward operations. Verify the hosted workflow for substantive changes and confirm the published tree matches the intended release.
5. If either checkout moves independently, compare the last synchronized trees and merge the reviewed file changes in the release checkout before publishing. Keep the cloud acceptance receipts and unpublished local handover under the owner's control.
