"""Validate and ingest immutable NYC TLC monthly files."""

import argparse
import base64
import csv
import hashlib
import logging
import math
import os
import tempfile
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import google_crc32c
import pyarrow as pa
import pyarrow.parquet as pq
import requests
from google.api_core.exceptions import NotFound, PreconditionFailed
from google.cloud import storage
from google.cloud.storage.retry import DEFAULT_RETRY_IF_GENERATION_SPECIFIED

if __package__:
    from .source_schema import FIELDS, REFERENCE_FIELDS
else:
    from source_schema import FIELDS, REFERENCE_FIELDS

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
BASE_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data"
REFERENCE_URL = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"
REFERENCE_GCS_PATH = "bronze/reference/taxi_zone_lookup.csv"
TRANSIENT_STATUS = {408, 429, 500, 502, 503, 504}
TRANSIENT_IO = (
    requests.exceptions.ConnectionError,
    requests.exceptions.Timeout,
    requests.exceptions.ChunkedEncodingError,
)
CHUNK_SIZE = 1024 * 1024


@dataclass(frozen=True)
class Settings:
    project: str = "nyc-taxi-data-pipeline-515708"
    bucket: str = "nyc-taxi-data-lake-515708"
    raw_dir: Path = PROJECT_ROOT / "data" / "raw"
    base_url: str = BASE_URL
    reference_url: str = REFERENCE_URL
    attempts: int = 4
    connect_timeout: float = 10
    read_timeout: float = 60
    backoff: float = 2
    max_backoff: float = 120

    @classmethod
    def from_env(cls):
        defaults = cls()
        return cls(
            project=os.getenv("TAXI_GCP_PROJECT", defaults.project),
            bucket=os.getenv("TAXI_GCS_BUCKET", defaults.bucket),
            raw_dir=Path(os.getenv("TAXI_RAW_DIR", defaults.raw_dir)),
            base_url=os.getenv("TAXI_BASE_URL", BASE_URL),
            reference_url=os.getenv("TAXI_REFERENCE_URL", REFERENCE_URL),
            attempts=int(os.getenv("TAXI_HTTP_ATTEMPTS", defaults.attempts)),
            connect_timeout=float(os.getenv("TAXI_CONNECT_TIMEOUT", defaults.connect_timeout)),
            read_timeout=float(os.getenv("TAXI_READ_TIMEOUT", defaults.read_timeout)),
            backoff=float(os.getenv("TAXI_BACKOFF", defaults.backoff)),
            max_backoff=float(os.getenv("TAXI_MAX_BACKOFF", defaults.max_backoff)),
        )

    def __post_init__(self):
        if not 1 <= self.attempts <= 10:
            raise ValueError("TAXI_HTTP_ATTEMPTS must be between 1 and 10")
        if not all(
            math.isfinite(value)
            for value in (self.connect_timeout, self.read_timeout, self.backoff, self.max_backoff)
        ) or not (
            0 < self.connect_timeout
            and 0 < self.read_timeout
            and 0 <= self.backoff <= self.max_backoff
        ):
            raise ValueError("Invalid HTTP timeouts or backoff values")


def month_date(year, month):
    return date(year, month, 1)


def generate_paths(year, month, config=None):
    period = month_date(year, month)
    config = config or Settings.from_env()
    name = f"yellow_tripdata_{period:%Y-%m}.parquet"
    return (
        f"{config.base_url.rstrip('/')}/{name}",
        config.raw_dir / name,
        f"bronze/yellow_taxi/year={period:%Y}/month={period:%m}/{name}",
    )


def source_files(period, config):
    url, local_path, object_path = generate_paths(period.year, period.month, config)
    return (
        (url, local_path, object_path, validate_parquet),
        (
            config.reference_url,
            config.raw_dir / "taxi_zone_lookup.csv",
            REFERENCE_GCS_PATH,
            validate_reference,
        ),
    )


def retry_after_seconds(response):
    value = response.headers.get("Retry-After")
    if value is None:
        return 0.0
    try:
        return max(0, int(value))
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(value)
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            return max(0, (retry_at - datetime.now(timezone.utc)).total_seconds())
        except (ValueError, TypeError, OverflowError):
            return 0.0


def download_file(url, local_path, *, validator=None, config=None, refresh=False):
    """Validate cached files, then retry the whole GET and streamed body as one operation."""
    config = config or Settings.from_env()
    if validator is None:
        validator = {".parquet": validate_parquet, ".csv": validate_reference}.get(
            local_path.suffix
        )
    digest_path = local_path.with_name(f".{local_path.name}.sha256")
    if local_path.is_file() and not refresh:
        try:
            if validator:
                validator(local_path)
                if (
                    digest_path.is_file()
                    and file_integrity(local_path)[2]
                    != digest_path.read_text(encoding="ascii").strip()
                ):
                    raise ValueError("Cached file checksum differs from the recorded download")
            elif not local_path.stat().st_size:
                raise ValueError("Empty cached file")
        except (ValueError, UnicodeError, pa.ArrowInvalid, csv.Error):
            logger.warning("cache_invalid file=%s", local_path.name, exc_info=True)
        else:
            logger.info("cache_hit file=%s bytes=%d", local_path.name, local_path.stat().st_size)
            return local_path

    local_path.parent.mkdir(parents=True, exist_ok=True)
    with requests.Session() as session:
        for attempt in range(1, config.attempts + 1):
            started = time.perf_counter()
            retry_after = 0.0
            temporary = None
            temporary_digest = None
            try:
                digest = hashlib.sha256()
                with session.get(
                    url,
                    stream=True,
                    timeout=(config.connect_timeout, config.read_timeout),
                    headers={"Accept-Encoding": "identity"},
                ) as response:
                    retry_after = retry_after_seconds(response)
                    response.raise_for_status()
                    with tempfile.NamedTemporaryFile(
                        dir=local_path.parent,
                        prefix=f".{local_path.name}.",
                        suffix=".part",
                        delete=False,
                    ) as output:
                        temporary = Path(output.name)
                        for chunk in response.iter_content(chunk_size=CHUNK_SIZE):
                            output.write(chunk)
                            digest.update(chunk)
                if not temporary.stat().st_size:
                    raise ValueError("Empty HTTP response")
                if validator:
                    validator(temporary)
                    with tempfile.NamedTemporaryFile(
                        mode="w",
                        encoding="ascii",
                        dir=local_path.parent,
                        suffix=".part",
                        delete=False,
                    ) as output:
                        temporary_digest = Path(output.name)
                        output.write(digest.hexdigest() + "\n")
                temporary.replace(local_path)
                if temporary_digest is not None:
                    temporary_digest.replace(digest_path)
                elapsed = time.perf_counter() - started
                size = local_path.stat().st_size
                logger.info(
                    "download_complete file=%s bytes=%d seconds=%.3f mib_per_second=%.2f",
                    local_path.name,
                    size,
                    elapsed,
                    size / CHUNK_SIZE / max(elapsed, 1e-6),
                )
                return local_path
            except (*TRANSIENT_IO, requests.HTTPError) as error:
                if isinstance(error, requests.exceptions.SSLError):
                    raise
                if (
                    isinstance(error, requests.HTTPError)
                    and error.response.status_code not in TRANSIENT_STATUS
                ):
                    raise
                if attempt == config.attempts:
                    raise
                delay = min(
                    config.max_backoff, max(retry_after, config.backoff * 2 ** (attempt - 1))
                )
                logger.warning(
                    "download_retry file=%s attempt=%d delay_seconds=%.2f error=%s",
                    local_path.name,
                    attempt,
                    delay,
                    type(error).__name__,
                )
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
                if temporary_digest is not None:
                    temporary_digest.unlink(missing_ok=True)
            time.sleep(delay)


def validate_parquet(file_path):
    # Own the file handle even if Arrow cannot construct a reader for corrupt bytes.
    with file_path.open("rb") as stream, pq.ParquetFile(stream) as parquet:
        if parquet.metadata.num_rows == 0:
            raise ValueError("Dataset contains no records")
        schema = parquet.schema_arrow
        missing = {name for name, (_, _, required) in FIELDS.items() if required} - set(
            schema.names
        )
        if missing:
            raise ValueError(f"Missing columns: {sorted(missing)}")
        for field in schema:
            if field.name not in FIELDS:
                continue
            kind = FIELDS[field.name][1]
            datatype = field.type
            compatible = {
                "integer": pa.types.is_integer(datatype),
                "number": pa.types.is_integer(datatype)
                or pa.types.is_floating(datatype)
                or pa.types.is_decimal(datatype),
                "string": pa.types.is_string(datatype) or pa.types.is_large_string(datatype),
                "timestamp": pa.types.is_timestamp(datatype)
                and datatype.tz is None
                and datatype.unit in {"ms", "us"},
            }
            if not compatible[kind]:
                raise ValueError(f"Incompatible type for {field.name}: {datatype}")
        logger.info(
            "parquet_valid file=%s rows=%d columns=%d row_groups=%d",
            file_path.name,
            parquet.metadata.num_rows,
            len(schema),
            parquet.num_row_groups,
        )
    return True


def read_reference(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        missing = set(REFERENCE_FIELDS) - set(reader.fieldnames or ())
        if missing:
            raise ValueError(f"Missing columns: {sorted(missing)}")
        seen = set()
        rows = []
        for row in reader:
            raw_key = row["LocationID"]
            if not raw_key or not raw_key.strip():
                raise ValueError("LocationID contains missing values")
            try:
                key = int(raw_key)
            except ValueError as error:
                raise ValueError("LocationID must be an integer") from error
            if not 0 < key <= 2**31 - 1:
                raise ValueError("LocationID must be a positive 32-bit integer")
            if key in seen:
                raise ValueError("Duplicate LocationIDs detected")
            seen.add(key)
            rows.append((key, *(row[name] or None for name in REFERENCE_FIELDS[1:])))
    if not rows:
        raise ValueError("Reference dataset is empty")
    return rows


def validate_reference(local_path):
    rows = read_reference(local_path)
    logger.info("reference_valid file=%s rows=%d", local_path.name, len(rows))
    return True


def file_integrity(path):
    crc = google_crc32c.Checksum()
    sha = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
            crc.update(chunk)
            sha.update(chunk)
            size += len(chunk)
    return size, base64.b64encode(crc.digest()).decode("ascii"), sha.hexdigest()


def verify_blob(blob, expected):
    size, crc, sha = expected
    remote_sha = (blob.metadata or {}).get("sha256")
    if blob.size != size or blob.crc32c != crc or (remote_sha is not None and remote_sha != sha):
        raise ValueError(f"Object integrity or immutable revision conflict: {blob.name}")
    return blob


def upload_to_gcs(local_path, gcs_path, *, config=None, bucket=None, content_type=None):
    config = config or Settings.from_env()
    if bucket is None:
        bucket = storage.Client(project=config.project).bucket(config.bucket)
    blob = bucket.blob(gcs_path)
    expected = file_integrity(local_path)
    try:
        blob.reload(timeout=30)
    except NotFound:
        blob.metadata = {"sha256": expected[2]}
        content_type = content_type or {
            ".csv": "text/csv",
            ".parquet": "application/vnd.apache.parquet",
            ".json": "application/json",
        }.get(local_path.suffix, "application/octet-stream")
        started = time.perf_counter()
        try:
            blob.upload_from_filename(
                str(local_path),
                content_type=content_type,
                if_generation_match=0,
                checksum="crc32c",
                crc32c_checksum_value=expected[1],
                retry=DEFAULT_RETRY_IF_GENERATION_SPECIFIED,
                timeout=90,
            )
            event = "upload_complete"
        except PreconditionFailed:
            event = "upload_race"
        blob.reload(timeout=30)
        verify_blob(blob, expected)
        logger.info(
            "%s object=%s bytes=%d seconds=%.3f generation=%s",
            event,
            gcs_path,
            expected[0],
            time.perf_counter() - started,
            blob.generation,
        )
    else:
        verify_blob(blob, expected)
        logger.info(
            "object_verified object=%s bytes=%d generation=%s",
            gcs_path,
            expected[0],
            blob.generation,
        )
    return blob


def run_step(step_name, function, *args, **kwargs):
    started = time.perf_counter()
    try:
        result = function(*args, **kwargs)
    except Exception:
        logger.exception(
            "step_failed step=%s seconds=%.3f", step_name, time.perf_counter() - started
        )
        raise
    logger.info("step_complete step=%s seconds=%.3f", step_name, time.perf_counter() - started)
    return result


def period_arguments(parser):
    parser.add_argument(
        "--year", type=int, default=os.getenv("TAXI_YEAR"), required="TAXI_YEAR" not in os.environ
    )
    parser.add_argument(
        "--month",
        type=int,
        choices=range(1, 13),
        default=os.getenv("TAXI_MONTH"),
        required="TAXI_MONTH" not in os.environ,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    period_arguments(parser)
    parser.add_argument("--local-only", action="store_true", help="Validate and cache without GCS")
    parser.add_argument(
        "--refresh-source", action="store_true", help="Check for revised source bytes"
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    started = time.perf_counter()
    status = "failed"
    try:
        config = Settings.from_env()
        files = source_files(month_date(args.year, args.month), config)
        for url, path, _, validator in files:
            run_step(
                "download",
                download_file,
                url,
                path,
                validator=validator,
                config=config,
                refresh=args.refresh_source,
            )
            run_step("validate", validator, path)
        if not args.local_only:
            bucket = storage.Client(project=config.project).bucket(config.bucket)
            for _, path, object_path, _ in files:
                run_step("upload", upload_to_gcs, path, object_path, config=config, bucket=bucket)
        status = "success"
        return 0
    except Exception:
        logger.exception("ingestion_failed")
        return 1
    finally:
        logger.info(
            "ingestion_finished status=%s seconds=%.3f", status, time.perf_counter() - started
        )


if __name__ == "__main__":
    raise SystemExit(main())
