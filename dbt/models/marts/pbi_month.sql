select source_month, format_date('%Y-%m', source_month) as year_month
from {{ ref('mart_monthly_demand') }}
