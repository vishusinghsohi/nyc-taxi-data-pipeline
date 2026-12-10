select
    source_month, quality_rule, rule_violations
from {{ ref('mart_data_quality') }}
unpivot (
    rule_violations for quality_rule in (
        missing_timestamp, ambiguous_local_time, nonexistent_local_time, negative_duration,
        zero_duration, duration_over_24h, pickup_outside_month, missing_distance,
        negative_distance, zero_distance, distance_over_100, missing_fare, negative_fare,
        zero_fare, negative_total, missing_total, missing_passenger_count, missing_vendor,
        missing_rate_code, missing_payment, missing_store_and_fwd, missing_congestion_surcharge,
        missing_airport_fee, unknown_pickup_zone, unknown_dropoff_zone, exact_duplicate
    )
)
