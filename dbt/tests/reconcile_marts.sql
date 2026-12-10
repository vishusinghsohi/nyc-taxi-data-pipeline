{{ config(tags=['mart_quality']) }}

with fact as (
    select countif(demand_eligible) as trips
    from {{ ref('fact_taxi_trips') }} where source_month = {{ taxi_month() }}
)
select trips from fact
where trips != coalesce((select sum(recorded_trips) from {{ ref('mart_hourly_demand') }}
                         where source_month = {{ taxi_month() }}), 0)
   or trips != coalesce((select sum(recorded_trips) from {{ ref('mart_daily_performance') }}
                         where source_month = {{ taxi_month() }}), 0)
   or trips != coalesce((select sum(recorded_trips) from {{ ref('mart_origin_destination') }}
                         where source_month = {{ taxi_month() }}), 0)
   or trips * 2 != coalesce((select sum(recorded_trips) from {{ ref('mart_zone_demand') }}
                             where source_month = {{ taxi_month() }}), 0)
