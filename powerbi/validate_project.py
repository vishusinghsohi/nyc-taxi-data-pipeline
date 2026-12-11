"""Validate the portable Power BI project without connecting to BigQuery."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PAGES = (
    "Executive Overview",
    "Demand Intelligence",
    "Geographic Analysis",
    "Revenue and Trip Performance",
    "Data Quality and Pipeline Monitoring",
)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def named_fields(text, kind):
    names = re.findall(rf"^\t{kind} (?:'([^']+)'|([^\s=]+))", text, re.MULTILINE)
    return {quoted or unquoted for quoted, unquoted in names}


def descendants(node):
    if isinstance(node, dict):
        yield node
        for child in node.values():
            yield from descendants(child)
    elif isinstance(node, list):
        for child in node:
            yield from descendants(child)


def main():
    location = ROOT / "report"
    project = read(location / "NYC PIPELINE.pbip")
    report = location / project["artifacts"][0]["report"]["path"]
    model = (
        report
        / read(report / "definition.pbir")["datasetReference"]["byPath"]["path"]
        / "definition"
    )
    tables = {
        path.stem: path.read_text(encoding="utf-8-sig")
        for path in (model / "tables").glob("*.tmdl")
    }
    check(
        len(tables) == 14 and all("\t\tmode: import" in table for table in tables.values()),
        "Expected 14 Import tables",
    )
    fields = {
        name: {
            kind: named_fields(text, kind.lower()) for kind in ("Column", "Measure", "Hierarchy")
        }
        for name, text in tables.items()
    }
    measure_names = set().union(*(entry["Measure"] for entry in fields.values()))
    reference_dax = (ROOT / "measures.dax").read_text(encoding="utf-8")
    reference_dax = re.sub(r"^//[^\n]*\n", "", reference_dax, flags=re.MULTILINE)
    expected_measures = dict(
        tuple(part.strip() for part in measure.split("=", 1))
        for measure in reference_dax.strip().split("\n\n")
    )
    check(
        len(measure_names) == 28 and measure_names == expected_measures.keys(),
        "DAX measure inventory differs from the guide",
    )
    measures = sum(len(entry["Measure"]) for entry in fields.values())
    check(measures == len(measure_names), "Duplicate DAX measure names")
    formulas = set()
    for table in tables.values():
        for match in re.finditer(
            r"^\tmeasure (?:'([^']+)'|([^\s=]+))[ \t]*=(.*?)(?=^\t{1,2}[^\s]|\Z)",
            table,
            re.MULTILINE | re.DOTALL,
        ):
            quoted, name, formula = match.groups()
            name = quoted or name
            check(
                " ".join(formula.split()) == " ".join(expected_measures[name].split()),
                f"DAX formula differs for {name}",
            )
            formulas.add(name)
    check(formulas == measure_names, "One or more DAX formulas were not parsed")

    relationship_text = (model / "relationships.tmdl").read_text(encoding="utf-8-sig")
    relationships = re.findall(r"^relationship .+\n((?:\t.+\n)+)", relationship_text, re.MULTILINE)
    check(len(relationships) == 16, "Expected 16 relationships")
    expected_dimensions = {
        "Month": 3,
        "Date": 5,
        "Pickup Zone": 4,
        "Drop-off Zone": 1,
        "Map Zone": 1,
        "Payment": 1,
        "Time": 1,
    }
    for relationship in relationships:
        endpoint = re.findall(
            r"^\t(?:from|to)Column: ('[^']+'|[^.]+)\.(\w+)$", relationship, re.MULTILINE
        )
        check(len(endpoint) == 2, "Relationship keys missing")
        for table, column in endpoint:
            check(
                column in fields[table.strip("'")]["Column"],
                f"Unknown relationship key {table}.{column}",
            )
        dimension = endpoint[1][0].strip("'")
        expected_dimensions[dimension] -= 1
        attributes = dict(re.findall(r"^\t(\w+): (\w+)$", relationship, re.MULTILINE))
        check(
            attributes.get("fromCardinality", "many") == "many"
            and attributes.get("toCardinality", "one") == "one",
            "Relationship cardinality changed",
        )
        check(
            attributes.get("crossFilteringBehavior", "oneDirection") == "oneDirection"
            and attributes.get("isActive", "true") == "true",
            "Relationship must filter actively in one direction",
        )
    check(not any(expected_dimensions.values()), "Dimension relationship coverage changed")

    definition = read(report / "definition/report.json")
    for package in definition["resourcePackages"]:
        for item in package["items"]:
            check(
                (report / "StaticResources" / package["name"] / item["path"]).is_file(),
                f"Missing report resource {item['path']}",
            )
    page_root = report / "definition/pages"
    page_order = read(page_root / "pages.json")["pageOrder"]
    check(len(page_order) == len(PAGES), "Expected five report pages")
    visual_counts = {}
    geography = []
    for page_id, name in zip(page_order, PAGES, strict=True):
        page = read(page_root / page_id / "page.json")
        check(
            page["displayName"] == name and (page["width"], page["height"]) == (1920, 1080),
            f"Unexpected page layout {name}",
        )
        visuals = [read(file) for file in (page_root / page_id / "visuals").glob("*/visual.json")]
        visual_counts[name] = len(visuals)
        visual_ids = {visual["name"] for visual in visuals}
        check(len(visual_ids) == len(visuals), f"Duplicate visual ID on {name}")
        syncs = [
            entry["visual"]["syncGroup"] for entry in visuals if "syncGroup" in entry["visual"]
        ]
        check(
            syncs == [{"groupName": "year_month", "fieldChanges": True, "filterChanges": True}],
            f"Missing global month sync on {name}",
        )
        for visual in visuals:
            position = visual["position"]
            check(
                0 <= position["x"]
                and position["x"] + position["width"] <= page["width"]
                and 0 <= position["y"]
                and position["y"] + position["height"] <= page["height"],
                f"Visual outside {name} canvas: {visual['name']}",
            )
            config = visual["visual"]
            if config["visualType"] == "listSlicer":
                check(
                    not any(
                        "filter" in item.get("properties", {})
                        for item in config.get("objects", {}).get("general", [])
                    ),
                    f"Saved slicer selection on {name}",
                )
            for node in descendants(config):
                for kind in ("Column", "Measure", "Hierarchy"):
                    field = node.get(kind)
                    if isinstance(field, dict):
                        entity = field.get("Expression", {}).get("SourceRef", {}).get("Entity")
                        field_name = field.get("Property", field.get("Hierarchy"))
                        if entity and field_name:
                            check(
                                field_name in fields[entity][kind],
                                f"Unknown visual field {entity}.{field_name}",
                            )
        for interaction in page.get("visualInteractions", []):
            check(
                {interaction["source"], interaction["target"]} <= visual_ids,
                f"Unknown visual interaction on {name}",
            )
        if name == "Geographic Analysis":
            geography = [entry["visual"] for entry in visuals]

    shape = next(config for config in geography if config["visualType"] == "shapeMap")
    bindings = shape["query"]["queryState"]
    check(
        bindings["Category"]["projections"][0]["queryRef"] == "Map Zone.zone_map_id"
        and bindings["Value"]["projections"][0]["queryRef"] == "ZoneDemand.Pickup Trips",
        "Shape map bindings changed",
    )
    asset = shape["objects"]["shape"][0]["properties"]["map"]["geoJson"]["content"]["expr"][
        "ResourcePackageItem"
    ]
    topology = read(report / "StaticResources" / asset["PackageName"] / asset["ItemName"])
    geometries = topology["objects"]["taxi_zones"]["geometries"]
    ids = {int(geometry["properties"]["LocationID"]) for geometry in geometries}
    check(
        ids == set(range(1, 264)) and len(geometries) == 263,
        "Taxi zone boundaries differ from the 263 mapped IDs",
    )
    print(
        json.dumps(
            {
                "import_tables": len(tables),
                "relationships": len(relationships),
                "dax_measures": measures,
                "page_visuals": visual_counts,
                "map_shapes": len(ids),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
