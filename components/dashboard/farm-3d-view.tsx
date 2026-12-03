"use client";
import { useT } from "@/components/language-provider";

import { useMemo } from "react";
import { Canvas } from "@react-three/fiber";
import { ContactShadows, OrbitControls } from "@react-three/drei";
import { booleanPointInPolygon, point } from "@turf/turf";
import * as THREE from "three";
import type { GrowingArea } from "@/lib/api";

type LocalPoint = { x: number; z: number };

export default function Farm3DView({ area }: { area: GrowingArea }) {
  const uiText = useT();
  const model = useMemo(() => buildModel(area.boundaryGeojson), [area.boundaryGeojson]);

  if (!area.boundaryGeojson || !model) {
    return (
      <div className="grid min-h-[460px] place-items-center rounded-2xl bg-gradient-to-br from-farm-50 to-emerald-100 p-6 text-center text-sm text-slate-600">
        {uiText("Vùng trồng này chưa có ranh giới Polygon để dựng mô hình 3D. ")}</div>
    );
  }

  const category = cropCategory(area.crop);
  const plants = plantPositions(area.boundaryGeojson, model);

  return (
    <div className="relative min-h-[460px] overflow-hidden rounded-2xl border border-emerald-200 bg-gradient-to-b from-sky-100 via-emerald-50 to-emerald-100">
      <Canvas shadows dpr={[1, 1.5]} camera={{ position: [12, 13, 16], fov: 42, near: 0.1, far: 150 }}>
        <color attach="background" args={["#e8f7ef"]} />
        <fog attach="fog" args={["#e8f7ef", 34, 75]} />
        <ambientLight intensity={1.5} />
        <hemisphereLight args={["#dff4ff", "#486a3e", 1.1]} />
        <directionalLight
          castShadow
          position={[10, 18, 8]}
          intensity={2.2}
          shadow-mapSize-width={1024}
          shadow-mapSize-height={1024}
          shadow-camera-left={-18}
          shadow-camera-right={18}
          shadow-camera-top={18}
          shadow-camera-bottom={-18}
        />
        <mesh receiveShadow rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.48, 0]}>
          <circleGeometry args={[25, 64]} />
          <meshStandardMaterial color="#d9ead2" roughness={1} />
        </mesh>
        <mesh castShadow receiveShadow rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
          <extrudeGeometry args={[model.shape, { depth: 0.48, bevelEnabled: true, bevelSize: 0.08, bevelThickness: 0.08, bevelSegments: 2 }]} />
          <meshStandardMaterial color="#6b8c42" roughness={0.88} />
        </mesh>
        <lineSegments rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.53, 0]}>
          <edgesGeometry args={[model.topGeometry]} />
          <lineBasicMaterial color="#07583a" linewidth={2} />
        </lineSegments>
        {plants.map((position, index) => (
          <Plant key={`${position.x}-${position.z}-${index}`} position={position} category={category} />
        ))}
        <ContactShadows position={[0, -0.46, 0]} opacity={0.38} scale={42} blur={2.2} far={22} />
        <OrbitControls
          makeDefault
          enablePan
          enableZoom
          minDistance={9}
          maxDistance={42}
          minPolarAngle={0.35}
          maxPolarAngle={Math.PI / 2.15}
          target={[0, 0.3, 0]}
        />
      </Canvas>
      <div className="pointer-events-none absolute left-4 top-4 rounded-xl border border-white/70 bg-white/85 px-3 py-2 shadow-sm backdrop-blur">
        <p className="font-bold text-farm-950">{area.name}</p>
        <p className="text-xs text-slate-600">{area.crop} · {formatArea(area.areaSquareMeters)}</p>
      </div>
      <div className="pointer-events-none absolute bottom-4 left-4 right-4 rounded-xl border border-amber-200 bg-amber-50/95 px-3 py-2 text-xs leading-5 text-amber-950 shadow-sm">
        {uiText("Mô hình minh họa, không phải dữ liệu đo đạc. ")}</div>
    </div>
  );
}

function Plant({ position, category }: { position: LocalPoint; category: ReturnType<typeof cropCategory> }) {
  const scale = category === "tree" ? 0.72 : category === "rice" ? 0.48 : 0.55;
  if (category === "tree") {
    return (
      <group position={[position.x, 0.55, position.z]} scale={scale}>
        <mesh castShadow position={[0, 0.45, 0]}><cylinderGeometry args={[0.09, 0.13, 0.9, 7]} /><meshStandardMaterial color="#76502d" /></mesh>
        <mesh castShadow position={[0, 1.15, 0]}><icosahedronGeometry args={[0.52, 1]} /><meshStandardMaterial color="#2e8a43" roughness={0.8} /></mesh>
        <mesh castShadow position={[0.26, 1.08, 0.1]}><sphereGeometry args={[0.32, 8, 7]} /><meshStandardMaterial color="#55a943" roughness={0.85} /></mesh>
      </group>
    );
  }
  if (category === "rice") {
    return (
      <group position={[position.x, 0.48, position.z]} scale={scale}>
        {[-0.18, 0, 0.18].map((offset) => (
          <mesh key={offset} castShadow position={[offset, 0.42 + Math.abs(offset), offset / 3]} rotation={[0, 0, -offset * 1.6]}>
            <cylinderGeometry args={[0.025, 0.045, 0.9, 5]} />
            <meshStandardMaterial color={offset === 0 ? "#8ebc35" : "#5e9d35"} />
          </mesh>
        ))}
      </group>
    );
  }
  if (category === "vegetable") {
    return (
      <group position={[position.x, 0.48, position.z]} scale={scale}>
        {[[0, 0], [0.22, 0.08], [-0.2, 0.1], [0.06, -0.2]].map(([x, z], index) => (
          <mesh key={index} castShadow position={[x, 0.28 + index * 0.025, z]} scale={[1, 0.6, 1]}>
            <sphereGeometry args={[0.3, 8, 6]} />
            <meshStandardMaterial color={index % 2 ? "#4c9e43" : "#2f7f3f"} roughness={0.9} />
          </mesh>
        ))}
      </group>
    );
  }
  return (
    <group position={[position.x, 0.48, position.z]} scale={scale}>
      <mesh castShadow position={[0, 0.45, 0]}><coneGeometry args={[0.34, 0.95, 8]} /><meshStandardMaterial color="#438d42" roughness={0.9} /></mesh>
    </group>
  );
}

function buildModel(boundary: GeoJSON.Polygon | null) {
  if (!boundary?.coordinates[0]?.length) return null;
  const ring = boundary.coordinates[0].slice(0, -1);
  const centerLongitude = ring.reduce((sum, coordinate) => sum + coordinate[0], 0) / ring.length;
  const centerLatitude = ring.reduce((sum, coordinate) => sum + coordinate[1], 0) / ring.length;
  const latitudeScale = 111_320;
  const longitudeScale = Math.cos(centerLatitude * Math.PI / 180) * latitudeScale;
  const meters = ring.map(([longitude, latitude]) => ({
    x: (longitude - centerLongitude) * longitudeScale,
    z: (latitude - centerLatitude) * latitudeScale,
  }));
  const extent = Math.max(
    ...meters.map(({ x }) => Math.abs(x)),
    ...meters.map(({ z }) => Math.abs(z)),
    1,
  );
  const scale = 9 / extent;
  const local = meters.map(({ x, z }) => ({ x: x * scale, z: z * scale }));
  const shape = new THREE.Shape();
  local.forEach(({ x, z }, index) => index === 0 ? shape.moveTo(x, z) : shape.lineTo(x, z));
  shape.closePath();
  return {
    centerLongitude,
    centerLatitude,
    longitudeScale,
    latitudeScale,
    scale,
    shape,
    topGeometry: new THREE.ShapeGeometry(shape),
  };
}

function plantPositions(boundary: GeoJSON.Polygon, model: NonNullable<ReturnType<typeof buildModel>>): LocalPoint[] {
  const ring = boundary.coordinates[0];
  const longitudes = ring.map((coordinate) => coordinate[0]);
  const latitudes = ring.map((coordinate) => coordinate[1]);
  const minLongitude = Math.min(...longitudes);
  const maxLongitude = Math.max(...longitudes);
  const minLatitude = Math.min(...latitudes);
  const maxLatitude = Math.max(...latitudes);
  const columns = 9;
  const rows = 9;
  const positions: LocalPoint[] = [];
  for (let row = 0; row < rows; row += 1) {
    for (let column = 0; column < columns; column += 1) {
      const longitude = minLongitude + ((column + 0.5 + (row % 2) * 0.18) / columns) * (maxLongitude - minLongitude);
      const latitude = minLatitude + ((row + 0.5) / rows) * (maxLatitude - minLatitude);
      if (!booleanPointInPolygon(point([longitude, latitude]), boundary)) continue;
      positions.push({
        x: (longitude - model.centerLongitude) * model.longitudeScale * model.scale,
        z: (latitude - model.centerLatitude) * model.latitudeScale * model.scale,
      });
      if (positions.length >= 64) return positions;
    }
  }
  return positions;
}

function cropCategory(crop: string) {
  const normalized = crop.toLocaleLowerCase("vi");
  if (["xoài", "cam", "bưởi", "chanh", "sầu riêng", "nhãn", "vải", "cây ăn quả"].some((name) => normalized.includes(name))) return "tree" as const;
  if (["lúa", "gạo", "nếp"].some((name) => normalized.includes(name))) return "rice" as const;
  if (["rau", "cải", "xà lách", "cà chua", "ớt", "dưa"].some((name) => normalized.includes(name))) return "vegetable" as const;
  return "other" as const;
}

function formatArea(squareMeters: number) {
  return squareMeters >= 10_000
    ? `${new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 }).format(squareMeters / 10_000)} ha`
    : `${new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 0 }).format(squareMeters)} m²`;
}
