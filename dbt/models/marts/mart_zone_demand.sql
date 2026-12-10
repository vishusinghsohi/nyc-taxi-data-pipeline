{{ monthly_model() }}

with pickups as (
    select source_month, pickup_date, pickup_zone_key as zone_key, 'Pickup' as zone_role,
        count(*) as recorded_trips
    from {{ ref('fact_taxi_trips') }}
    where source_month = {{ taxi_month() }} and demand_eligible
    group by 1, 2, 3
),
dropoffs as (
    select source_month, pickup_date, dropoff_zone_key as zone_key, 'Drop-off' as zone_role,
        count(*) as recorded_trips
    from {{ ref('fact_taxi_trips') }}
    where source_month = {{ taxi_month() }} and demand_eligible
    group by 1, 2, 3
)
select * from pickups
union all
select * from dropoffs
