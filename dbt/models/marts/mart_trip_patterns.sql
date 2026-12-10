{{ monthly_model() }}

with grouped as (
    select source_month, pickup_date, pickup_zone_key,
        case
            when not distance_eligible then 'Unusable'
            when trip_distance < 2 then 'Under 2 mi'
            when trip_distance < 5 then '2 to <5 mi'
            when trip_distance < 10 then '5 to <10 mi'
            else '10 to 100 mi'
        end as distance_band,
        case
            when not duration_eligible then 'Unusable'
            when trip_duration_minutes < 10 then 'Under 10 min'
            when trip_duration_minutes < 20 then '10 to <20 min'
            when trip_duration_minutes < 40 then '20 to <40 min'
            else '40 to 1440 min'
        end as duration_band
    from {{ ref('fact_taxi_trips') }}
    where source_month = {{ taxi_month() }} and demand_eligible
)
select *, count(*) as recorded_trips
from grouped
group by 1, 2, 3, 4, 5
