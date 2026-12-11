# Interview preparation

Start with the business question and the grain. Explain what the records show about yellow taxi activity, then identify the additional data needed for allocation analysis.

| Question | Evidence to show |
|---|---|
| How do you recover a download? | Show the single retry budget, interrupted body test, atomic cache replacement and Bronze CRC check. |
| Why Spark for this workload? | Explain the project goal of practicing distributed transformations. Show the broadcast lookup, shuffled duplicate detection and real resource measurements. |
| How do you handle timestamps without offsets? | Show NYC wall-clock timestamps, null UTC instants for ambiguous times and the two DST fixtures. |
| What defines a trip identity? | Show the source month, complete file digest and physical row number. Explain why identical records can be distinct observations. |
| What survives a crash? | Walk through private Spark candidates, conditional manifest publication, table-version-aware BigQuery checkpoints and the pending audit report. Explain why the destination state matters after a historical job succeeds. |
| How did you verify business numbers independently? | Show the Arrow comparison, physical row index and sampled fingerprint checks, integer-cent totals, weighted denominators and the comparison with saved BigQuery results. |
| How do you preserve history? | Explain month-scoped partition overwrite. Show that the February run leaves January's counts intact. |
| How do you control costs? | Show local compute, dry-run estimates, same-region batch loads and per-job scan caps. |
| What comes next? | Discuss measuring seasonal drift, adding alerting and incorporating supply and unserved request data. |

For a portfolio walkthrough, use the actual data quality and query results in the [delivery report](final_project_report.md). Show run evidence and a real row trace. Include dashboard screenshots after the local report has been connected and checked.
