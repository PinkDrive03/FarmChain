"use client";
import { useT } from "@/components/language-provider";

import { useEffect, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import type { GeoJSONSource, Map as FarmMap, Marker } from "maplibre-gl";
import { booleanPointInPolygon, feature, point } from "@turf/turf";
import type { GrowingArea } from "@/lib/api";
import { areaLabelPosition, cropColor, outsideProvinceMask, type Coordinate, type ProvinceBoundary } from "@/lib/farm-map";

type Props = {
  areas: GrowingArea[];
  selectedId?: string;
  focusAreaId?: string;
  draft: Coordinate[];
  editMode: "view" | "draw" | "edit";
  province: ProvinceBoundary | null;
  onSelect: (id: string) => void;
  onDraftChange: (coordinates: Coordinate[]) => void;
  onError: (message: string) => void;
};

const vietnamBounds: [[number, number], [number, number]] = [[101, 7.5], [117, 24]];
const empty = (): GeoJSON.FeatureCollection => ({ type: "FeatureCollection", features: [] });

export default function GrowingAreaMap(props: Props) {
  const uiText = useT();
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<FarmMap | null>(null);
  const current = useRef(props);
  current.current = props;
  const [loadedMap, setLoadedMap] = useState<FarmMap | null>(null);
  const [mapError, setMapError] = useState("");
  const savedMarkers = useRef<Marker[]>([]);
  const draftMarkers = useRef<Marker[]>([]);

  useEffect(() => {
    if (!container.current) return;
    // MapLibre 6's worker needs an explicit same-origin URL in Next/Turbopack.
    maplibregl.setWorkerUrl(`/vendor/maplibre/${maplibregl.getVersion()}/maplibre-gl-worker.mjs`);
    const map = new maplibregl.Map({
      container: container.current,
      center: [106, 16], zoom: 4.7, minZoom: 3, maxZoom: 20,
      maxBounds: vietnamBounds, renderWorldCopies: false, attributionControl: false,
      style: { version: 8, sources: { osm: { type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, attribution: "© OpenStreetMap contributors" } }, layers: [{ id: "osm", type: "raster", source: "osm" }] },
    });
    mapRef.current = map;
    map.addControl(new maplibregl.NavigationControl(), "top-right");
    map.addControl(new maplibregl.AttributionControl({ compact: true }), "bottom-right");
    map.on("error", (event) => {
      if (/worker/i.test(event.error?.message ?? "")) setMapError("Không tải được lớp vùng trồng. Hãy tải lại trang.");
    });
    map.on("load", () => {
      for (const id of ["province-mask", "province-boundary", "farm-areas", "farm-draft"]) {
        map.addSource(id, { type: "geojson", data: empty() });
      }
      map.addLayer({ id: "province-mask", source: "province-mask", type: "fill", paint: { "fill-color": "#f1f5f2", "fill-opacity": 1 } });
      map.addLayer({ id: "province-outline", source: "province-boundary", type: "line", paint: { "line-color": "#166534", "line-width": 2.5 } });
      map.addLayer({ id: "farm-area-fill", source: "farm-areas", type: "fill", paint: {
        "fill-color": ["get", "color"], "fill-opacity": ["case", ["get", "selected"], 0.48, 0.27],
      } });
      map.addLayer({ id: "farm-area-halo", source: "farm-areas", type: "line", paint: { "line-color": "#fff", "line-width": ["case", ["get", "selected"], 7, 4] } });
      map.addLayer({ id: "farm-area-outline", source: "farm-areas", type: "line", paint: { "line-color": ["get", "color"], "line-width": ["case", ["get", "selected"], 4, 2] } });
      map.addLayer({ id: "farm-draft-fill", source: "farm-draft", type: "fill", filter: ["==", ["geometry-type"], "Polygon"], paint: { "fill-color": "#f59e0b", "fill-opacity": 0.38 } });
      map.addLayer({ id: "farm-draft-line", source: "farm-draft", type: "line", filter: ["!=", ["geometry-type"], "Point"], paint: { "line-color": "#92400e", "line-width": 3, "line-dasharray": [2, 1] } });
      map.on("mouseenter", "farm-area-fill", () => { map.getCanvas().style.cursor = "pointer"; });
      map.on("mouseleave", "farm-area-fill", () => { map.getCanvas().style.cursor = current.current.editMode === "view" ? "" : "crosshair"; });
      setLoadedMap(map); // Use the map instance, not a stale ready boolean after StrictMode remounts.
    });
    map.on("click", (event) => {
      const state = current.current;
      if (state.editMode === "view") {
        if (map.getLayer("farm-area-fill")) {
          const id = map.queryRenderedFeatures(event.point, { layers: ["farm-area-fill"] })[0]?.properties?.id;
          if (typeof id === "string") state.onSelect(id);
        }
        return;
      }
      const coordinate: Coordinate = [round(event.lngLat.lng), round(event.lngLat.lat)];
      if (!insideProvince(coordinate, state.province)) {
        state.onError("Chỉ được khoanh vùng bên trong tỉnh/thành đang chọn."); return;
      }
      state.onDraftChange([...state.draft, coordinate]);
    });
    const observer = new ResizeObserver(() => map.resize());
    observer.observe(container.current);
    return () => {
      observer.disconnect();
      savedMarkers.current.forEach((marker) => marker.remove());
      draftMarkers.current.forEach((marker) => marker.remove());
      mapRef.current = null;
      map.remove();
    };
  }, []);

  useEffect(() => {
    if (!loadedMap || loadedMap !== mapRef.current) return;
    const features: GeoJSON.Feature<GeoJSON.Polygon>[] = props.areas.flatMap((item) => item.boundaryGeojson ? [{
      type: "Feature", geometry: item.boundaryGeojson,
      properties: { id: item.id, name: item.name, color: cropColor(item.crop), selected: item.id === props.selectedId },
    }] : []);
    (loadedMap.getSource("farm-areas") as GeoJSONSource).setData({ type: "FeatureCollection", features });
    savedMarkers.current.forEach((marker) => marker.remove());
    savedMarkers.current = props.areas.flatMap((item) => {
      if (!item.boundaryGeojson || (props.editMode === "edit" && item.id === props.selectedId)) return [];
      const label = document.createElement("button");
      label.type = "button";
      label.className = "farm-area-map-label";
      label.dataset.areaId = item.id;
      label.dataset.selected = String(item.id === props.selectedId);
      label.setAttribute("aria-label", `Chọn vùng trồng ${item.name}`);
      label.style.setProperty("--crop-color", cropColor(item.crop));
      const dot = document.createElement("span"); dot.className = "farm-area-map-dot";
      const text = document.createElement("span"); text.textContent = item.name;
      label.append(dot, text);
      label.addEventListener("click", (event) => { event.stopPropagation(); if (current.current.editMode === "view") current.current.onSelect(item.id); });
      return [new maplibregl.Marker({ element: label, anchor: "bottom" }).setLngLat(areaLabelPosition(item.boundaryGeojson)).addTo(loadedMap)];
    });
  }, [loadedMap, props.areas, props.selectedId, props.editMode]);

  useEffect(() => {
    if (!loadedMap || loadedMap !== mapRef.current) return;
    const geometry = props.province?.geometry;
    const mask = geometry ? outsideProvinceMask(geometry) : null;
    (loadedMap.getSource("province-mask") as GeoJSONSource).setData(mask ?? empty());
    (loadedMap.getSource("province-boundary") as GeoJSONSource).setData(geometry ? feature(geometry) : empty());
    const bounds = props.province?.bounds;
    if (bounds) {
      loadedMap.setMaxBounds([[bounds[0], bounds[1]], [bounds[2], bounds[3]]]);
      loadedMap.fitBounds([[bounds[0], bounds[1]], [bounds[2], bounds[3]]], { padding: 28, duration: 400 });
    } else {
      loadedMap.setMaxBounds(vietnamBounds);
      loadedMap.fitBounds(vietnamBounds, { padding: 24, duration: 400 });
    }
  }, [loadedMap, props.province]);

  useEffect(() => {
    if (!loadedMap || loadedMap !== mapRef.current || props.editMode !== "view") return;
    const selected = props.areas.find((item) => item.id === props.focusAreaId);
    if (!selected?.boundaryGeojson) return;
    const bounds = new maplibregl.LngLatBounds();
    selected.boundaryGeojson.coordinates[0].forEach((coordinate) => bounds.extend(coordinate as Coordinate));
    loadedMap.fitBounds(bounds, { padding: 70, maxZoom: 17, duration: 450 });
  }, [loadedMap, props.focusAreaId, props.areas, props.editMode]);

  useEffect(() => {
    if (!loadedMap || loadedMap !== mapRef.current) return;
    loadedMap.getCanvas().style.cursor = props.editMode === "view" ? "" : "crosshair";
    const features: GeoJSON.Feature[] = [];
    if (props.draft.length >= 3) features.push(feature({ type: "Polygon", coordinates: [[...props.draft, props.draft[0]]] }));
    else if (props.draft.length === 2) features.push(feature({ type: "LineString", coordinates: props.draft }));
    (loadedMap.getSource("farm-draft") as GeoJSONSource).setData({ type: "FeatureCollection", features });
    draftMarkers.current.forEach((marker) => marker.remove());
    draftMarkers.current = props.editMode === "view" ? [] : props.draft.map((coordinate, index) => {
      const element = document.createElement("button");
      element.type = "button"; element.className = "farm-area-draft-vertex";
      element.textContent = String(index + 1); element.setAttribute("aria-label", `Kéo đỉnh ${index + 1}`);
      element.addEventListener("click", (event) => event.stopPropagation());
      const marker = new maplibregl.Marker({ element, draggable: true }).setLngLat(coordinate).addTo(loadedMap);
      marker.on("dragend", () => {
        const position = marker.getLngLat(); const next: Coordinate = [round(position.lng), round(position.lat)];
        if (!insideProvince(next, current.current.province)) {
          marker.setLngLat(coordinate); current.current.onError("Đỉnh vùng trồng phải nằm trong tỉnh/thành đang chọn."); return;
        }
        current.current.onDraftChange(current.current.draft.map((value, i) => i === index ? next : value));
      });
      return marker;
    });
  }, [loadedMap, props.draft, props.editMode]);

  return <div className="relative">
    <div ref={container} className="growing-area-canvas h-[500px] w-full overflow-hidden rounded-2xl border border-farm-200 bg-farm-50" aria-label={uiText("Bản đồ Polygon vùng trồng")} />
    {!loadedMap && !mapError && <p role="status" className="pointer-events-none absolute left-3 top-3 rounded border border-farm-200 bg-white px-3 py-2 text-sm text-farm-950">{uiText("Đang tải bản đồ…")}</p>}
    {mapError && <p role="alert" className="absolute inset-x-3 top-3 rounded border border-red-200 bg-white p-3 text-sm text-red-800">{mapError}</p>}
  </div>;
}

function insideProvince(coordinate: Coordinate, province: ProvinceBoundary | null) {
  return Boolean(province?.geometry && booleanPointInPolygon(point(coordinate), feature(province.geometry)));
}
function round(value: number) { return Math.round(value * 10_000_000) / 10_000_000; }
