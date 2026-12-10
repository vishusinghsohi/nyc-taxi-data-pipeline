with totals as (
    select source_month, pickup_hour, sum(recorded_trips) as recorded_trips
    from {{ ref('mart_hourly_demand') }}
    group by 1, 2
)
select *, dense_rank() over (partition by source_month order by recorded_trips desc) as demand_rank
from totals
