# Architecture and lineage

```mermaid
flowchart LR
    A[NYC TLC monthly Parquet and zone CSV] --> B[Python streaming and validation]
    B --> C[(GCS Bronze)]
    C --> D[PySpark in Docker]
    D --> E[Local Silver candidate and reconciliation]
    E --> F[(GCS Silver files and commit manifest)]
    F --> G[(BigQuery Staging and Audit)]
    G --> H[dbt staging views and key resolution]
    H --> I[(Core fact and dimensions)]
    I --> J[(Gold marts)]
    G --> J
    J --> K[Power BI Import]
    L[Airflow in Docker] -. coordinates .-> B
    L -. coordinates .-> D
    L -. coordinates .-> H
    M[GitHub Actions] -. verifies .-> L
```

The Spark driver reads the immutable Bronze Parquet via the Hadoop GCS connector using ADC. Python validates the cached CSV and supplies the tiny lookup to Spark as a broadcast relation. Cloud staging consumes exact object names from a committed Silver manifest. Local mode uses the same processing and validation functions with local inputs and outputs. BigQuery datasets and the existing Standard bucket share the US-EAST1 region. [BigQuery location rules](https://docs.cloud.google.com/bigquery/docs/locations)

A published manifest points to all artifacts and their checksums and generations. An interrupted publication can leave unreferenced files. The warehouse sees an attempt only after the manifest commits. A BigQuery load job replaces only the named month, then dbt replaces the matching monthly fact and Gold partitions. Audit output retains Spark quality counts and a record of successful runs.
