select source_month, pickup_date, pickup_zone_key, payment_key,
    recorded_trips, recorded_fares, recorded_charges, recorded_tips, negative_fare_records
from {{ ref('mart_daily_performance') }}
