select q.*, r.finished_at as latest_successful_refresh, r.total_seconds as execution_seconds
from {{ source('audit', 'silver_quality') }} as q
left join (
    select source_month, finished_at, total_seconds
    from {{ source('audit', 'pipeline_runs') }}
    where json_value(stages, '$.transform_dbt.status') = 'success'
        and json_value(stages, '$.test_dbt.status') = 'success'
        and json_value(stages, '$.refresh_marts.status') = 'success'
    qualify row_number() over (partition by source_month order by finished_at desc, run_id desc) = 1
) as r using (source_month)
