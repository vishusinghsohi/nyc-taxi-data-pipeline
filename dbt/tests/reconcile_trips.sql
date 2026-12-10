{{ config(tags=['core_quality']) }}

with quality as (
    select source_rows, records
    from {{ source('audit', 'silver_quality') }}
    where source_month = {{ taxi_month() }}
),
fact as (
    select count(*) as row_count
    from {{ ref('fact_taxi_trips') }} where source_month = {{ taxi_month() }}
),
staging as (
    select count(*) as row_count
    from {{ ref('stg_taxi_trips') }} where source_month = {{ taxi_month() }}
)
select * from fact cross join staging
where (select count(*) from quality) != 1
    or fact.row_count = 0
    or fact.row_count != staging.row_count
    or fact.row_count != (select source_rows from quality)
    or fact.row_count != (select records from quality)
