"""Dry-run and optionally measure a constrained BigQuery Gold benchmark."""

import argparse
import json
import logging

from google.cloud import bigquery

from .ingest_data import Settings, month_date, period_arguments
from .warehouse import client_for, dataset_prefix, query


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    period_arguments(parser)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    period = month_date(args.year, args.month)
    config = Settings.from_env()
    client = client_for(config)
    marts = f"{config.project}.{dataset_prefix()}_marts"
    sql = f"""
    with peak as (
        select pickup_hour, recorded_trips
        from `{marts}.mart_peak_hour`
        where source_month = @month and demand_rank = 1
    ),
    zones as (
        select z.zone_name, z.borough, sum(d.recorded_trips) as recorded_trips
        from `{marts}.mart_zone_demand` d
        join `{marts}.pbi_zone` z using (zone_key)
        where d.source_month = @month and d.zone_role = 'Pickup'
        group by 1, 2
        order by recorded_trips desc, zone_name
        limit 3
    ),
    totals as (
        select sum(recorded_trips) as recorded_trips, sum(recorded_charges) as recorded_charges,
            safe_divide(sum(recorded_fares), sum(fare_records)) as average_fare,
            safe_divide(sum(eligible_distance_miles), sum(distance_records)) as average_distance,
            safe_divide(sum(eligible_duration_minutes), sum(duration_records)) as average_duration
        from `{marts}.mart_daily_performance`
        where source_month = @month
    )
    select totals.*, array(select as struct * from peak order by pickup_hour) as peak_hours,
        array(select as struct * from zones order by recorded_trips desc, zone_name) as top_pickup_zones
    from totals
    """
    result = query(
        client, sql, [bigquery.ScalarQueryParameter("month", "DATE", period)], execute=args.execute
    )
    print(json.dumps(result, default=str, indent=2))


if __name__ == "__main__":
    main()
