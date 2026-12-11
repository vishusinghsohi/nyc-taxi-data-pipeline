"""Compare actual TLC rows with Silver using bounded-memory Arrow batches."""

import argparse
import csv
import hashlib
import json
import math
import tempfile
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.parquet as pq

from .silver import write_json
from .source_schema import FIELDS
from .spark_processing import FLAG_COLUMNS

BATCH_SIZE = 100_000
EXECUTION_FIELDS = {
    "processing_seconds",
    "spark_driver_cpu_seconds",
    "spark_parallelism",
    "spark_application_id",
}
METRIC_FLAGS = (
    "is_flagged",
    "is_quarantined",
    "demand_eligible",
    "distance_eligible",
    "duration_eligible",
)


def require(check, message):
    if not check:
        raise ValueError(message)


def parts(folder):
    return sorted(folder.glob("part-*.parquet"))


def sharded_trips(candidate, scratch):
    source = ds.dataset(parts(candidate / "trips"), format="parquet")
    layout = source.schema.append(pa.field("shard", pa.int64()))
    batches = (
        batch.append_column("shard", pc.divide(batch["source_row_number"], BATCH_SIZE))
        for batch in source.to_batches(batch_size=BATCH_SIZE, use_threads=False)
    )
    ds.write_dataset(
        batches, scratch, format="parquet", schema=layout, partitioning=["shard"], use_threads=False
    )
    return sorted(scratch.iterdir(), key=lambda path: int(path.name))


def sorted_trips(directory):
    return pq.read_table(directory, use_threads=False).sort_by("source_row_number")


def compare_candidates(first, second, scratch):
    left = sharded_trips(first, scratch / "first")
    right = sharded_trips(second, scratch / "second")
    rows = 0
    for one, two in zip(left, right, strict=True):
        one_table = sorted_trips(one)
        require(
            one_table.equals(sorted_trips(two)), f"Silver trip content changed in shard {one.name}"
        )
        rows += one_table.num_rows
    for kind, order in (
        ("quarantine", "source_row_number"),
        ("zones", "zone_key"),
        ("quality", "source_month"),
    ):
        tables = [
            pq.read_table(parts(candidate / kind)).sort_by(order) for candidate in (first, second)
        ]
        if kind == "quality":
            tables = [
                table.select([name for name in table.column_names if name not in EXECUTION_FIELDS])
                for table in tables
            ]
        require(tables[0].equals(tables[1]), f"Silver {kind} content changed")
    return rows


def utc_timestamp(column):
    zone = "America/New_York"
    earliest = pc.assume_timezone(column, zone, ambiguous="earliest", nonexistent="earliest")
    latest = pc.assume_timezone(column, zone, ambiguous="latest", nonexistent="latest")
    shifted = pc.not_equal(column, pc.local_timestamp(earliest))
    different = pc.not_equal(earliest, latest)
    ambiguous = pc.and_kleene(different, pc.invert(shifted))
    utc = pc.cast(pc.if_else(different, None, earliest), pa.timestamp("us", tz="UTC"))
    return utc, ambiguous, shifted


def compare_raw_columns(raw, silver):
    for source, (target, kind, _) in FIELDS.items():
        target_type = silver.schema.field(target).type
        if source not in raw.schema.names:
            expected = pa.nulls(raw.num_rows, type=target_type)
        else:
            expected = pc.cast(raw[source], target_type)
            if kind == "number":
                expected = pc.if_else(pc.is_finite(expected), expected, None)
        require(
            silver[target].combine_chunks().equals(expected), f"Source values differ for {target}"
        )


def raw_fingerprint(row):
    for name, value in row.items():
        if isinstance(value, datetime):
            row[name] = value.isoformat(timespec="microseconds")
        # Compare rows whose floats have the same JSON representation in Jackson and Python.
        elif isinstance(value, float) and (
            not math.isfinite(value) or (value and not 0.001 <= abs(value) < 1e7)
        ):
            return None
    payload = json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()


def verify_rules(silver, period):
    def flags(*names):
        return [silver[name] for name in names]

    pickup, pickup_ambiguous, pickup_shifted = utc_timestamp(silver["pickup_local"])
    dropoff, dropoff_ambiguous, dropoff_shifted = utc_timestamp(silver["dropoff_local"])
    require(pickup.equals(silver["pickup_at_utc"]), "Pickup UTC differs from timezone conversion")
    require(
        dropoff.equals(silver["dropoff_at_utc"]), "Drop-off UTC differs from timezone conversion"
    )
    local = silver["pickup_local"]
    duration = pc.divide(pc.cast(pc.subtract(dropoff, pickup), pa.int64()), 60_000_000.0)
    distance = silver["trip_distance"]
    outside = pc.not_equal(pc.cast(pc.floor_temporal(local, unit="month"), pa.date32()), period)
    expected = {
        "pickup_outside_month": outside,
        "missing_timestamp": pc.or_(pc.is_null(local), pc.is_null(silver["dropoff_local"])),
        "ambiguous_local_time": pc.or_(
            pc.fill_null(pickup_ambiguous, False), pc.fill_null(dropoff_ambiguous, False)
        ),
        "nonexistent_local_time": pc.or_(
            pc.fill_null(pickup_shifted, False), pc.fill_null(dropoff_shifted, False)
        ),
        "negative_duration": pc.less(duration, 0),
        "zero_duration": pc.equal(duration, 0),
        "duration_over_24h": pc.greater(duration, 1440),
        "negative_distance": pc.less(distance, 0),
        "zero_distance": pc.equal(distance, 0),
        "distance_over_100": pc.greater(distance, 100),
        "negative_fare": pc.less(silver["fare_amount"], 0),
        "zero_fare": pc.equal(silver["fare_amount"], 0),
        "negative_total": pc.less(silver["total_amount"], 0),
        "demand_eligible": pc.and_(
            pc.and_(pc.is_valid(local), pc.invert(pc.fill_null(outside, False))),
            pc.invert(pc.fill_null(pickup_shifted, False)),
        ),
    }
    for field in (
        "distance",
        "fare",
        "total",
        "passenger_count",
        "vendor",
        "rate_code",
        "payment",
        "store_and_fwd",
        "congestion_surcharge",
        "airport_fee",
    ):
        column = {
            "distance": "trip_distance",
            "fare": "fare_amount",
            "total": "total_amount",
            "vendor": "vendor_id",
            "payment": "payment_type",
            "store_and_fwd": "store_and_fwd_flag",
        }.get(field, field)
        expected[f"missing_{field}"] = pc.is_null(silver[column])
    quarantine = flags(
        "missing_timestamp",
        "nonexistent_local_time",
        "negative_duration",
        "duration_over_24h",
        "pickup_outside_month",
        "negative_distance",
    )
    combined = quarantine[0]
    for flag in quarantine[1:]:
        combined = pc.or_(combined, flag)
    expected["is_quarantined"] = combined
    expected["distance_eligible"] = pc.and_(
        pc.and_(pc.greater(distance, 0), pc.less_equal(distance, 100)), pc.invert(combined)
    )
    expected["duration_eligible"] = pc.and_(
        pc.and_(pc.greater(duration, 0), pc.less_equal(duration, 1440)), pc.invert(combined)
    )
    any_flag = silver[FLAG_COLUMNS[0]]
    for column in FLAG_COLUMNS[1:]:
        any_flag = pc.or_(any_flag, silver[column])
    expected["is_flagged"] = any_flag
    for name, flag in expected.items():
        require(silver[name].equals(pc.fill_null(flag, False)), f"Independent rule differs: {name}")
    require(silver["trip_duration_minutes"].equals(duration), "Elapsed duration differs")


def cents(values):
    rounded = pc.round(values, ndigits=2, round_mode="half_towards_infinity")
    return pc.cast(pc.round(pc.multiply(rounded, 100)), pa.int64())


def reconcile(raw_path, reference, candidate, scratch, period):
    with raw_path.open("rb") as stream:
        source_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    with reference.open(encoding="utf-8-sig", newline="") as stream:
        zones = {int(row["LocationID"]): row for row in csv.DictReader(stream)}
    zone_rows = pq.read_table(parts(candidate / "zones")).to_pylist()
    require(len(zone_rows) == len(zones), "Zone count differs from reference")
    for row in zone_rows:
        expected = zones[row["zone_key"]]
        require(
            (row["borough"], row["zone_name"], row["service_zone"])
            == (expected["Borough"], expected["Zone"], expected["service_zone"]),
            "Zone values differ from reference",
        )
    zone_ids = pa.array(list(zones), type=pa.int64())
    boroughs = pa.array([row["Borough"] for row in zones.values()])
    zone_names = pa.array([row["Zone"] for row in zones.values()])
    counts, hours, pickups, dropoffs = Counter(), Counter(), Counter(), Counter()
    route_counts = Counter()
    raw_batches = pq.ParquetFile(raw_path).iter_batches(batch_size=BATCH_SIZE, use_threads=False)
    trip_prefix = f"{period:%Y-%m}:{source_hash}:"
    expected_quarantine = pq.read_table(parts(candidate / "quarantine")).sort_by(
        "source_row_number"
    )
    quarantine_offset = 0
    for raw, directory in zip(raw_batches, sharded_trips(candidate, scratch), strict=True):
        silver = sorted_trips(directory)
        offset = counts["records"]
        indexes = pa.array(range(offset, offset + raw.num_rows))
        trip_ids = pc.binary_join_element_wise(trip_prefix, pc.cast(indexes, pa.string()), "")
        require(
            silver["source_row_number"].combine_chunks().equals(indexes),
            "Missing or duplicate source rows",
        )
        require(
            silver["trip_id"].combine_chunks().equals(trip_ids),
            "Missing or duplicate technical trip IDs",
        )
        require(pc.all(pc.equal(silver["source_month"], period)).as_py(), "Incorrect source month")
        compare_raw_columns(raw, silver)
        verify_rules(silver, period)
        for role in ("pickup", "dropoff"):
            ids = silver[f"{role}_zone_id"]
            index = pc.index_in(ids, value_set=zone_ids)
            for field, values in (
                ("zone_key", zone_ids),
                ("borough", boroughs),
                ("zone_name", zone_names),
            ):
                expected = pc.take(values, index)
                if field == "zone_key":
                    expected = pc.fill_null(expected, 0)
                require(
                    silver[f"{role}_{field}"].combine_chunks().equals(expected.combine_chunks()),
                    f"{role} {field} mapping differs",
                )
            require(
                silver[f"unknown_{role}_zone"].equals(pc.is_null(index)),
                f"Unknown {role} zone flag differs",
            )
        for index in range(0, raw.num_rows, 997):
            fingerprint = raw_fingerprint(raw.slice(index, 1).to_pylist()[0])
            if fingerprint is not None:
                require(
                    silver["record_fingerprint"][index].as_py() == fingerprint,
                    f"Source fingerprint differs at row {offset + index}",
                )
                counts["sampled_fingerprints"] += 1
        for name in (*FLAG_COLUMNS, *METRIC_FLAGS):
            counts[name] += pc.sum(pc.cast(silver[name], pa.int64())).as_py()
        actual_quarantine = silver.select(expected_quarantine.column_names).filter(
            silver["is_quarantined"]
        )
        require(
            expected_quarantine.slice(quarantine_offset, actual_quarantine.num_rows).equals(
                actual_quarantine
            ),
            "Quarantine contents differ",
        )
        quarantine_offset += actual_quarantine.num_rows
        counts["records"] += raw.num_rows
        scoped = silver.filter(silver["demand_eligible"])
        for source, key in (
            ("fare_amount", "fare_cents"),
            ("total_amount", "charge_cents"),
            ("tip_amount", "tip_cents"),
        ):
            counts[key] += pc.sum(cents(scoped[source])).as_py() or 0
        counts["fare_records"] += pc.count(scoped["fare_amount"]).as_py()
        for field, name in (("distance", "trip_distance"), ("duration", "trip_duration_minutes")):
            eligible = scoped[name].filter(scoped[f"{field}_eligible"])
            counts[f"{field}_records"] += len(eligible)
            counts[f"{field}_sum"] += pc.sum(eligible).as_py() or 0
        for column, total in (
            ("pickup_hour", hours),
            ("pickup_zone_key", pickups),
            ("dropoff_zone_key", dropoffs),
        ):
            for row in pc.value_counts(scoped[column]).to_pylist():
                total[row["values"]] += row["counts"]
        routes = (
            scoped.select(["pickup_zone_key", "dropoff_zone_key"])
            .group_by(["pickup_zone_key", "dropoff_zone_key"], use_threads=False)
            .aggregate([([], "count_all")])
        )
        for row in routes.to_pylist():
            route_counts[row["pickup_zone_key"], row["dropoff_zone_key"]] += row["count_all"]
    require(quarantine_offset == expected_quarantine.num_rows, "Extra quarantine rows")
    quality = pq.read_table(parts(candidate / "quality")).to_pylist()[0]
    require(quality["source_rows"] == counts["records"], "Quality source count differs")
    require(
        quality["unflagged"] == counts["records"] - counts["is_flagged"],
        "Quality unflagged count differs",
    )
    for key in ("records", *FLAG_COLUMNS, *METRIC_FLAGS):
        require(quality[key] == counts[key], f"Quality aggregate differs: {key}")
    return {
        "source_month": period.isoformat(),
        "source_sha256": source_hash,
        "counts": dict(counts),
        "recorded_charges_usd": str(Decimal(counts["charge_cents"]).scaleb(-2)),
        "average_fare_usd": float(
            Decimal(counts["fare_cents"]).scaleb(-2) / counts["fare_records"]
        ),
        "average_distance_mi": counts["distance_sum"] / counts["distance_records"],
        "average_duration_min": counts["duration_sum"] / counts["duration_records"],
        "peak_hour": hours.most_common(1)[0],
        "top_pickup_zones": [(zones[key]["Zone"], count) for key, count in pickups.most_common(3)],
        "top_dropoff_zones": [
            (zones[key]["Zone"], count) for key, count in dropoffs.most_common(3)
        ],
        "top_routes": [
            (zones[pickup]["Zone"], zones[dropoff]["Zone"], count)
            for (pickup, dropoff), count in route_counts.most_common(3)
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--month", required=True, type=date.fromisoformat, metavar="YYYY-MM-01")
    parser.add_argument("--raw", required=True, type=Path)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--compare-candidate", type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    args = parser.parse_args()
    require(args.month.day == 1, "Month must start on the first day")
    args.evidence.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=args.evidence.parent, prefix="shards-") as workspace:
        scratch = Path(workspace)
        result = reconcile(
            args.raw, args.reference, args.candidate, scratch / "raw-compare", args.month
        )
        if args.compare_candidate:
            result["identical_trip_rows_across_candidates"] = compare_candidates(
                args.candidate, args.compare_candidate, scratch / "rerun-compare"
            )
    write_json(args.evidence, result)


if __name__ == "__main__":
    main()
