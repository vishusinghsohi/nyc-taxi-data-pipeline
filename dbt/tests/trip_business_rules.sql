{{ config(tags=['core_quality']) }}

select trip_id
from {{ ref('fact_taxi_trips') }}
where source_month = {{ taxi_month() }}
    and (
        (demand_eligible and (pickup_date is null or date_trunc(pickup_date, month) != source_month or pickup_hour not between 0 and 23))
        or (duration_eligible and (is_quarantined or trip_duration_minutes is null or trip_duration_minutes <= 0 or trip_duration_minutes > 1440))
        or (distance_eligible and (is_quarantined or trip_distance is null or trip_distance <= 0 or trip_distance > 100))
        or (trip_speed_mph is not null and not (duration_eligible and distance_eligible))
    )
