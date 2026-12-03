"""Reproducible reference map: dissolve licensed geoBoundaries features into 2025 units.

The source is generalized historical geometry, not a legal/cadastral boundary.
"""

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unicodedata

from shapely import make_valid
from shapely.geometry import shape, mapping
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.provinces import PROVINCES

GROUPS = {
    "01": ["Hà Nội"],
    "04": ["Cao Bằng"],
    "08": ["Tuyên Quang", "Hà Giang"],
    "11": ["Điện Biên"],
    "12": ["Lai Châu"],
    "14": ["Sơn La"],
    "15": ["Lào Cai", "Yên Bái"],
    "19": ["Thái Nguyên", "Bắc Kạn"],
    "20": ["Lạng Sơn"],
    "22": ["Quảng Ninh"],
    "24": ["Bắc Ninh", "Bắc Giang"],
    "25": ["Phú Thọ", "Vĩnh Phúc", "Hòa Bình"],
    "31": ["Hải Phòng", "Hải Dương"],
    "33": ["Hưng Yên", "Thái Bình"],
    "37": ["Ninh Bình", "Hà Nam", "Nam Định"],
    "38": ["Thanh Hóa"],
    "40": ["Nghệ An"],
    "42": ["Hà Tĩnh"],
    "44": ["Quảng Trị", "Quảng Bình"],
    "46": ["Thừa Thiên Huế"],
    "48": ["Đà Nẵng", "Quảng Nam"],
    "51": ["Quảng Ngãi", "Kon Tum"],
    "52": ["Gia Lai", "Bình Định"],
    "56": ["Khánh Hòa", "Ninh Thuận"],
    "66": ["Đắk Lắk", "Phú Yên"],
    "68": ["Lâm Đồng", "Đắk Nông", "Bình Thuận"],
    "75": ["Đồng Nai", "Bình Phước"],
    "79": ["Ho Chi Minh", "Bình Dương", "Bà Rịa–Vũng Tàu", "Côn Đảo"],
    "80": ["Tây Ninh", "Long An"],
    "82": ["Đồng Tháp", "Tiền Giang"],
    "86": ["Vĩnh Long", "Bến Tre", "Trà Vinh"],
    "91": ["An Giang", "Kiên Giang"],
    "92": ["Cần Thơ", "Hậu Giang", "Sóc Trăng"],
    "96": ["Cà Mau", "Bạc Liêu"],
}


def key(value):
    return unicodedata.normalize("NFC", value.strip()).casefold()


def main():
    source = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(tempfile.gettempdir()) / "farmchain-geoboundaries-vnm.geojson"
    )
    metadata = (
        Path(sys.argv[2])
        if len(sys.argv) > 2
        else Path(tempfile.gettempdir()) / "farmchain-geoboundaries-meta.json"
    )
    if source.exists() and metadata.exists():
        raw = source.read_bytes()
        meta = json.loads(metadata.read_text(encoding="utf8"))
    else:
        import httpx

        manifest_path = (
            Path(__file__).resolve().parents[1]
            / "data"
            / "vietnam-provinces-2025.provenance.json"
        )
        provenance = json.loads(manifest_path.read_text(encoding="utf8"))
        response = httpx.get(provenance["source"], timeout=30, follow_redirects=True)
        response.raise_for_status()
        raw = response.content
        if hashlib.sha256(raw).hexdigest() != provenance["sourceSha256"]:
            raise RuntimeError("Source checksum mismatch")
        meta = provenance["sourceMetadata"]
    data = json.loads(raw)
    if meta["boundaryLicense"] != "Public Domain":
        raise RuntimeError("Unexpected source license")
    by_name = {key(f["properties"]["shapeName"]): f for f in data["features"]}
    expected = {key(name) for group in GROUPS.values() for name in group}
    if expected != set(by_name) or set(GROUPS) != set(PROVINCES):
        raise RuntimeError("Incomplete province crosswalk")
    features = []
    for code, names in GROUPS.items():
        geometry = unary_union(
            [make_valid(shape(by_name[key(name)]["geometry"])) for name in names]
        )
        if (
            geometry.geom_type not in {"Polygon", "MultiPolygon"}
            or not geometry.is_valid
        ):
            raise RuntimeError(f"Invalid geometry: {code}")
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "code": code,
                    "name": PROVINCES[code],
                    "mergedFrom": names,
                },
                "geometry": mapping(geometry),
            }
        )
    output = {"type": "FeatureCollection", "features": features}
    directory = Path(__file__).resolve().parents[1] / "data"
    directory.mkdir(exist_ok=True)
    (directory / "vietnam-provinces-2025.geojson").write_text(
        json.dumps(output, ensure_ascii=False, separators=(",", ":")), encoding="utf8"
    )
    manifest = {
        "source": meta["gjDownloadURL"],
        "sourceLicense": meta["boundaryLicense"],
        "sourceYear": meta["boundaryYear"],
        "sourceSha256": hashlib.sha256(raw).hexdigest(),
        "attribution": "geoBoundaries / Wikimedia contributors",
        "administrativeCrosswalk": "Nghị quyết 202/2025/QH15; Quyết định 19/2025/QĐ-TTg",
        "method": "Union of historical province geometries using the 2025 merger crosswalk",
        "limitation": "Generalized reference geometry; not an official legal or cadastral boundary.",
        "sourceMetadata": meta,
    }
    (directory / "vietnam-provinces-2025.provenance.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(
        f"Built {len(features)} reference province boundaries from {len(by_name)} source features."
    )


if __name__ == "__main__":
    main()
