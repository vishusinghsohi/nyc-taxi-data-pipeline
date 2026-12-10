select
    t.* except(charge_less_recorded_tip),
    t.total_amount - t.tip_amount as charge_less_recorded_tip,
    if(t.demand_eligible, t.pickup_date, date '1900-01-01') as date_key,
    if(t.demand_eligible, t.pickup_hour, -1) as time_key,
    coalesce(p.payment_key, -1) as payment_key,
    coalesce(v.vendor_key, 0) as vendor_key,
    coalesce(r.rate_code_key, 0) as rate_code_key
from {{ ref('stg_taxi_trips') }} as t
left join {{ ref('dim_payment') }} as p on t.payment_type = p.payment_key
left join {{ ref('dim_vendor') }} as v on t.vendor_id = v.vendor_key
left join {{ ref('dim_rate_code') }} as r on t.rate_code = r.rate_code_key
where t.source_month = {{ taxi_month() }}
