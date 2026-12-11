# Idempotency verification

The January local, Bronze fixture, Silver fixture and warehouse fixture checks passed. Live warehouse and audit replay on the changed implementation remain **BLOCKED**. The cloud results below use the retained evidence selected for this review. The validated January and February warehouse partitions were left in place.

| Check | Expected result | Observed result | Assessment |
|---|---|---|---|
| 10.5.3 Same local run ID | Reuse the candidate, inputs, and report with no new candidate | All 12 original assertions passed for `8f88443e-b5eb-4322-8824-2bbf7763a32a`. The post-change retry reused `candidate-bo1ge4je` and revision `v1-c4d59da7bbc8abaeeeb1-1a99e105092230f8`. All 17 raw and Parquet file SHA-256 digests and the report and candidate metadata matched. | PASS |
| 10.5.4 Different local run ID | Produce the same logical data and technical identities | `verification-2024-01-fresh-dec10` matched all 2,964,624 trip rows and every trip column, including source row numbers, fingerprints and all flags. Quarantine, zones and deterministic quality fields also matched. The old and new Spark application IDs differed. | PASS |
| 10.5.5 Bronze | Reuse verified bytes and reject any conflict | Retained evidence passed integrity for the two source objects and shared lookup. Tests cover existing objects, conditional creation, creation races and conflicting bytes. Client reuse skips uploads after size and CRC32C match, and checks SHA-256 when present. | PASS for retained integrity and fixtures |
| 10.5.6 Silver | Commit one immutable manifest per revision and recover incomplete publication | Retained evidence verified 30 object references. Fixtures preserved existing generations, recovered from an interrupted upload, rejected changed object generations and incomplete manifests, and deterministically interleaved two publishers. One manifest won. The losing fixture left three unreferenced objects. | PASS for retained integrity and fixtures. Live orphan inventory pending. |
| 10.5.7 BigQuery | Replace only the selected partition, recover lost or failed jobs, preserve schema and counts | The fixture retried a terminal load failure, reused a valid checkpoint after job history expired, replaced a stale destination with the same row count, and kept a distinct run distinguishable. It exercised four destinations and checked load dispositions, model schemas, identities and adjacent month data. | PASS in fixtures. Live replay BLOCKED. |
| 10.5.8 Cross-month isolation | January replay preserves February content and metadata | Saved warehouse results show both months after the February build. The January overwrite fixture preserved February exactly. Full February before/after counts, identities, quality, financial aggregates, partition metadata and content fingerprints still need a live January replay. | BLOCKED for live verification |
| 10.5.9 Audit | Preserve one success per month and run ID while separating distinct run IDs | Failure fixture recovered with identical pending audit payload. Warehouse tests checked the run key, budget cap, insert-only `MERGE` and historical job lookup loss. The Gold definition requires successful dbt Core, Core-test and Gold stages for a timestamp. Existing audit rows and the changed Gold view still require live verification. | PASS in fixtures. Live replay BLOCKED. |

## Timings and evidence

| Measurement | Seconds | Source |
|---|---:|---|
| Original January local report elapsed | 274.659 | Preserved report |
| Original same-ID retry wall clock | 6.476 | Saved host timer |
| Post-change same-ID retry wall clock | 1.999 | Host timer, excluding subsequent file hashing |
| Independent January run wall clock after loopback fix | 534.317 | Docker CLI timer |
| Independent Spark transformation | 513.664 | Spark metrics |
| Independent January run report elapsed | 565.223 | First initialization through successful report creation, including the interruption and restart gap |
| January cloud report elapsed | 214,917.315 | Dec 8 06:20:43 UTC through Dec 10 18:02:40 UTC |
| Last recorded successful January cloud stage timings | 181.075 | Sum of the 11 saved stage durations before reporting |
| Initial January cloud Spark processing | 631.737 | Spark candidate metrics from the earlier attempt |

The January cloud report spans about 59 hours and 42 minutes. Individual stages were replaced or reused as work resumed across sessions. The 181.075-second sum measures the latest saved stage executions. The original Spark work and other earlier attempts also consumed processing time. The logs establish the recovery gaps and selected stage durations, while active time across all attempts remains incomplete.

Local evidence is under `.runtime/idempotency`, `.runtime/reconciliation` and `.runtime/acceptance`. The preserved checkpoint contains `candidate-before.json`, `report-before.json`, `execution.log` and `summary.json`. The independent January directory retains the failed startup and successful retry logs and separate wall-clock records.

The retained Bronze generation and input digests are recorded per month in `.runtime/reconciliation/retained-cloud-manifests.json`. The January upload log lists 15 Silver shards. All 15 names, sizes and generations matched committed manifest entries. This comparison covers logged uploads and cannot establish a complete inventory of unreferenced objects.

## Warehouse and audit guarantees

The staging checkpoint stores the destination, revision, table ETag and modification timestamp after reconciliation. A matching receipt can survive expired job metadata. A distinct run or changed table version derives a new deterministic job ID, and a lost receipt can safely repeat an atomic `WRITE_TRUNCATE` on the same partition. Table metadata covers the whole table, so activity in another month can force a conservative reload of the selected month. Zones are a shared reference table. The staging, Core and Gold writes are separate commits. Use one cloud writer for the same data namespace, including when working outside Airflow. [BigQuery write retry semantics](https://docs.cloud.google.com/bigquery/docs/reliability-intro) · [BigQuery job metadata retention](https://docs.cloud.google.com/bigquery/docs/information-schema-jobs)

The audit uses an insert-only merge keyed by source month and run ID, with a deterministic BigQuery job ID to coordinate concurrent submission. Repeating it after job history expires preserves the original successful row. A pending local file preserves its payload across an ambiguous audit response. `finished_at` marks the first report after all upstream stages succeeded and precedes audit acknowledgment. The latest successful refresh in Gold is the maximum qualifying timestamp for the month. A new run ID records a distinct refresh. Historical duplicate rows, if any, require a separate review.
