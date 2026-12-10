# Troubleshooting

| Symptom | Diagnosis and recovery |
|---|---|
| Docker engine unavailable | Start Docker Desktop, select the Linux engine, and check `docker version`. |
| HTTP 429 or 503 | Review `download_retry` and the capped retry delay. The next attempt starts the body from byte zero. |
| HTTP 404 | Check the source month on the TLC publication page. Rerun when the source becomes available. |
| Invalid cache or Bronze digest mismatch | Cache validation can replace corrupt local bytes. A remote digest conflict requires a deliberate source revision, as described in the workflow guide. |
| Spark Java gateway fails | Use the Java 17 container and check its memory limit. Run heavy jobs sequentially. |
| Spark cannot open `gs://` | Check the connector JAR, ADC mount and Bronze read permissions. |
| BigQuery location mismatch | Run `src.warehouse inspect` and verify all datasets and the bucket share a region. |
| dbt query exceeds the scan cap | Check the source-month predicate and model selectors before increasing the cap. |
| dbt reports illegal input at the start of SQL | Save SQL as UTF-8 without a byte order mark. |
| Incomplete load or marts | Retry the same month and run ID. Inspect the Silver manifest, load jobs, dbt artifacts and the first failed stage. |
| Power BI refresh fails | Check the billing project, serving and underlying dataset permissions, and Gold model availability. The included import can use REST instead of the Storage API. |
