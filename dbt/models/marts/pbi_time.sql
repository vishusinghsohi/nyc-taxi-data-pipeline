select * from {{ ref('dim_time') }} where time_key >= 0
