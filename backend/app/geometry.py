from __future__ import annotations
import json
import math
from fastapi import HTTPException
from pyproj import Geod
from shapely.geometry import shape, mapping
from shapely.validation import explain_validity

GEOD = Geod(ellps="WGS84")


def validate_polygon_geojson(value):
    try:
        if not isinstance(value, dict) or value.get("type") != "Polygon":
            raise ValueError("Chỉ hỗ trợ GeoJSON Polygon.")
        coordinates = value.get("coordinates", [])
        if sum(len(r) for r in coordinates) > 2000:
            raise ValueError("Polygon vượt quá 2000 đỉnh.")
        for ring in coordinates:
            for point in ring:
                if (
                    len(point) != 2
                    or isinstance(point[0], bool)
                    or isinstance(point[1], bool)
                ):
                    raise ValueError("Tọa độ phải gồm kinh độ và vĩ độ.")
                lon, lat = map(float, point)
                if not (
                    math.isfinite(lon)
                    and math.isfinite(lat)
                    and -180 <= lon <= 180
                    and -90 <= lat <= 90
                ):
                    raise ValueError("Tọa độ không hợp lệ trong WGS84.")
        polygon = shape(value)
        if polygon.is_empty or not polygon.is_valid:
            raise ValueError(explain_validity(polygon))
        from shapely.geometry.polygon import orient

        polygon = orient(polygon, sign=1.0)
        area = abs(GEOD.geometry_area_perimeter(polygon)[0])
        if area < 1:
            raise ValueError("Diện tích tối thiểu 1 m².")
        if area > 1_000_000_000:
            raise ValueError("Diện tích vượt ngưỡng vùng trồng 100.000 ha.")
        return json.loads(json.dumps(mapping(polygon))), area
    except (ValueError, TypeError, KeyError, IndexError) as exc:
        raise HTTPException(422, f"Polygon không hợp lệ: {exc}") from exc


def validate_province(db, geometry, province_code=None):
    from .models import ProvinceBoundary

    polygon = shape(geometry)
    if province_code:
        province = db.get(ProvinceBoundary, province_code)
        if not province:
            raise HTTPException(422, "Mã tỉnh không thuộc danh mục 34 tỉnh/thành.")
        if not province.geometry_json:
            raise HTTPException(
                409,
                "Chưa nhập ranh giới có nguồn/giấy phép của tỉnh; không thể xác minh vị trí.",
            )
        if not shape(province.geometry_json).covers(polygon):
            raise HTTPException(422, "Polygon nằm ngoài ranh giới tỉnh đã chọn.")
        return province_code
    for province in db.query(ProvinceBoundary).filter(
        ProvinceBoundary.geometry_json.is_not(None)
    ):
        if shape(province.geometry_json).covers(polygon):
            return province.code
    return None
