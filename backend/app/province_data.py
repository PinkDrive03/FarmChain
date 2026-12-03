import json
from functools import lru_cache
from pathlib import Path
from sqlalchemy import select, insert, update

DIRECTORY = Path(__file__).resolve().parents[1] / "data"


@lru_cache(maxsize=1)
def bundled_provinces():
    path = DIRECTORY / "vietnam-provinces-2025.geojson"
    if not path.exists():
        return {}
    manifest = json.loads(
        (DIRECTORY / "vietnam-provinces-2025.provenance.json").read_text(
            encoding="utf8"
        )
    )
    return {
        f["properties"]["code"]: {
            "geometry": f["geometry"],
            "source": manifest["source"],
            "license": manifest["sourceLicense"],
            "referenceOnly": True,
            "attribution": manifest["attribution"],
        }
        for f in json.loads(path.read_text(encoding="utf8"))["features"]
    }


def install_bundled_provinces(connection):
    from .database import Base, utcnow
    from .provinces import PROVINCES
    from shapely.geometry import shape

    table = Base.metadata.tables["province_boundary"]
    current = {r["code"]: r for r in connection.execute(select(table)).mappings()}
    shapes = {}
    for code, record in bundled_provinces().items():
        existing = current.get(code)
        # Preserve admin-imported boundaries; bundled data only fills missing geometry.
        if existing and existing["geometry_json"]:
            shapes[code] = shape(existing["geometry_json"])
            continue
        values = {
            "name": PROVINCES[code],
            "geometry_json": record["geometry"],
            "source_url": record["source"],
            "license": record["license"],
            "imported_at": utcnow(),
        }
        if existing:
            connection.execute(
                update(table).where(table.c.code == code).values(**values)
            )
        else:
            connection.execute(insert(table).values(code=code, **values))
        shapes[code] = shape(record["geometry"])
    areas = Base.metadata.tables["planting_area"]
    for row in connection.execute(
        select(areas.c.area_id, areas.c.boundary_geojson).where(
            areas.c.province_code.is_(None), areas.c.boundary_geojson.is_not(None)
        )
    ).mappings():
        geometry = shape(row["boundary_geojson"])
        matching = [
            code for code, boundary in shapes.items() if boundary.covers(geometry)
        ]
        if len(matching) == 1:
            connection.execute(
                update(areas)
                .where(areas.c.area_id == row["area_id"])
                .values(province_code=matching[0])
            )


def is_bundled_province_row(row):
    from .provinces import PROVINCES

    bundled = bundled_provinces().get(row["code"])
    return bool(
        bundled
        and row["name"] == PROVINCES[row["code"]]
        and row["geometry_json"] == bundled["geometry"]
        and row["source_url"] == bundled["source"]
        and row["license"] == bundled["license"]
    )
