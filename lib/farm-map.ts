import { area, difference, feature, featureCollection, pointOnFeature } from "@turf/turf";
import type { GrowingArea } from "@/lib/api";

export type Coordinate = [number, number];
export type ProvinceGeometry = GeoJSON.Polygon | GeoJSON.MultiPolygon;
export type ProvinceBoundary = {
  code: string;
  name: string;
  geometry: ProvinceGeometry | null;
  bounds: [number, number, number, number] | null;
  source: string | null;
  license: string | null;
  referenceOnly?: boolean;
};

const cropColors = ["#16803c", "#7c3aed", "#dc2626", "#d97706", "#2563eb", "#b45309", "#0f766e"];

export function cropColor(crop: string) {
  let hash = 0;
  for (const letter of crop.normalize("NFC").trim().toLocaleLowerCase("vi")) {
    hash = (Math.imul(hash, 31) + letter.codePointAt(0)!) | 0;
  }
  return cropColors[(hash >>> 0) % cropColors.length];
}

export function areaInProvince(item: GrowingArea, province: ProvinceBoundary) {
  if (!province.geometry || !item.boundaryGeojson) return false;
  if (item.provinceCode) return item.provinceCode === province.code;
  // Compatibility for older records that have geometry but no saved province code.
  try {
    const outside = difference(featureCollection([feature<ProvinceGeometry>(item.boundaryGeojson), feature<ProvinceGeometry>(province.geometry)]));
    return !outside || area(outside) < 1;
  } catch {
    return false;
  }
}

export function outsideProvinceMask(geometry: ProvinceGeometry) {
  const world: GeoJSON.Polygon = { type: "Polygon", coordinates: [[[-180, -85], [180, -85], [180, 85], [-180, 85], [-180, -85]]] };
  return difference(featureCollection([feature<ProvinceGeometry>(world), feature<ProvinceGeometry>(geometry)]));
}

export function areaLabelPosition(geometry: GeoJSON.Polygon): Coordinate {
  return pointOnFeature(feature(geometry)).geometry.coordinates as Coordinate;
}
