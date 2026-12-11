import base64
from datetime import date

import google_crc32c
import pytest
from google.api_core.exceptions import Forbidden, NotFound, PreconditionFailed

from src.silver import publish, verify_manifest

MONTH = date(2024, 1, 1)
INPUTS = {"trip": "41", "reference": "42", "reference_sha256": "zones"}
MARKER = "silver/manifests/year=2024/month=01/test-revision.json"


class Bucket:
    def __init__(self):
        self.objects = {}
        self.fail_prefix = None
        self.before_manifest = None
        self.sequence = 0

    def blob(self, name):
        return Blob(self, name)


class Blob:
    def __init__(self, bucket, name):
        self.bucket = bucket
        self.name = name
        self.metadata = None

    def reload(self, **kwargs):
        try:
            data, self.generation, self.metadata = self.bucket.objects[self.name]
        except KeyError:
            raise NotFound(self.name) from None
        self.size = len(data)
        self.crc32c = base64.b64encode(google_crc32c.Checksum(data).digest()).decode()

    def download_as_bytes(self, **kwargs):
        self.reload()
        return self.bucket.objects[self.name][0]

    def upload_from_filename(self, filename, **kwargs):
        from pathlib import Path

        self.upload(Path(filename).read_bytes(), kwargs)

    def upload_from_string(self, data, **kwargs):
        if self.bucket.before_manifest:
            callback, self.bucket.before_manifest = self.bucket.before_manifest, None
            callback()
        self.upload(data.encode(), kwargs)

    def upload(self, data, kwargs):
        assert kwargs["if_generation_match"] == 0
        assert kwargs["checksum"] == "crc32c"
        if self.bucket.fail_prefix and self.name.startswith(self.bucket.fail_prefix):
            raise Forbidden("synthetic upload denial")
        if self.name in self.bucket.objects:
            raise PreconditionFailed(self.name)
        self.bucket.sequence += 1
        self.bucket.objects[self.name] = (data, self.bucket.sequence, self.metadata)


def candidate(root, name):
    path = root / name
    for kind in ("trips", "quarantine", "quality", "zones"):
        (path / kind).mkdir(parents=True)
        (path / kind / "part-0.parquet").write_bytes(kind.encode())
    return path


def test_silver_partial_publication_resumes_and_preserves_generations(tmp_path):
    bucket = Bucket()
    output = candidate(tmp_path, "attempt-a")
    bucket.fail_prefix = "silver/quarantine/"
    with pytest.raises(Forbidden, match="synthetic upload denial"):
        publish(bucket, output, MONTH, "test-revision", {"records": 1}, INPUTS)
    assert MARKER not in bucket.objects
    partial = bucket.objects.copy()
    assert len(partial) == 1

    bucket.fail_prefix = None
    manifest = publish(bucket, output, MONTH, "test-revision", {"records": 1}, INPUTS)
    assert all(bucket.objects[name] == object_ for name, object_ in partial.items())
    committed = bucket.objects.copy()
    other = candidate(tmp_path, "attempt-b")
    assert publish(bucket, other, MONTH, "test-revision", {"ignored": True}, INPUTS) == manifest
    assert bucket.objects == committed
    with pytest.raises(ValueError, match="Bronze generation changed"):
        publish(bucket, other, MONTH, "test-revision", {}, {**INPUTS, "trip": "43"})
    assert bucket.objects == committed


def test_silver_concurrent_candidates_adopt_the_winner(tmp_path):
    bucket = Bucket()
    one = candidate(tmp_path, "attempt-a")
    two = candidate(tmp_path, "attempt-b")
    winner = []
    bucket.before_manifest = lambda: winner.append(
        publish(bucket, two, MONTH, "test-revision", {"winner": True}, INPUTS)
    )
    result = publish(bucket, one, MONTH, "test-revision", {"winner": False}, INPUTS)
    assert result == winner[0]
    assert sum(name.endswith(".json") for name in bucket.objects) == 1
    referenced = {entry["name"] for entries in result["objects"].values() for entry in entries}
    unreferenced = bucket.objects.keys() - referenced - {MARKER}
    assert len(unreferenced) == 3 and all("attempt-a" in name for name in unreferenced)


def test_silver_rejects_generation_replacement_and_incomplete_manifests(tmp_path):
    bucket = Bucket()
    manifest = publish(bucket, candidate(tmp_path, "attempt"), MONTH, "test-revision", {}, INPUTS)
    entry = manifest["objects"]["trips"][0]
    data, generation, metadata = bucket.objects[entry["name"]]
    bucket.objects[entry["name"]] = (data, generation + 20, metadata)
    with pytest.raises(ValueError, match="Silver generation changed"):
        verify_manifest(bucket, manifest)
    manifest["objects"]["trips"] = []
    with pytest.raises(ValueError, match="all four outputs"):
        verify_manifest(bucket, manifest)
