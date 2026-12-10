select m.source_month, m.pickup_date, z.borough, m.zone_role, sum(m.recorded_trips) as recorded_trips
from {{ ref('mart_zone_demand') }} as m
join {{ ref('dim_taxi_zone') }} as z using (zone_key)
group by 1, 2, 3, 4
