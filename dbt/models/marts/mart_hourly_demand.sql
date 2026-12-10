{{ monthly_model() }}

select
    source_month,
    pickup_date,
    pickup_hour,
    pickup_day_of_week,
    is_weekend,
    pickup_zone_key,
    count(*) as recorded_trips
from {{ ref('fact_taxi_trips') }}
where source_month = {{ taxi_month() }} and demand_eligible
group by 1, 2, 3, 4, 5, 6
