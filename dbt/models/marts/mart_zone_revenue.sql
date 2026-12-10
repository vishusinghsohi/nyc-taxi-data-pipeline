select source_month, pickup_date, pickup_zone_key,
    sum(recorded_fares) as recorded_fares,
    sum(recorded_charges) as recorded_charges,
    sum(recorded_tips) as recorded_tips,
    sum(charges_less_recorded_tip) as charges_less_recorded_tip,
    sum(negative_fare_records) as negative_fare_records
from {{ ref('mart_daily_performance') }}
group by 1, 2, 3
