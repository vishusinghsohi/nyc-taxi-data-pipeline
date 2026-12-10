select zone_key, borough, zone_name, service_zone
from {{ ref('stg_taxi_zones') }}
union all
select 0, 'Unknown', 'Unmapped location', 'Unknown'
