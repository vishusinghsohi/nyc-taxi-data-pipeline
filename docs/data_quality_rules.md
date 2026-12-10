# Data quality and eligibility

| Rule | Handling |
|---|---|
| Missing or wrong physical schema | Reject the file if a required field is absent or has an incompatible type. Optional missing fields become null. Unknown columns stay in Bronze and are included in the exact-row fingerprint. |
| Missing, ambiguous or nonexistent timestamps | Keep wall-clock values. UTC instants remain null if the New York clock value cannot be resolved uniquely. A fall-back hour can still contribute to local hourly counts. A nonexistent pickup is excluded. |
| Out-of-month pickup | Keep the row in its source-file month and exclude it from calendar marts. Quarantine gives the record pointer and flags. |
| Negative, zero or over-24-hour duration | Keep and flag all. Negative or >24-hour durations enter quarantine. Zero remains available for demand counts. |
| Zero, negative, missing or >100-mile distance | Keep and flag all. Negative distance enters quarantine. Distance averages use positive distances at most 100 miles from nonquarantined rows. Duration has its own eligibility rule. |
| Negative or zero fare, negative total | Preserve signed values and flag them for reconciliation. Refunds and corrections remain visible. |
| Missing values and unknown zone IDs | Retain null source attributes. Use an unknown dimension member for missing or unmapped relationships. Numeric nonfinite values normalize to null. |
| Matching full-row fingerprints | Flag all members, including the first occurrence. Keep the physical rows and their distinct technical keys. |

The fact contains all Silver trip records. Demand eligibility is a valid, in-month local pickup. Duration eligibility requires a positive elapsed UTC interval of at most 24 hours and a nonquarantined record. Trip speed requires both duration and distance eligibility. Audit quarantine is a narrow pointer and flags table. Bronze keeps the source bytes and supplies exact traceability.

The dbt quality checks enforce exact row reconciliation, dimension relationships, identity uniqueness and partition business rules. The initial portfolio alert thresholds fail a month if quarantine or exact duplicate candidates exceed 2%, or demand exclusions exceed 1%. These operational thresholds are explicit assumptions for the initial two-month scope.
