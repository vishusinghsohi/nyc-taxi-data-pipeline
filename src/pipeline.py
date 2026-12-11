"""Run the same monthly stages from the CLI and Airflow."""

import argparse
import hashlib
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from google.cloud import storage

from .ingest_data import (
    Settings,
    download_file,
    file_integrity,
    month_date,
    period_arguments,
    source_files,
)
from .silver import publish, read_json, write_json
from .stages import STAGES

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parent.parent


class MonthlyRun:
    def __init__(self, period, run_id, local_only=False):
        self.period = period
        self.run_id = run_id
        self.local_only = local_only
        self.config = Settings.from_env()
        self.files = source_files(period, self.config)
        root = Path(os.getenv("TAXI_WORK_DIR", PROJECT_ROOT / "data" / "runs")).resolve()
        self.work = root / f"{period:%Y-%m}" / hashlib.sha256(run_id.encode()).hexdigest()[:24]
        self.work.mkdir(parents=True, exist_ok=True)

    def state(self, name):
        return read_json(self.work / f"{name}.json")

    def save(self, name, value):
        write_json(self.work / f"{name}.json", value)

    def bucket(self):
        return storage.Client(project=self.config.project).bucket(self.config.bucket)

    def validate_config(self):
        if not 2009 <= self.period.year <= datetime.now(timezone.utc).year:
            raise ValueError("TLC source year must be between 2009 and the current year")
        for url, *_ in self.files:
            if urlsplit(url).scheme not in {"https", "http"} or not urlsplit(url).hostname:
                raise ValueError("Invalid TLC source URL")
        path = self.work / "run.json"
        identity = {
            "period": self.period.isoformat(),
            "run_id": self.run_id,
            "local_only": self.local_only,
        }
        if path.exists():
            if any(self.state("run")[key] != value for key, value in identity.items()):
                raise ValueError("Run ID already belongs to a different configuration")
        else:
            self.save("run", {**identity, "started_at": datetime.now(timezone.utc).isoformat()})
        if not self.local_only:
            from .warehouse import inspect_locations

            location = inspect_locations(self.config)
            logger.info("locations_verified location=%s", location)

    def download_source(self):
        for url, path, _, validator in self.files:
            download_file(url, path, validator=validator, config=self.config)

    def validate_source(self):
        for _, path, _, validator in self.files:
            validator(path)

    def upload_bronze(self):
        from .ingest_data import upload_to_gcs

        if self.local_only:
            return
        bucket = self.bucket()
        generations = {}
        for label, (_, path, object_path, _) in zip(("trip", "reference"), self.files, strict=True):
            blob = upload_to_gcs(path, object_path, bucket=bucket)
            generations[label] = str(blob.generation)
        self.save("bronze", generations)

    def transform_spark(self):
        from .ingest_data import verify_blob
        from .spark_processing import TRANSFORM_VERSION, process

        (_, trip, object_path, _), (_, reference, _, _) = self.files
        trip_integrity = file_integrity(trip)
        reference_integrity = file_integrity(reference)
        revision = f"{TRANSFORM_VERSION}-{trip_integrity[2][:20]}-{reference_integrity[2][:16]}"
        inputs = {"trip_sha256": trip_integrity[2], "reference_sha256": reference_integrity[2]}
        if self.local_only:
            uri = str(trip.resolve())
        else:
            inputs.update(self.state("bronze"))
            bucket = self.bucket()
            for label, record, expected in zip(
                ("trip", "reference"),
                self.files,
                (trip_integrity, reference_integrity),
                strict=True,
            ):
                blob = bucket.blob(record[2])
                blob.reload(timeout=30)
                verify_blob(blob, expected)
                if str(blob.generation) != inputs[label]:
                    raise ValueError("Bronze generation changed during processing")
            uri = f"gs://{self.config.bucket}/{object_path}"

        candidate_marker = self.work / "candidate.json"
        if candidate_marker.is_file():
            try:
                candidate = self.state("candidate")
                if candidate["inputs"] == inputs and candidate["revision"] == revision:
                    self.validate_processed()
                    logger.info("spark_candidate_reused path=%s", candidate_marker)
                    return
            except (KeyError, OSError, TypeError, ValueError) as exc:
                logger.warning("spark_candidate_invalid path=%s reason=%s", candidate_marker, exc)

        attempt = Path(tempfile.mkdtemp(prefix="candidate-", dir=self.work))
        try:
            metrics = process(
                uri,
                reference,
                self.period,
                trip_integrity[2],
                trip.resolve(),
                attempt,
                self.work / "spark",
            )
            if (
                file_integrity(trip) != trip_integrity
                or file_integrity(reference) != reference_integrity
            ):
                raise ValueError("Input bytes changed while Spark ran")
            if not self.local_only:
                for label, record in zip(("trip", "reference"), self.files, strict=True):
                    blob = bucket.blob(record[2])
                    blob.reload(timeout=30)
                    if str(blob.generation) != inputs[label]:
                        raise ValueError("Bronze generation changed while Spark ran")
            self.save(
                "candidate",
                {
                    "directory": attempt.name,
                    "revision": revision,
                    "inputs": inputs,
                    "metrics": metrics,
                    "artifacts": self.candidate_artifacts(attempt),
                },
            )
        except Exception:
            shutil.rmtree(attempt)
            raise

    def validate_processed(self):
        from .ingest_data import read_reference
        from .spark_processing import parquet_metadata

        candidate = self.state("candidate")
        directory = candidate["directory"]
        if not re.fullmatch(r"candidate-[a-z0-9_]+", directory):
            raise ValueError("Invalid Spark candidate directory")
        output = self.work / directory
        metrics = candidate["metrics"]
        expected = {
            "trips": metrics["source_rows"],
            "quarantine": metrics["is_quarantined"],
            "zones": len(read_reference(self.files[1][1])),
            "quality": 1,
        }
        for name, rows in expected.items():
            if parquet_metadata(output / name)[0] != rows:
                raise ValueError(f"Candidate reconciliation failed: {name}")
        if "artifacts" in candidate and self.candidate_artifacts(output) != candidate["artifacts"]:
            raise ValueError("Spark candidate file integrity check failed")
        if metrics["unflagged"] + metrics["is_flagged"] != metrics["source_rows"]:
            raise ValueError("Flag count failed reconciliation")

    @staticmethod
    def candidate_artifacts(output):
        return {
            path.relative_to(output).as_posix(): file_integrity(path)[2]
            for kind in ("trips", "quarantine", "zones", "quality")
            for path in sorted((output / kind).glob("part-*.parquet"))
        }

    def write_silver(self):
        self.validate_processed()
        candidate = self.state("candidate")
        if self.local_only:
            manifest = {**candidate, "source_month": self.period.isoformat(), "mode": "local"}
        else:
            manifest = publish(
                self.bucket(),
                self.work / candidate["directory"],
                self.period,
                candidate["revision"],
                candidate["metrics"],
                candidate["inputs"],
            )
        self.save("silver", manifest)

    def load_bigquery(self):
        if not self.local_only:
            from .warehouse import load_month

            load_month(
                self.config,
                self.state("silver"),
                self.period,
                self.run_id,
                self.work / "warehouse.json",
            )

    def dbt(self, command, *selection):
        if self.local_only:
            return
        dbt_dir = PROJECT_ROOT / "dbt"
        dbt = Path(sys.executable).with_name("dbt.exe" if os.name == "nt" else "dbt")
        env = {
            **os.environ,
            "DBT_SEND_ANONYMOUS_USAGE_STATS": "false",
            "TAXI_GCP_PROJECT": self.config.project,
            "TAXI_BQ_PREFIX": os.getenv("TAXI_BQ_PREFIX", "nyc_taxi"),
        }
        subprocess.run(
            [
                str(dbt),
                command,
                "--project-dir",
                str(dbt_dir),
                "--profiles-dir",
                str(dbt_dir),
                "--target-path",
                str(self.work / "dbt-target"),
                "--log-path",
                str(self.work / "dbt-logs"),
                "--vars",
                f'{{"source_month": "{self.period.isoformat()}"}}',
                "--select",
                *selection,
            ],
            check=True,
            env=env,
            timeout=2700,
        )

    def transform_dbt(self):
        if not self.local_only:
            from .warehouse import estimate_dbt_input

            estimate_dbt_input(self.config, self.period)
        self.dbt("run", "path:models/staging", "path:models/intermediate", "path:models/core")

    def test_dbt(self):
        self.dbt("test", "tag:core_quality")

    def refresh_marts(self):
        self.dbt("build", "path:models/marts", "tag:mart_quality")

    def generate_report(self):
        if (self.work / "report.json").is_file():
            logger.info("report_reused report=%s", self.work / "report.json")
            return
        completed = datetime.now(timezone.utc)
        start = datetime.fromisoformat(self.state("run")["started_at"])
        durations = {
            name: self.state(f"time_{name}")
            for name in STAGES[:-1]
            if (self.work / f"time_{name}.json").exists()
        }
        if not self.local_only:
            incomplete = [
                name for name in STAGES[:-1] if durations.get(name, {}).get("status") != "success"
            ]
            if incomplete:
                raise ValueError(
                    f"Cannot record a successful cloud run; incomplete stages: {', '.join(incomplete)}"
                )
        report = {
            "run_id": self.run_id,
            "source_month": self.period.isoformat(),
            "mode": "local" if self.local_only else "cloud",
            "finished_at": completed.isoformat(),
            "total_seconds": round((completed - start).total_seconds(), 3),
            "successful_stage_seconds": round(
                sum(t["seconds"] for t in durations.values() if t["status"] == "success"), 3
            ),
            "stages": durations,
            "quality": self.state("silver")["metrics"],
        }
        if not self.local_only:
            from .warehouse import record_run

            pending = self.work / "report_pending.json"
            if not pending.exists():
                report["warehouse"] = self.state("warehouse")
                self.save("report_pending", report)
            record_run(self.config, self.state("report_pending"))
            os.replace(pending, self.work / "report.json")
        else:
            self.save("report", report)
        logger.info("report_written report=%s", self.work / "report.json")

    def execute(self, stage):
        started = time.perf_counter()
        try:
            getattr(self, stage)()
        except Exception:
            self.save(
                f"time_{stage}",
                {"status": "failed", "seconds": round(time.perf_counter() - started, 3)},
            )
            raise
        skipped = self.local_only and stage in {
            "upload_bronze",
            "load_bigquery",
            "transform_dbt",
            "test_dbt",
            "refresh_marts",
        }
        self.save(
            f"time_{stage}",
            {
                "status": "skipped" if skipped else "success",
                "seconds": round(time.perf_counter() - started, 3),
            },
        )
        logger.info(
            "pipeline_stage stage=%s status=%s seconds=%.3f",
            stage,
            "skipped" if skipped else "success",
            time.perf_counter() - started,
        )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("run", *STAGES))
    period_arguments(parser)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--local-only", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    try:
        run_id = args.run_id or uuid4().hex
        if not re.fullmatch(r"[A-Za-z0-9_:.+\-]{1,250}", run_id):
            raise ValueError("Unsupported run ID")
        if args.stage != "run" and not args.run_id:
            raise ValueError("--run-id is required for individual stages")
        monthly = MonthlyRun(month_date(args.year, args.month), run_id, args.local_only)
        for stage in STAGES if args.stage == "run" else (args.stage,):
            monthly.execute(stage)
        return 0
    except Exception:
        logger.exception("pipeline_failed run_id=%s stage=%s", args.run_id, args.stage)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
