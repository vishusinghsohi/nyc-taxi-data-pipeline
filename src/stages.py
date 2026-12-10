"""Ordered pipeline stage names shared by the CLI and DAG parser."""

STAGES = (
    "validate_config",
    "download_source",
    "validate_source",
    "upload_bronze",
    "transform_spark",
    "validate_processed",
    "write_silver",
    "load_bigquery",
    "transform_dbt",
    "test_dbt",
    "refresh_marts",
    "generate_report",
)
