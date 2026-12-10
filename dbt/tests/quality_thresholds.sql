{{ config(tags=['core_quality']) }}

select *
from {{ source('audit', 'silver_quality') }}
where source_month = {{ taxi_month() }}
    and (
        records != unflagged + is_flagged
        or safe_divide(is_quarantined, records) > 0.02
        or safe_divide(exact_duplicate, records) > 0.02
        or safe_divide(records - demand_eligible, records) > 0.01
    )
