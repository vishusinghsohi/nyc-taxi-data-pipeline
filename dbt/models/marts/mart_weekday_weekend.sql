select source_month, pickup_zone_key, is_weekend,
    count(distinct pickup_date) as observed_dates, sum(recorded_trips) as recorded_trips,
    safe_divide(sum(recorded_trips), count(distinct pickup_date)) as trips_per_observed_day
from {{ ref('mart_hourly_demand') }}
group by 1, 2, 3
