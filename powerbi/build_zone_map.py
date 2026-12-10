"""Build a Power BI TopoJSON map keyed by the official TLC LocationID."""

import argparse
import csv
import io
import json
import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile

import requests

TLC_SHAPES = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zones.zip"
TLC_LOOKUP = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path(".runtime/taxi-map"))
    args = parser.parse_args()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    source = requests.get(TLC_SHAPES, timeout=(10, 45))
    source.raise_for_status()
    with ZipFile(io.BytesIO(source.content)) as archive:
        for extension in (".shp", ".shx", ".dbf", ".prj"):
            name = f"taxi_zones{extension}"
            entry = next(item for item in archive.namelist() if Path(item).name == name)
            (output_dir / name).write_bytes(archive.read(entry))
    output = output_dir / "taxi-zones.topojson"
    npx = shutil.which("npx.cmd") or shutil.which("npx")
    if not npx:
        raise RuntimeError("Install Node.js to run the pinned mapshaper converter")
    subprocess.run(
        [
            npx,
            "--yes",
            "--package",
            "mapshaper@0.8.21",
            "mapshaper",
            "taxi_zones.shp",
            "-proj",
            "wgs84",
            "-filter-fields",
            "LocationID",
            "-dissolve",
            "LocationID",
            "-simplify",
            "15%",
            "keep-shapes",
            "-each",
            "LocationID=String(LocationID)",
            "-o",
            "format=topojson",
            "id-field=LocationID",
            output.name,
        ],
        cwd=output_dir,
        check=True,
        timeout=200,
    )
    lookup = requests.get(TLC_LOOKUP, timeout=(10, 30))
    lookup.raise_for_status()
    official_keys = {
        str(int(row["LocationID"])) for row in csv.DictReader(io.StringIO(lookup.text))
    }
    topology = json.loads(output.read_text(encoding="utf-8"))
    zones = [feature for layer in topology["objects"].values() for feature in layer["geometries"]]
    shape_keys = {str(feature["id"]) for feature in zones}
    if len(zones) != len(shape_keys) or not shape_keys or not shape_keys <= official_keys:
        raise ValueError("Shape keys are empty, duplicated or absent from the official lookup")
    print(
        f"{output} | {len(shape_keys)} verified zone keys | no polygon: {sorted(official_keys - shape_keys)}"
    )


if __name__ == "__main__":
    main()
