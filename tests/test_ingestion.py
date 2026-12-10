from dataclasses import replace
from unittest.mock import Mock

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from google.api_core.exceptions import NotFound, PreconditionFailed
from requests import HTTPError
from requests.exceptions import ChunkedEncodingError

from src import ingest_data as ingest

from .mock_server import serve

REFERENCE = b"LocationID,Borough,Zone,service_zone\n1,EWR,Airport,EWR\n"
OK = 200, b"complete body", {}
SHORT = 200, b"partial", {"Content-Length": "2000000"}


def test_dynamic_paths(config):
    config = replace(config, base_url="https://example.org/trips/")
    url, local_path, object_path = ingest.generate_paths(2026, 9, config)
    assert url == "https://example.org/trips/yellow_tripdata_2026-09.parquet"
    assert local_path == config.raw_dir / "yellow_tripdata_2026-09.parquet"
    assert object_path == "bronze/yellow_taxi/year=2026/month=09/yellow_tripdata_2026-09.parquet"


def test_successful_download_and_valid_cache(config, trip_file):
    local = config.raw_dir / "download.parquet"
    with serve((200, trip_file.read_bytes(), {})) as (url, paths):
        assert ingest.download_file(url, local, config=config) == local
        assert ingest.download_file(url, local, config=config) == local
        assert paths == ["/"]
    assert local.read_bytes() == trip_file.read_bytes()


@pytest.mark.parametrize("status", [503, 429])
def test_transient_http_retry(config, monkeypatch, status):
    config = replace(config, backoff=1, max_backoff=15)
    delays = []
    monkeypatch.setattr(ingest.time, "sleep", delays.append)
    with serve((status, b"", {"Retry-After": "4"}), OK) as (url, paths):
        assert (
            ingest.download_file(url, config.raw_dir / "raw", config=config).read_bytes() == OK[1]
        )
        assert len(paths) == 2
    assert delays == [4]


def test_retry_exhaustion(config):
    with serve((503, b"", {})) as (url, paths):
        with pytest.raises(HTTPError):
            ingest.download_file(url, config.raw_dir / "data", config=config)
        assert len(paths) == config.attempts


def test_permanent_404(config):
    with serve((404, b"", {})) as (url, paths):
        with pytest.raises(HTTPError):
            ingest.download_file(url, config.raw_dir / "data", config=config)
        assert len(paths) == 1


def test_interrupted_download_cleanup(config):
    target = config.raw_dir / "new"
    with serve(SHORT) as (url, paths):
        with pytest.raises(ChunkedEncodingError):
            ingest.download_file(url, target, config=config)
        assert len(paths) == config.attempts
    assert not target.exists()
    assert list(config.raw_dir.iterdir()) == []


def test_interrupted_download_restarts_from_first_byte(config):
    with serve(SHORT, OK) as (url, paths):
        local = ingest.download_file(url, config.raw_dir / "new", config=config)
        assert local.read_bytes() == OK[1]
        assert len(paths) == 2
    assert list(config.raw_dir.iterdir()) == [local]


def test_corrupt_cache_is_replaced_after_validation(config, trip_file):
    target = config.raw_dir / "bad.parquet"
    target.write_bytes(b"invalid footer")
    with serve((200, trip_file.read_bytes(), {})) as (url, paths):
        ingest.download_file(url, target, config=config)
        assert len(paths) == 1
    assert target.read_bytes() == trip_file.read_bytes()


def test_invalid_refresh_preserves_existing_good_file(config):
    target = config.raw_dir / "lookup.csv"
    target.write_bytes(REFERENCE)
    with serve((200, b"no,keys\na,b\n", {})) as (url, paths):
        with pytest.raises(ValueError, match="Missing columns"):
            ingest.download_file(url, target, config=config, refresh=True)
        assert len(paths) == 1
    assert target.read_bytes() == REFERENCE
    assert list(config.raw_dir.iterdir()) == [target]


def test_valid_structure_with_changed_cached_bytes_is_downloaded_again(config):
    target = config.raw_dir / "lookup.csv"
    with serve((200, REFERENCE, {})) as (url, paths):
        ingest.download_file(url, target, config=config)
        target.write_bytes(REFERENCE.replace(b"Airport", b"Changed"))
        assert ingest.validate_reference(target)
        ingest.download_file(url, target, config=config)
        assert paths == ["/", "/"]
    assert target.read_bytes() == REFERENCE


def test_corrupted_parquet(tmp_path):
    target = tmp_path / "broken.parquet"
    target.write_bytes(b"not parquet")
    with pytest.raises(pa.ArrowInvalid):
        ingest.validate_parquet(target)


@pytest.mark.parametrize(
    ("bad_data", "expected"),
    [
        ("missing", "Missing columns"),
        ("empty", "no records"),
        ("type", "Incompatible type"),
    ],
)
def test_parquet_contract(trip_file, bad_data, expected):
    table = pq.read_table(trip_file)
    if bad_data == "missing":
        table = table.drop(["PULocationID"])
    elif bad_data == "empty":
        table = table.slice(0, 0)
    else:
        table = table.set_column(
            table.schema.get_field_index("PULocationID"), "PULocationID", pa.array(["1"])
        )
    pq.write_table(table, trip_file)
    with pytest.raises(ValueError, match=expected):
        ingest.validate_parquet(trip_file)


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        (b",Queens,Second,Boro\n", "missing values"),
        (b"01,Queens,Duplicate,Boro\n", "Duplicate LocationIDs"),
        (b"abc,Queens,Bad,Boro\n", "must be an integer"),
    ],
)
def test_bad_reference_keys(tmp_path, line, expected):
    local = tmp_path / "reference.csv"
    local.write_bytes(REFERENCE + line)
    with pytest.raises(ValueError, match=expected):
        ingest.validate_reference(local)


@pytest.mark.parametrize("scenario", ["existing", "new", "race", "different"])
def test_gcs_immutability_and_integrity(trip_file, scenario):
    size, crc, sha = ingest.file_integrity(trip_file)
    blob = Mock(name="blob", size=size, crc32c=crc, metadata={"sha256": sha}, generation=42)
    if scenario in {"new", "race"}:
        blob.reload.side_effect = [NotFound("absent"), None]
    if scenario == "race":
        blob.upload_from_filename.side_effect = PreconditionFailed("race")
    if scenario == "different":
        blob.crc32c = "changed"
    bucket = Mock()
    bucket.blob.return_value = blob
    if scenario == "different":
        with pytest.raises(ValueError, match="immutable revision conflict"):
            ingest.upload_to_gcs(trip_file, "bronze/object", bucket=bucket)
        blob.upload_from_filename.assert_not_called()
    else:
        assert ingest.upload_to_gcs(trip_file, "bronze/object", bucket=bucket) is blob
        if scenario == "existing":
            blob.upload_from_filename.assert_not_called()
        else:
            assert blob.upload_from_filename.call_args.kwargs["if_generation_match"] == 0
            assert blob.upload_from_filename.call_args.kwargs["checksum"] == "crc32c"


def test_ingestion_failure_status(config, monkeypatch):
    monkeypatch.setattr(ingest.Settings, "from_env", lambda: config)
    upload = Mock()
    monkeypatch.setattr(ingest, "upload_to_gcs", upload)
    with serve((404, b"", {})) as (url, _):
        monkeypatch.setenv("TAXI_BASE_URL", url)
        config = replace(config, base_url=url)
        assert ingest.main(["--year", "2024", "--month", "1"]) == 1
    upload.assert_not_called()
