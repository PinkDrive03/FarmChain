from shapely.geometry import shape
from app.province_data import bundled_provinces
from app.models import CropType
from app.database import SessionLocal
from test_upgrade import client_for


POLYGON = {
    "type": "Polygon",
    "coordinates": [
        [
            [105.635, 10.46],
            [105.638, 10.46],
            [105.638, 10.463],
            [105.635, 10.463],
            [105.635, 10.46],
        ]
    ],
}


def test_all_34_provinces_have_valid_bounded_reference_geometry():
    bundled = bundled_provinces()
    assert len(bundled) == 34
    with client_for("FARMER") as farmer:
        provinces = farmer.get("/api/geo/provinces").json()["items"]
        assert len(provinces) == 34 and all(p["boundaryAvailable"] for p in provinces)
        for p in provinces:
            response = farmer.get("/api/geo/provinces/" + p["code"])
            assert response.status_code == 200, response.text
            record = response.json()
            geometry = shape(record["geometry"])
            assert geometry.is_valid and not geometry.is_empty
            assert record["bounds"] == list(geometry.bounds)


def test_free_text_crop_is_saved_and_reused_across_refresh_and_case():
    name = "Sầu riêng thử nghiệm Ri6"
    with client_for("FARMER") as farmer:
        first = farmer.post(
            "/api/farmer/areas",
            json={
                "name": "Vườn nhập loại cây thủ công",
                "crop_name": name,
                "province_code": "82",
                "boundary_geojson": POLYGON,
            },
        )
        assert first.status_code == 201, first.text
        area = first.json()["area"]
        assert area["crop"] == name and area["provinceCode"] == "82"
        second = farmer.post(
            "/api/farmer/areas",
            json={
                "name": "Vườn cùng cây đã có",
                "crop_name": name.upper(),
                "province_code": "82",
                "boundary_geojson": POLYGON,
            },
        )
        assert second.status_code == 201, second.text
        assert second.json()["area"]["cropTypeId"] == area["cropTypeId"]
        refreshed = farmer.get("/api/planting-areas").json()["items"]
        assert (
            next(x for x in refreshed if x["id"] == area["id"])["boundaryGeojson"]
            == area["boundaryGeojson"]
        )
        rejected = farmer.post(
            "/api/farmer/areas",
            json={
                "name": "Vùng ngoài tỉnh",
                "crop_name": "Cây kiểm thử ngoài tỉnh",
                "province_code": "01",
                "boundary_geojson": POLYGON,
            },
        )
        assert rejected.status_code == 422
        with SessionLocal() as db:
            assert (
                db.query(CropType)
                .filter_by(crop_name="Cây kiểm thử ngoài tỉnh")
                .count()
                == 0
            )
        changed = farmer.patch(
            "/api/farmer/areas/" + area["id"],
            json={
                "name": area["name"],
                "crop_name": "Bưởi da xanh thử nghiệm",
                "province_code": "82",
                "expected_version": area["version"],
                "boundary_geojson": POLYGON,
            },
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["area"]["crop"] == "Bưởi da xanh thử nghiệm"
