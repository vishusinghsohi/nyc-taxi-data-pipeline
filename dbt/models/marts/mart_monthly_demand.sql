select source_month, sum(recorded_trips) as recorded_trips
from {{ ref('mart_daily_performance') }}
group by source_month
