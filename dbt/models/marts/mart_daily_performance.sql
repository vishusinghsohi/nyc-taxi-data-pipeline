{{ monthly_model() }}

select
    source_month,
    pickup_date,
    pickup_zone_key,
    payment_key,
    count(*) as recorded_trips,
    count(fare_amount) as fare_records,
    sum(fare_amount) as recorded_fares,
    sum(total_amount) as recorded_charges,
    sum(tip_amount) as recorded_tips,
    sum(charge_less_recorded_tip) as charges_less_recorded_tip,
    countif(negative_fare) as negative_fare_records,
    countif(distance_eligible) as distance_records,
    sum(if(distance_eligible, trip_distance, null)) as eligible_distance_miles,
    countif(duration_eligible) as duration_records,
    sum(if(duration_eligible, trip_duration_minutes, null)) as eligible_duration_minutes,
    count(passenger_count) as passenger_count_records,
    sum(passenger_count) as recorded_passengers
from {{ ref('fact_taxi_trips') }}
where source_month = {{ taxi_month() }} and demand_eligible
group by 1, 2, 3, 4
