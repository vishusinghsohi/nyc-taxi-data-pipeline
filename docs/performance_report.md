# Performance report

The Windows host had 12 logical CPUs and 7.72 GiB of RAM. Docker Desktop reported 12 CPUs and 3.68 GiB. Spark used Java 17, local two-thread execution, and 12 shuffle partitions. January used a 1,500 MiB driver heap. February ran in Airflow with a 1,150 MiB driver heap and used 2.14 GiB of container memory in one Spark-phase sample. BigQuery and Cloud Storage were colocated in `us-east1`.

| Operation and conditions | Measured |
|---|---:|
| Fresh January TLC Parquet download, 49,961,641 bytes | 1.682 s, 28.32 MiB/s |
| Fresh February TLC Parquet download, 50,349,284 bytes | 1.755 s, 27.36 MiB/s |
| Fresh taxi-zone lookup download, 12,331 bytes | 0.566 s |
| Containerized January cache-only ingestion and validation | 0.050 s |
| January Spark candidate processing | 631.737 s wall, 850.99 JVM CPU s |
| February Spark candidate processing in Airflow | 239.095 s wall, 403.36 JVM CPU s |
| January Silver publication and verification | 209.503 s |
| February Silver publication and verification | 149.149 s |
| January BigQuery trip load service time | 6.462 s |
| February BigQuery trip load service time | 5.176 s |
| January dbt Core, Core tests and Gold, dbt-reported durations | 24.24 s, 32.72 s, 20.04 s |
| January Gold benchmark | 4,137,458 bytes estimated, 41,943,040 bytes billed, 1.368 s execution |
| February Airflow dbt Core, Core tests and Gold stages | 67.409 s, 42.397 s, 50.918 s |
| February Gold benchmark | 3,937,206 bytes estimated, 41,943,040 bytes billed, 1.032 s execution |
| February elapsed time from successful config initialization to the report timestamp | 660.361 s |
| February Airflow DAG elapsed time including first-attempt failure, retry delay and scheduler overhead | 1,026.477 s |
| January local existing report and post-change same-ID retry | 274.659 s report elapsed, 1.999 s retry wall clock |
| Fresh January run after startup recovery | 534.317 s wall, 513.664 s Spark processing, 530.13 JVM CPU s |
| January independent Raw-to-Silver and two-candidate comparison | 328.889 s wall |
| February independent Raw-to-Silver comparison | 361.662 s wall during the January Spark run |

January wrote 408,507,348 bytes and February wrote 414,210,902 bytes of trip Parquet, each across 12 shards. Both also produced small audit, quarantine and reference files. The verified data occupies about 0.86 GiB in GCS Bronze and Silver, and BigQuery table metadata reported 6.11 GiB. January stages were interrupted across sessions while debugging. The original January run ID therefore has elapsed wall time that includes the gaps between attempts. Neither cache inspection nor verification of an existing Bronze object required a full transfer. Spark event logs support follow-up stage analysis, and CPU time sums the activity of its JVM threads.

The January cloud audit records 214,917.315 seconds elapsed across recovery sessions. Its final stage-duration sum was 181.075 seconds, and the original cloud Spark attempt alone recorded 631.737 processing seconds. Some completed stage timings were overwritten by later retries, so active processing across all sessions cannot be reconstructed exactly. [Idempotency timings](testing_report.md#idempotency-verification)
