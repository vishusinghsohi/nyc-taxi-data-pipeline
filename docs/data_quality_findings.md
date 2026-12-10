# NYC Yellow Taxi quality findings

Spark reconciled all 5,972,150 trip records from January and February 2024. Each source Parquet used 19 fields and three row groups. The zone lookup contains 265 unique IDs.

| Quality rule or outcome | January 2024 | February 2024 |
|---|---:|---:|
| Source and Silver trip rows | 2,964,624 | 3,007,526 |
| Rows with any flag | 210,280 | 255,013 |
| Rows with no flag | 2,754,344 | 2,752,513 |
| Quarantine pointers | 90 | 34 |
| Demand-eligible pickups | 2,964,606 | 3,007,511 |
| Pickup outside source month | 18 | 15 |
| Negative durations | 56 | 7 |
| Zero durations | 814 | 796 |
| Durations over 24 hours | 16 | 12 |
| Negative fares | 37,448 | 40,655 |
| Zero fares | 893 | 844 |
| Zero distance | 60,371 | 68,225 |
| Distance over 100 miles | 59 | 71 |
| Missing passenger count | 140,162 | 185,610 |
| Missing rate code, store-and-forward, congestion surcharge and airport fee | 140,162 each | 185,610 each |
| Exact duplicate candidate records, including the first occurrence | 0 | 2 |

The weekday and hour use NYC wall time, while duration uses unambiguous UTC timestamps. January reproduced the earlier exploration findings. February contained two exact duplicate candidate records. Both kept separate physical row indices and trip IDs. Quality flags can overlap, and the fact retains quarantined records. Signed fares remain available for financial reconciliation. See [eligibility rules](data_quality_rules.md).
