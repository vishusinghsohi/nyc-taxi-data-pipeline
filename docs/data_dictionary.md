# Data dictionary

The source column contract lives in [source_schema.py](../src/source_schema.py). January and February use 19 fields. The optional `cbd_congestion_fee` column is present in later source vintages. [NYC TLC yellow taxi data dictionary](https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf)

| Field group | Definition |
|---|---|
| `source_month`, `source_row_number`, `trip_id` | Source file month, zero-based physical index and stable versioned record identity. |
| `pickup_local`, `dropoff_local` | NYC wall-clock timestamps with no offset. Spark stores the unambiguous UTC instants in `pickup_at_utc` and `dropoff_at_utc`. |
| `pickup_date`, `pickup_hour`, `pickup_day_of_week`, `is_weekend` | Calendar date, hour 0–23, Monday=1 through Sunday=7, and Saturday/Sunday indicator in NYC local time. |
| `wall_duration_minutes`, `trip_duration_minutes`, `trip_speed_mph` | Raw wall-clock difference, UTC elapsed minutes and eligible miles divided by elapsed hours. |
| `pickup_zone_id`, `dropoff_zone_id` | Submitted TLC location IDs. Conformed zone keys use zero for unmatched IDs. |
| `fare_amount`, `total_amount`, `tip_amount` | Recorded meter fare, recorded passenger charges including applicable components, and recorded tips. Cash tips are omitted by the source. |
| `extra`, `mta_tax`, `tolls_amount`, `improvement_surcharge`, `congestion_surcharge`, `airport_fee`, `cbd_congestion_fee` | Submitted fees, taxes and tolls, where reported. Values may be null or signed. |
| `passenger_count`, `payment_type`, `vendor_id`, `rate_code`, `store_and_fwd_flag` | Submitted occupancy, payment, provider, tariff and store-and-forward values. |
| `record_fingerprint`, quality fields | Full-row content hash, row-level flags and eligibility booleans. See [quality rules](data_quality_rules.md). |

| Gold metric | Definition |
|---|---|
| Recorded trips | Count of rows with an in-month, reportable local pickup. Signed corrections and duplicate candidates remain records. |
| Recorded fares and charges | Sum of signed fare and total amounts across demand-eligible rows, respectively. |
| Average fare | Recorded fare divided by the number of eligible rows with a fare value. |
| Charges less recorded tips | Sum of the per-record charge minus tip for rows with both values. No inference about take-home pay. |
| Average distance and duration | Separate eligible mileage and duration sums divided by their corresponding non-null counts. |
| Trips per observed day | Recorded trips divided by the number of dates with at least one record for the selected group. |
| Recorded passengers | Sum of available passenger-count values. Missing counts stay null. |
| Flagged records and rule violations | Per-record union of flags and individual rule counts. One record may violate several rules. |
