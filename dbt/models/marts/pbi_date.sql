select * from {{ ref('dim_date') }}
where month_start in (select source_month from {{ ref('mart_monthly_demand') }})
