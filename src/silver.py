"""Publish a reconciled Spark candidate with an immutable Silver manifest."""

import json
import logging
import os
import tempfile
from pathlib import Path

from google.api_core.exceptions import NotFound, PreconditionFailed
from google.cloud.storage.retry import DEFAULT_RETRY_IF_GENERATION_SPECIFIED

from .ingest_data import file_integrity, upload_to_gcs, verify_blob

logger = logging.getLogger(__name__)
OBJECT_KINDS = {"trips", "quarantine", "quality", "zones"}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".part", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(json.dumps(value, indent=2, sort_keys=True).encode("utf-8"))
            stream.write(b"\n")
            stream.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_manifest(bucket, name):
    blob = bucket.blob(name)
    try:
        return json.loads(blob.download_as_bytes(timeout=30, checksum="crc32c"))
    except NotFound:
        return None


def verify_manifest(bucket, manifest):
    if set(manifest["objects"]) != OBJECT_KINDS or not all(manifest["objects"].values()):
        raise ValueError("Silver manifest must reference all four outputs")
    names = set()
    for entries in manifest["objects"].values():
        for entry in entries:
            if entry["name"] in names:
                raise ValueError(f"Duplicate object in Silver manifest: {entry['name']}")
            names.add(entry["name"])
            blob = bucket.blob(entry["name"])
            blob.reload(timeout=30)
            verify_blob(blob, (entry["size"], entry["crc32c"], entry["sha256"]))
            if str(blob.generation) != entry["generation"]:
                raise ValueError(f"Published Silver generation changed: {blob.name}")
    return manifest


def verify_publication(bucket, manifest, period, revision, input_generations):
    if (manifest["source_month"], manifest["revision"]) != (period.isoformat(), revision):
        raise ValueError("Silver manifest month or revision differs from its object path")
    if manifest["input_generations"] != input_generations:
        raise ValueError("Bronze generation changed after this revision was published")
    return verify_manifest(bucket, manifest)


def publish(bucket, output, period, revision, metrics, input_generations):
    partition = f"year={period:%Y}/month={period:%m}"
    marker = f"silver/manifests/{partition}/{revision}.json"
    existing = read_manifest(bucket, marker)
    if existing is not None:
        return verify_publication(bucket, existing, period, revision, input_generations)

    # Retry the same Spark candidate's object names after a partial upload.
    attempt = Path(output).name
    prefixes = {
        "trips": f"silver/yellow_taxi/{partition}/{revision}/{attempt}",
        "quarantine": f"silver/quarantine/{partition}/{revision}/{attempt}",
        "quality": f"silver/data_quality/{partition}/{revision}/{attempt}",
        "zones": f"silver/reference/taxi_zones/{input_generations['reference_sha256']}",
    }
    objects = {}
    for kind, prefix in prefixes.items():
        objects[kind] = []
        for path in sorted((Path(output) / kind).glob("part-*.parquet")):
            size, crc, sha = file_integrity(path)
            name = f"{prefix}/{sha}.parquet" if kind == "zones" else f"{prefix}/{path.name}"
            blob = upload_to_gcs(path, name, bucket=bucket)
            objects[kind].append(
                {
                    "name": name,
                    "size": size,
                    "crc32c": crc,
                    "sha256": sha,
                    "generation": str(blob.generation),
                }
            )
        if not objects[kind]:
            raise ValueError(f"No Silver files for {kind}")
    manifest = {
        "revision": revision,
        "source_month": period.isoformat(),
        "metrics": metrics,
        "input_generations": input_generations,
        "objects": objects,
    }
    try:
        bucket.blob(marker).upload_from_string(
            json.dumps(manifest, sort_keys=True),
            content_type="application/json",
            if_generation_match=0,
            checksum="crc32c",
            retry=DEFAULT_RETRY_IF_GENERATION_SPECIFIED,
            timeout=30,
        )
    except PreconditionFailed:
        logger.warning("silver_publish_race marker=%s unreferenced_attempt=%s", marker, attempt)
    committed = read_manifest(bucket, marker)
    if committed is None:
        raise ValueError("Silver manifest did not commit")
    return verify_publication(bucket, committed, period, revision, input_generations)
