"use client";
import { useT, UiText } from "@/components/language-provider";

import dynamic from "next/dynamic";
import Link from "next/link";
import { seasonHref, type FarmerData } from "@/lib/farmer";
import { useCallback, useEffect, useMemo, useState } from "react";
import { area as turfArea, kinks, polygon as turfPolygon } from "@turf/turf";
import { Box, Check, Map as MapIcon, MapPin, Pencil, Plus, RotateCcw, Trash2 } from "lucide-react";
import { useDashboardPreferences } from "@/components/dashboard/dashboard-preferences";
import { api, formatDateTime, type CultivationEntry, type GrowingArea, type Role } from "@/lib/api";
import { areaInProvince, cropColor, type Coordinate, type ProvinceBoundary } from "@/lib/farm-map";



type EditMode = "view" | "draw" | "edit";
type CropType = { id: string; name: string; variety: string | null };
type Province = { code: string; name: string; boundaryAvailable: boolean };

const GrowingAreaMap = dynamic(() => import("./growing-area-map"), { ssr: false, loading: () => <div className="growing-area-map-loading grid h-[500px] place-items-center bg-farm-50 text-sm"><UiText text={"Đang tải bản đồ…"}/></div> });

const areaCopy = {
  vi: { title: "Bản đồ vùng trồng", map2d: "Bản đồ 2D", model3d: "Mô hình 3D", search: "Tìm", searching: "Đang tìm…", searchLabel: "Tìm địa điểm", searchPlaceholder: "Tìm xã, huyện, tỉnh tại Việt Nam…", select3d: "Chọn một vùng trồng để xem mô hình 3D.", scope: "vùng trong phạm vi", noArea: "Chưa có vùng trồng", edit: "Sửa", create: "Tạo vùng", choose: "Chọn vùng trồng", area: "Diện tích", crop: "Cây trồng", organization: "Đơn vị quản lý", status: "Trạng thái", active: "Đang hoạt động", vertices: "Số đỉnh", seasons: "Mùa vụ", noSeason: "Chưa khai báo mùa vụ.", ongoing: "Đang tiếp diễn", emptyScope: "Chưa có vùng trồng trong phạm vi", emptyFarmer: "Chọn Tạo vùng và đánh dấu ranh giới trực tiếp trên bản đồ.", emptyReadonly: "Vùng trồng sẽ xuất hiện khi có lô liên quan đúng quyền của bạn.", activity: "Nhật ký canh tác liên quan", noActivity: "Chưa có nhật ký canh tác cho vùng này.", locked: "Đã khóa" },
  en: { title: "Growing area map", map2d: "2D map", model3d: "3D model", search: "Search", searching: "Searching…", searchLabel: "Search location", searchPlaceholder: "Search commune, district or province in Vietnam…", select3d: "Select a growing area to view its 3D model.", scope: "areas in scope", noArea: "No growing area", edit: "Edit", create: "Create area", choose: "Choose growing area", area: "Area", crop: "Crop", organization: "Managing organization", status: "Status", active: "Active", vertices: "Vertices", seasons: "Crop seasons", noSeason: "No crop season has been declared.", ongoing: "Ongoing", emptyScope: "No growing areas in scope", emptyFarmer: "Select Create area, then mark its boundary directly on the map.", emptyReadonly: "Growing areas will appear when related lots enter your authorized scope.", activity: "Related cultivation log", noActivity: "No cultivation activity has been recorded for this area.", locked: "Locked" },
} as const;

export function GrowingAreaPanel({
  areas,
  entries,
  role,
  farmerData,
  onSaved,
}: {
  areas: GrowingArea[];
  entries: CultivationEntry[];
  role: Role;
  farmerData?: FarmerData;
  onSaved?: () => void;
}) {
  const uiText = useT();
  const { locale } = useDashboardPreferences();
  const copy = areaCopy[locale];
  const [items, setItems] = useState(areas);
  const [selectedId, setSelectedId] = useState(areas[0]?.id ?? "");
  const [editMode, setEditMode] = useState<EditMode>("view");
  const [draft, setDraft] = useState<Coordinate[]>([]);
  const [cropTypes, setCropTypes] = useState<CropType[]>([]);
  const [name, setName] = useState("");
  const [cropName, setCropName] = useState("");
  const [provinceCode, setProvinceCode] = useState(areas[0]?.provinceCode ?? "");
  const [provinces, setProvinces] = useState<Province[]>([]);
  const [province, setProvince] = useState<ProvinceBoundary | null>(null);
  const [provinceLoading, setProvinceLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [saving, setSaving] = useState(false);
  const [showHistory,setShowHistory]=useState(false);
  const filteredItems = useMemo(() => {
    const visible=role==="FARMER"&&!showHistory?items.filter(item=>item.showOnCultivationMap!==false):items;
    return provinceCode ? (province?.code===provinceCode?visible.filter(item=>areaInProvince(item,province)):[]):visible;
  }, [items, province, provinceCode,role,showHistory]);
  const selected = editMode === "draw" ? undefined : filteredItems.find((item) => item.id === selectedId) ?? filteredItems[0];
  const legend = [...new Set(filteredItems.map((item) => item.crop))];
  const logs = entries.filter((entry) => entry.areaId === selected?.id);
  const preview = useMemo(() => validateDraft(draft), [draft]);

  useEffect(() => {
    setItems(areas);
    setSelectedId((current) => current || areas[0]?.id || "");
  }, [areas]);

  const loadAreas = useCallback(async () => {
    const result = await api<{ items: GrowingArea[] }>("/api/planting-areas");
    setItems(result.items);
    setSelectedId((current) => result.items.some((item) => item.id === current) ? current : result.items[0]?.id ?? "");
  }, []);

  useEffect(() => {
    Promise.all([
      loadAreas(),
      api<{ items: Province[] }>("/api/geo/provinces").then((result) => setProvinces(result.items)),
      api<{ cropTypes: CropType[] }>("/api/catalogs").then((result) => {
        setCropTypes(result.cropTypes);

      }),
    ]).catch((caught: unknown) => setError(errorMessage(caught)));
  }, [loadAreas]);

  useEffect(() => {
    if (!provinceCode) { setProvince(null); setProvinceLoading(false); return; }
    const request = new AbortController();
    setProvince(null);
    setProvinceLoading(true);
    api<ProvinceBoundary>(`/api/geo/provinces/${provinceCode}`, { signal: request.signal })
      .then((result) => {
        if (!result.geometry) throw new Error("Chưa có ranh giới cho tỉnh/thành này.");
        setProvince(result);
      })
      .catch((caught: unknown) => { if (!request.signal.aborted) setError(errorMessage(caught)); })
      .finally(() => { if (!request.signal.aborted) setProvinceLoading(false); });
    return () => request.abort();
  }, [provinceCode]);

  function changeProvince(code: string) {
    setProvinceCode(code);
    setSelectedId("");
    setError("");
    setNotice("");
  }

  function beginCreate() {
    if (!province?.geometry || provinceLoading) { setError("Hãy chọn tỉnh/thành phố trước khi khoanh vùng trồng."); return; }
    setSelectedId("");
    setEditMode("draw");
    setDraft([]);
    setName("");
    setCropName("");
    setError("");
    setNotice("Nhấp lần lượt trên bản đồ để tạo các đỉnh Polygon.");
  }

  function beginEdit() {
    if (!selected?.boundaryGeojson || !selected.canEdit) return;
    if (!province?.geometry) { setError("Hãy chọn tỉnh/thành phố chứa vùng trồng trước khi chỉnh sửa."); return; }
    setEditMode("edit");
    setDraft(selected.boundaryGeojson.coordinates[0].slice(0, -1) as Coordinate[]);
    setName(selected.name);
    setCropName(selected.crop);
    setError("");
    setNotice("Kéo các điểm hoặc nhấp bản đồ để thêm đỉnh mới.");
  }

  function cancelEdit() {
    setEditMode("view");
    setDraft([]);
    setError("");
    setNotice("");
    if (!selectedId && items[0]) setSelectedId(items[0].id);
  }

  async function saveArea() {
    setError("");
    setNotice("");
    if (!name.trim() || cropName.trim().length < 2) {
      setError("Hãy nhập tên vùng trồng và loại cây (từ 2 ký tự).");
      return;
    }
    if (!preview.polygon || preview.error) {
      setError(preview.error || "Polygon chưa hợp lệ.");
      return;
    }
    setSaving(true);
    try {
      if (!province?.geometry) throw new Error("Hãy chọn tỉnh/thành phố trước khi lưu.");
      const payload = { name: name.trim(), crop_name: cropName.trim(), boundary_geojson: preview.polygon, province_code: province.code, ...(editMode === "edit" && selected?.version ? { expected_version: selected.version } : {}) };
      const result = editMode === "edit" && selected
        ? await api<{ area: GrowingArea }>(`/api/farmer/areas/${selected.id}`, { method: "PATCH", body: JSON.stringify(payload) })
        : await api<{ area: GrowingArea }>("/api/farmer/areas", { method: "POST", body: JSON.stringify(payload) });
      setItems(current => [result.area, ...current.filter(item => item.id !== result.area.id)]);
      onSaved?.();
      setSelectedId(result.area.id);
      setEditMode("view");
      setDraft([]);
      setNotice(editMode === "edit" ? "Đã cập nhật vùng trồng. Vùng đã chọn được tô màu và gắn tên trên bản đồ." : "Đã lưu vùng trồng. Ranh giới và tên vùng được hiển thị trên bản đồ.");
    } catch (caught: unknown) {
      setError(errorMessage(caught));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="growing-area-panel space-y-5" data-editing={editMode !== "view"} data-tour={editMode !== "view" ? "area-editor" : undefined}>
      <section data-reveal className="overflow-hidden rounded-lg border border-farm-200 bg-white">
        <div className="border-b border-farm-100 bg-farm-900 px-5 py-5 text-white sm:px-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div><h2 className="mt-1 text-2xl font-black tracking-tight">{uiText(copy.title)}</h2></div>
          </div>
        </div>

        <div className={`growing-area-layout grid gap-0 ${role === "FARMER" ? "grid-cols-1" : "xl:grid-cols-[minmax(0,1.55fr)_minmax(330px,.65fr)]"}`}>
          <div className={`growing-area-map-pane min-w-0 border-b border-farm-100 p-4 sm:p-5 ${role === "FARMER" ? "" : "xl:border-b-0 xl:border-r"}`}>
            <div className="mb-3 flex flex-wrap items-end gap-2">
              {role==="FARMER"&&<label className="text-sm font-bold text-slate-700">{uiText("Hiển thị vùng")}<select aria-label={uiText("Hiển thị vùng")} className="field-control mt-2" value={showHistory?"all":"growing"} onChange={e=>setShowHistory(e.target.value==="all")}><option value="growing">{uiText("Đang canh tác")}</option><option value="all">{uiText("Tất cả / lịch sử")}</option></select></label>}
              <label className="min-w-0 flex-1 text-sm font-bold text-slate-700">{uiText("Tỉnh / thành phố ")}<select data-tour="province" aria-label={uiText("Tỉnh / thành phố")} value={provinceCode} onChange={(event) => changeProvince(event.target.value)} disabled={editMode !== "view" || saving} className="field-control mt-2">
                  <option value="">{uiText("Toàn Việt Nam")}</option>
                  {provinces.map((item) => <option key={item.code} value={item.code}>{item.name}</option>)}
                </select>
              </label>
              {provinceCode && editMode === "view" && <button type="button" onClick={() => changeProvince("")} className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-farm-300 bg-white px-3 text-sm font-bold text-farm-900"><RotateCcw size={15} /> {uiText(" Toàn quốc")}</button>}
            </div>
            <div className="relative block">
              <GrowingAreaMap areas={filteredItems} selectedId={selected?.id} focusAreaId={selectedId} draft={draft} editMode={editMode} province={province} onSelect={setSelectedId} onDraftChange={setDraft} onError={setError} />
              {provinceLoading && <div role="status" className="absolute inset-0 grid place-items-center rounded-2xl bg-white/90 text-sm font-semibold text-farm-950">{uiText("Đang tải ranh giới tỉnh/thành…")}</div>}
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-slate-700" aria-label={uiText("Chú giải cây trồng")}>
              {legend.map((crop) => <span key={crop} className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm" style={{ backgroundColor: cropColor(crop) }} />{crop}</span>)}
              {selected && <span role="status" className="font-bold text-farm-950">{uiText("Đang chọn: ")}{selected.name} · {formatArea(selected.areaSquareMeters)}</span>}
              {province && <span className="ml-auto text-slate-500">{uiText("Ranh giới tham khảo · ")}<a href={province.source ?? "https://www.geoboundaries.org"} target="_blank" rel="noreferrer" className="underline">{uiText("Nguồn bản đồ")}</a></span>}
            </div>

            {editMode !== "view" && <div className="mt-4 rounded-2xl border border-amber-200 bg-amber-50 p-4">
              <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="font-bold text-amber-950">{editMode === "draw" ? uiText("Tạo ranh giới mới") : uiText("Chỉnh sửa ranh giới")}</p><p className="mt-1 text-sm text-amber-900">{uiText("Nhấp bản đồ để thêm đỉnh; kéo chấm xanh để điều chỉnh. Có thể xóa từng đỉnh bên dưới.")}</p></div><button type="button" onClick={() => setDraft([])} className="inline-flex min-h-9 items-center gap-2 rounded-lg border border-amber-300 bg-white px-3 text-sm font-bold text-amber-950"><RotateCcw size={15} /> {uiText(" Vẽ lại")}</button></div>
              <div className="mt-3 flex flex-wrap gap-2">{draft.map((coordinate, index) => <button key={`${coordinate.join("-")}-${index}`} type="button" onClick={() => setDraft((current) => current.filter((_, pointIndex) => pointIndex !== index))} className="inline-flex items-center gap-2 rounded-lg border border-amber-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:border-red-300 hover:text-red-700">{index + 1}. {coordinate[1].toFixed(5)}, {coordinate[0].toFixed(5)} <Trash2 size={13} /></button>)}</div>
              <p className={`mt-3 inline-flex items-center gap-2 text-sm font-semibold ${preview.error ? "text-red-700" : "text-emerald-800"}`}>{preview.error ? preview.error : <><Check size={16} /> {uiText(" Polygon hợp lệ · ")}{formatArea(preview.squareMeters)}</>}</p>
            </div>}
          </div>

          <aside className="growing-area-details min-w-0 bg-white p-5 sm:p-6">
            {editMode === "view" ? <>
              <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-xs font-bold uppercase tracking-[.15em] text-farm-600">{filteredItems.length} {uiText(copy.scope)}</p><h3 className="mt-1 text-xl font-black text-farm-950">{uiText(selected?.name ?? copy.noArea)}</h3></div><div className="flex gap-2">{selected?.canEdit && selected.boundaryGeojson && <button type="button" onClick={beginEdit} className="inline-flex min-h-10 items-center gap-2 rounded-lg border border-farm-300 bg-white px-3 text-sm font-bold text-farm-900 hover:bg-farm-50"><Pencil size={15} /> {uiText(copy.edit)}</button>}{role === "FARMER" && <button type="button" data-tour="create-area" onClick={beginCreate} className="inline-flex min-h-10 items-center gap-2 rounded-lg bg-farm-900 px-3 text-sm font-bold text-white hover:bg-farm-700"><Plus size={16} /> {uiText(copy.create)}</button>}</div></div>
              {filteredItems.length > 0 && <label className="mt-5 block text-sm font-bold text-slate-700">{uiText(copy.choose)}<select value={selected?.id ?? ""} onChange={(event) => setSelectedId(event.target.value)} className="field-control mt-2">{filteredItems.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.crop}</option>)}</select></label>}
              {selected ? <>
                {role === "FARMER" ? <><dl className="mt-5 grid grid-cols-2 gap-3"><Info label={uiText(copy.area)} value={formatArea(selected.areaSquareMeters)} /><Info label={uiText(copy.crop)} value={selected.crop}/></dl><details className="app-map-extra"><summary>{uiText("Thông tin vùng trồng")}</summary><dl className="grid grid-cols-2 gap-3"><Info label={uiText(copy.organization)} value={selected.organization} wide/><Info label={uiText(copy.status)} value={selected.status === "ACTIVE" ? copy.active : selected.status}/><Info label={uiText(copy.vertices)} value={String(Math.max(0,(selected.boundaryGeojson?.coordinates[0]?.length??1)-1))}/></dl></details></> : <dl className="mt-5 grid grid-cols-2 gap-3"><Info label={uiText(copy.area)} value={formatArea(selected.areaSquareMeters)} /><Info label={uiText(copy.crop)} value={selected.crop} /><Info label={uiText(copy.organization)} value={selected.organization} wide /><Info label={uiText(copy.status)} value={selected.status === "ACTIVE" ? copy.active : selected.status} /><Info label={uiText(copy.vertices)} value={String(Math.max(0, (selected.boundaryGeojson?.coordinates[0]?.length ?? 1) - 1))} /></dl>}
                {role === "FARMER" && <div className="mt-5 border-t border-farm-100 pt-4">
                  <p className="mb-3 text-sm font-semibold">{uiText("Bước tiếp theo")}</p>
                  <div className="farmer-actions">{selected.seasons.filter(s => s.status === "ACTIVE").length ? selected.seasons.filter(s => s.status === "ACTIVE").map(s => <div key={s.id} className="farmer-actions"><Link className="farm-button secondary" href={seasonHref(s.id)}>{uiText("Quản lý mùa vụ · ")}{s.name}</Link><Link className="farm-button" href={seasonHref(s.id,"log","IRRIGATION")}>{uiText("Ghi nhật ký canh tác")}</Link></div>) : <Link className="farm-button" href={`/dashboard/mua-vu?area=${selected.id}&action=create`}>{uiText("Tạo mùa vụ")}</Link>}</div>
                  {farmerData && <details className="app-map-extra"><summary>{uiText("Lịch sử vùng trồng")}</summary><p>{uiText("Lô thu hoạch:")} {farmerData.lots.filter(l=>l.areaId===selected.id).length}</p><p>{logs[0]?`${uiText(logs[0].activity)} · ${formatDateTime(logs[0].occurredAt,uiText.locale)}`:uiText("Chưa có nhật ký")}</p><button className="farm-button secondary" onClick={()=>window.dispatchEvent(new Event("farmchain:open-assistant"))}>{uiText("Hỏi Mầm Mơ")}</button></details>}
                </div>}
                {role === "FARMER" ? <details className="app-map-extra"><summary>{uiText(copy.seasons)}</summary>{selected.seasons.map(season=><Link className="app-map-season-link" key={season.id} href={seasonHref(season.id)}>{season.name}<small>{formatDate(season.startDate)} · {season.status}</small></Link>)}</details> : <div className="mt-5 border-t border-farm-100 pt-5"><h4 className="font-black text-farm-950">{uiText(copy.seasons)}</h4>{selected.seasons.length ? <div className="mt-3 space-y-2">{selected.seasons.map((season) => <div key={season.id} className="rounded-xl border border-farm-100 bg-white p-3"><p className="font-bold">{season.name}</p><p className="mt-1 text-xs text-slate-600">{formatDate(season.startDate)} – {uiText(season.endDate ? formatDate(season.endDate) : copy.ongoing)} · {season.status}</p></div>)}</div> : <p className="mt-2 text-sm text-slate-600">{uiText(copy.noSeason)}</p>}</div>}
              </> : <div className="mt-8 rounded-2xl border border-dashed border-farm-300 bg-white p-6 text-center"><MapPin className="mx-auto text-farm-600" /><p className="mt-3 font-bold text-farm-950">{uiText(copy.emptyScope)}</p><p className="mt-1 text-sm text-slate-600">{uiText(role === "FARMER" ? copy.emptyFarmer : copy.emptyReadonly)}</p></div>}
            </> : <div>
              <p className="text-xs font-bold uppercase tracking-[.15em] text-farm-600">{uiText("Thông tin vùng trồng")}</p><h3 className="mt-1 text-xl font-black text-farm-950">{editMode === "draw" ? uiText("Tạo vùng mới") : uiText("Cập nhật vùng")}</h3>
              <label className="mt-5 block text-sm font-bold">{uiText("Tên vùng trồng")}<input value={name} onChange={(event) => setName(event.target.value)} className="field-control mt-2" placeholder={uiText("Ví dụ: Vườn xoài phía Đông")} /></label>
              <label className="mt-4 block text-sm font-bold">{uiText("Loại cây")}<input aria-label={uiText("Loại cây")} value={cropName} onChange={(event) => setCropName(event.target.value)} list="farm-crop-suggestions" maxLength={255} className="field-control mt-2" placeholder={uiText("Nhập loại cây, ví dụ: Sầu riêng Ri6")} /><datalist id="farm-crop-suggestions">{cropTypes.map((crop) => <option key={crop.id} value={crop.name} />)}</datalist></label>
              <div className="mt-5 rounded-xl bg-farm-50 p-3 text-sm text-farm-950"><span className="font-bold">{uiText("Diện tích tự tính:")}</span> {preview.squareMeters ? formatArea(preview.squareMeters) : uiText("Chưa đủ 3 đỉnh")}</div>
              <div className="mt-5 flex gap-2"><button type="button" onClick={saveArea} disabled={saving || Boolean(preview.error)} className="min-h-11 flex-1 rounded-lg bg-farm-900 px-4 text-sm font-bold text-white disabled:cursor-not-allowed disabled:opacity-50">{saving ? uiText("Đang lưu…") : uiText("Lưu vùng trồng")}</button><button type="button" onClick={cancelEdit} className="min-h-11 rounded-lg border border-slate-300 bg-white px-4 text-sm font-bold">{uiText("Hủy")}</button></div>
            </div>}
          </aside>
        </div>
      </section>

      {(error || notice) && <div role={error ? "alert" : "status"} className={`rounded-xl border px-4 py-3 text-sm font-semibold ${error ? "border-red-200 bg-red-50 text-red-800" : "border-emerald-200 bg-emerald-50 text-emerald-900"}`}>{uiText(error || notice)}</div>}
      {selected && role !== "CUSTOMER" && <section data-reveal className="rounded-2xl border border-farm-200 bg-white p-5"><h2 className="text-xl font-black text-farm-950">{uiText(copy.activity)}</h2>{logs.length ? <ol className="mt-3 divide-y divide-farm-100">{logs.map((entry) => <li key={entry.id} className="py-4"><div className="flex flex-wrap items-center justify-between gap-2"><p className="font-bold">{uiText(entry.activity)}</p>{entry.locked && <span className="rounded border border-farm-200 bg-farm-50 px-2 py-1 text-xs font-medium">{uiText(copy.locked)}</span>}</div><p className="mt-1 text-sm text-slate-700">{entry.detail}</p><time className="mt-1 block text-sm text-slate-500" dateTime={entry.occurredAt}>{formatDateTime(entry.occurredAt, uiText.locale)}</time></li>)}</ol> : <p className="mt-3 text-sm text-slate-600">{uiText(copy.noActivity)}</p>}</section>}
    </div>
  );
}

function Info({ label, value, wide = false }: { label: string; value: string; wide?: boolean }) {
  const uiText = useT();
  return <div className={`rounded-xl border border-farm-100 bg-white p-3 ${wide ? "col-span-2" : ""}`}><dt className="text-xs font-bold uppercase tracking-wide text-slate-500">{uiText(label)}</dt><dd className="mt-1 break-words font-bold text-farm-950">{value}</dd></div>;
}

function validateDraft(points: Coordinate[]): { polygon: GeoJSON.Polygon | null; squareMeters: number; error: string } {
  if (points.length < 3) return { polygon: null, squareMeters: 0, error: "Polygon cần ít nhất 3 đỉnh." };
  try {
    const polygon = turfPolygon([[...points, points[0]]]).geometry;
    if (kinks(polygon).features.length) return { polygon, squareMeters: 0, error: "Ranh giới đang tự cắt nhau." };
    const squareMeters = turfArea(polygon);
    if (squareMeters < 1) return { polygon, squareMeters, error: "Diện tích phải từ 1 m² trở lên." };
    return { polygon, squareMeters, error: "" };
  } catch {
    return { polygon: null, squareMeters: 0, error: "Tọa độ Polygon chưa hợp lệ." };
  }
}

function formatArea(squareMeters: number) {
  return squareMeters >= 10_000 ? `${new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 }).format(squareMeters / 10_000)} ha` : `${new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 0 }).format(squareMeters)} m²`;
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat("vi-VN", { dateStyle: "short", timeZone: "Asia/Ho_Chi_Minh" }).format(new Date(`${value}T00:00:00+07:00`));
}

function errorMessage(value: unknown) {
  return value instanceof Error ? value.message : "Không thể hoàn tất thao tác.";
}
