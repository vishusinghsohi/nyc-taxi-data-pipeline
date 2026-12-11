# Pipeline workflow and recovery

```mermaid
flowchart LR
    A[Validate configuration] --> B[Download source]
    B --> C[Validate source] --> D[Upload Bronze]
    D --> E[Transform in Spark] --> F[Validate candidate]
    F --> G[Publish Silver] --> H[Load BigQuery]
    H --> I[Build dbt Core] --> J[Test Core]
    J --> K[Build and test Gold] --> L[Generate report]
```

Downloads have a single retry loop for transient HTTP status and body-stream errors. The loop caps `Retry-After` by the configured maximum delay. Each attempt gets a private temporary file. A valid refresh replaces its cache atomically, and a failed refresh leaves the previous file available. Cached files undergo metadata and schema validation and a SHA-256 check when the cache contains a digest from a previous download. Cloud comparison also checks size and CRC32C. New objects carry a SHA-256 metadata value.

Bronze paths accept only conditional creation. A revised public file that differs from the existing bytes raises a conflict. To investigate a revision, run `--refresh-source --local-only` with an isolated `TAXI_RAW_DIR`, compare checksums and approve a separate versioned ingestion namespace and downstream reprocessing before adopting it.

Each Spark candidate has a run directory under `data/runs/YYYY-MM/`. A completed candidate can be reused by rerunning the same ID. New candidates record one SHA-256 digest per Parquet file. Legacy candidates use footer and row reconciliation checks. Invalid completed candidates are retained and a retry creates a fresh candidate. Silver publishes a conditional manifest after every data shard is uploaded and verified. An unreferenced upload may be investigated by comparing object listings with committed manifests.

BigQuery records a checkpoint for each of its four destinations after count, schema and table-version checks. A retry verifies the destination version before reusing the checkpoint. The trips, quality and quarantine destinations use the selected monthly partition. Zones are a shared reference dimension. The load, dbt Core, Gold and audit stages commit independently, so operate one cloud writer per namespace and monitor any partial refresh. A Core-test failure blocks the scheduled Gold stage and the successful-run record. [Idempotency verification](testing_report.md#idempotency-verification) · [Failure recovery](testing_report.md#failure-recovery-verification)
