{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}{{ target.schema }}
    {%- else -%}{{ target.schema }}_{{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}

{% macro taxi_month() -%}
    {%- set value = var('source_month', '2024-01-01') -%}
    {%- if not modules.re.fullmatch('[0-9]{4}-(0[1-9]|1[0-2])-01', value) -%}
        {{ exceptions.raise_compiler_error('source_month must be YYYY-MM-01') }}
    {%- endif -%}
    date '{{ value }}'
{%- endmacro %}

{% macro monthly_model(clusters=none) -%}
    {{ config(
        materialized='incremental',
        incremental_strategy='insert_overwrite',
        partition_by={'field': 'source_month', 'data_type': 'date', 'granularity': 'month'},
        partitions=[taxi_month()],
        cluster_by=clusters,
        on_schema_change='fail',
        full_refresh=false
    ) }}
{%- endmacro %}
