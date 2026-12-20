"use client";
import { useT } from "@/components/language-provider";

import { useRef, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { uploadEvidence } from "@/lib/evidence";
import { EvidencePicker } from "./evidence-picker";
import {
  activityLabels,
  stateLabels,
  localNow,
  number,
  type FarmerData,
  type Season,
  type FarmLot,
  type FarmTask,
} from "@/lib/farmer";
import { ModalFrame } from "./modal-frame";
import { Field } from "./farmer-ui";
import { X } from "lucide-react";

type Props = {
  action: string;
  data: FarmerData;
  season?: Season;
  lot?: FarmLot;
  task?: FarmTask;
  areaId?: string;
  activityType: string;
  day?: string;
  onClose: () => void;
  onSaved: (text: string,lotId?:string) => Promise<void>;
};
export function FarmerForm({
  action: requestedAction,
  data,
  season,
  lot,
  task,
  areaId,
  activityType,
  day,
  onClose,
  onSaved,
}: Props) {
  const uiText = useT();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [selectedArea, setSelectedArea] = useState(
    season?.areaId ?? areaId ?? data.areas[0]?.id ?? "",
  );
  const [areaHa, setAreaHa] = useState(
    String(
      season?.actualAreaHa ??
        Math.floor(
          (data.areas.find((a) => a.id === selectedArea)?.areaHectares ?? 0) *
            1e6,
        ) / 1e6,
    ),
  );
  const [type, setType] = useState(
    activityType in activityLabels
      ? activityType
      : "IRRIGATION",
  );
  const action = requestedAction === "log" && type === "HARVEST" ? "harvest" : requestedAction;
  const [files, setFiles] = useState<File[]>([]);
  const [publicPhotos, setPublicPhotos] = useState(true);
  const [preparingPhotos, setPreparingPhotos] = useState(false);
  const [recordSaved, setRecordSaved] = useState(false);
  const pending = useRef<{path:string;text:string;lotId?:string}|null>(null);
  const key = useRef(crypto.randomUUID());
  const initialVersion = useRef(season?.version ?? lot?.version);
  const now = localNow();
  const currentArea = data.areas.find((a) => a.id === selectedArea);
  const isSeason = action === "create" || action === "edit";
  const title = isSeason
    ? action === "edit"
      ? "Cập nhật mùa vụ"
      : "Tạo mùa vụ"
    : action === "harvest"
      ? "Ghi nhận thu hoạch"
      : action === "task"
        ? "Lên lịch công việc"
        : action === "handover"
          ? "Tạo yêu cầu bàn giao"
          : activityLabels[type];
  const validContext = isSeason
    ? Boolean(currentArea)
    : action === "handover"
      ? Boolean(lot)
      : Boolean(season);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy || preparingPhotos || !validContext) return;
    setBusy(true);
    setError("");
    const form = new FormData(e.currentTarget);
    const text = (k: string) => String(form.get(k) ?? "").trim();
    const num = (k: string) => (text(k) ? Number(text(k)) : null);
    let createdLotId:string|undefined;
    const send = <T,>(path: string, body: object, method = "POST") =>
      api<T>(path, {
        method,
        headers: { "Idempotency-Key": key.current },
        body: JSON.stringify(body),
      });
    let savedText = "";
    let uploadPath = "";
    try {
      if (pending.current) {
        uploadPath = pending.current.path;
        savedText = pending.current.text;
        createdLotId = pending.current.lotId;
      } else if (isSeason) {
        const body = {
          area_id: selectedArea,
          name: text("name"),
          variety: text("variety") || null,
          actual_area_ha: Number(areaHa),
          start_date: text("start_date"),
          end_date: text("end_date") || null,
          expected_harvest_date: text("expected_harvest_date") || null,
          expected_yield_kg: num("expected_yield_kg"),
          status: text("status"),
          ...(season ? { expected_version: initialVersion.current } : {}),
        };
        await send(
          season ? `/api/farmer/seasons/${season.id}` : "/api/farmer/seasons",
          body,
          season ? "PATCH" : "POST",
        );
        savedText = season
          ? "Đã cập nhật mùa vụ. Công việc chưa thực hiện sẽ hủy khi mùa vụ đóng."
          : "Đã tạo mùa vụ. Mở Quản lý mùa vụ để ghi nhận gieo trồng và lên lịch công việc.";
      } else if (action === "log" && season) {
        const activityData: Record<string, string | number> = {};
        for (const field of ["amount", "area_ha", "withdrawal_days"])
          if (num(field) !== null) activityData[field] = num(field)!;
        for (const field of [
          "unit",
          "method",
          "product",
          "active_ingredient",
          "withdrawal_source",
          "pest",
          "severity",
          "action",
        ])
          if (text(field)) activityData[field] = text(field);
        const time = text("occurred_at");
        const r = await send<{ activityId: string }>(
          "/api/farmer/cultivation-logs",
          {
            area_id: season.areaId,
            season_id: season.id,
            log_date: time.slice(0, 10),
            occurred_at: new Date(`${time}+07:00`).toISOString(),
            activity_type: type,
            activity_detail:
              text("notes") || `${activityLabels[type]} — ${season.name}`,
            activity_data: activityData,
            task_id: task?.id ?? null,
          },
        );
        savedText = `Đã lưu ${activityLabels[type].toLocaleLowerCase("vi")}${task ? " và hoàn tất công việc theo lịch" : ""}.`;
        uploadPath = `/api/farmer/activities/${r.activityId}/files`;
      } else if (action === "harvest" && season) {
        const r = await send<{ lot: { id: string; code: string } }>(
          `/api/farmer/seasons/${season.id}/harvests`,
          {
            harvest_date: text("harvest_date"),
            quantity: Number(text("quantity")),
            unit: text("unit"),
            initial_quality: text("initial_quality"),
            notes: text("notes") || null,
            complete_season:text("complete_season")==="yes",
          },
        );
        createdLotId=r.lot.id;
        savedText = text("complete_season")==="yes"?"Đã thu hoạch và hoàn tất mùa vụ.":"Đã lưu đợt thu hoạch. Mùa vụ vẫn đang canh tác.";
        uploadPath = `/api/lots/${r.lot.id}/files`;
      } else if (action === "task" && season) {
        await send(`/api/farmer/seasons/${season.id}/tasks`, {
          activity_type: text("activity_type"),
          title: text("title"),
          planned_at: new Date(`${text("planned_at")}+07:00`).toISOString(),
          notes: text("notes") || null,
        });
        savedText =
          "Đã lưu công việc vào lịch canh tác. Ghi nhận hoạt động thực tế để hoàn tất.";
      } else if (action === "handover" && lot) {
        await send(`/api/farmer/lots/${lot.id}/handovers`, {
          expected_version: initialVersion.current,
          target_org_id: text("target_org_id"),
          quantity_kg: Number(text("quantity_kg")),
          note: text("notes") || "Bàn giao thu hoạch",
        });
        savedText =
          "Đã gửi bàn giao cho Packer. Trạng thái sẽ cập nhật khi cơ sở tiếp nhận hoặc từ chối.";
      }
      if (uploadPath && files.length) {
        pending.current = {path:uploadPath,text:savedText,lotId:createdLotId};
        setRecordSaved(true);
        const failed: File[] = [];
        let uploadError = "";
        for (const file of files) {
          try {
            await uploadEvidence(uploadPath, file, publicPhotos, action === "harvest");
          } catch (error) {
            failed.push(file);
            uploadError = error instanceof Error ? error.message : "Không lưu được ảnh. Vui lòng thử lại.";
          }
        }
        setFiles(failed);
        if (failed.length) {
          setError(`${uiText("Hồ sơ đã lưu. Ảnh chưa lưu, hãy thử lại.")} ${uiText(uploadError)}`);
          return;
        }
      }
      await onSaved(savedText,createdLotId);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không thể lưu hồ sơ.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <ModalFrame
      titleId="farmer-form-title"
      onClose={busy ? undefined : onClose}
      wide
    >
      <div className="farmer-workspace farmer-app-form">
        <div className="farm-row app-form-heading">
          <div>
            <h2 id="farmer-form-title">{uiText(title)}</h2>
            <p>
              {season
                ? `${season.area} · ${season.crop} · ${season.name}`
                : lot
                  ? `${lot.code} · ${lot.area} · ${lot.crop}`
                  : ""}
            </p>
          </div>
          <button
            type="button"
            className="farm-button secondary app-form-close"
            aria-label={uiText("Đóng")}
            onClick={onClose}
            disabled={busy}
          >
            <X size={20}/></button>
        </div>
        {error && (
          <p role="alert" className="farm-message error">
            {uiText(error)}
          </p>
        )}
        {!validContext ? (
          <p role="alert" className="farm-empty">
            {isSeason
              ? uiText("Hãy tạo vùng trồng trên bản đồ trước.")
              : uiText("Không tìm thấy mùa vụ hoặc lô phù hợp. Đóng form và chọn hồ sơ trong danh sách.")}
          </p>
        ) : (
          <form onSubmit={submit} className="farm-form" data-tour={isSeason?"farmer-season-form":action==="handover"?"farmer-handover-form":action==="harvest"||type==="HARVEST"?"farmer-harvest-form":"farmer-log-form"}>
            <fieldset className="evidence-business-fields" disabled={recordSaved||busy}>
            
            {isSeason && (
              <div className="farm-form-grid">
                <Field label={uiText("Vùng trồng *")}>
                  <select
                    value={selectedArea}
                    disabled={Boolean(season)}
                    onChange={(e) => {
                      setSelectedArea(e.target.value);
                      setAreaHa(
                        String(
                          Math.floor(
                            (data.areas.find((a) => a.id === e.target.value)
                              ?.areaHectares ?? 0) * 1e6,
                          ) / 1e6,
                        ),
                      );
                    }}
                    required
                  >
                    {data.areas.map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.name} · {a.crop}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field label={uiText("Tên mùa vụ *")}>
                  <input
                    name="name"
                    minLength={3}
                    maxLength={255}
                    required
                    defaultValue={season?.name}
                    placeholder={uiText("Ví dụ: Vụ Đông Xuân 2026–2027")}
                  />
                </Field>
                <p className="app-inherited-crop">{currentArea?.crop}</p>

                <Field
                  label={uiText(`Diện tích thực tế (ha) * · tối đa ${number(currentArea?.areaHectares ?? 0, uiText.locale)}`)}
                >
                  <input
                    name="actual_area_ha"
                    type="number"
                    inputMode="decimal"
                    required
                    min="0.000001"
                    max={currentArea?.areaHectares}
                    step="0.000001"
                    value={areaHa}
                    onChange={(e) => setAreaHa(e.target.value)}
                  />
                </Field>
                <Field label={uiText("Ngày gieo / bắt đầu *")}>
                  <input
                    name="start_date"
                    type="date"
                    required
                    defaultValue={season?.startDate ?? now.slice(0, 10)}
                  />
                </Field>
                <details className="app-form-extra"><summary>{uiText("Thông tin thêm")}</summary>
                <Field label={uiText("Giống cây (tùy chọn)")}>
                  <input
                    name="variety"
                    maxLength={255}
                    defaultValue={season?.variety ?? ""}
                  />
                </Field>
                <Field label={uiText("Ngày thu hoạch dự kiến (tùy chọn)")}>
                  <input
                    name="expected_harvest_date"
                    type="date"
                    defaultValue={season?.expectedHarvestDate ?? ""}
                  />
                </Field>
                <Field label={uiText("Sản lượng dự kiến (kg, tùy chọn)")}>
                  <input
                    name="expected_yield_kg"
                    type="number"
                    inputMode="decimal"
                    min="0.001"
                    max="10000000"
                    step="0.001"
                    defaultValue={season?.expectedYieldKg ?? ""}
                  />
                </Field>
                <Field label={uiText("Ngày kết thúc (tùy chọn)")}>
                  <input
                    name="end_date"
                    type="date"
                    defaultValue={season?.endDate ?? ""}
                  />
                </Field>
                </details>
                <Field label={uiText("Trạng thái *")}>
                  <select
                    name="status"
                    defaultValue={season?.status ?? "ACTIVE"}
                  >
                    {(season
                      ? season.status === "ACTIVE"
                        ? ["ACTIVE", "COMPLETED", "CANCELLED"]
                        : ["PLANNED", "ACTIVE", "CANCELLED"]
                      : ["ACTIVE", "PLANNED"]
                    ).map((s) => (
                      <option key={s} value={s}>
                        {uiText(stateLabels[s])}
                      </option>
                    ))}
                  </select>
                </Field>
              </div>
            )}
            {requestedAction === "log" && season && <div className="farm-form-grid">                  <Field label={uiText("Loại hoạt động *")}>
                    <select
                      data-tour="farmer-log-type" value={type}
                      disabled={Boolean(task)}
                      onChange={(e) => setType(e.target.value)}
                    >
                      {Object.entries(activityLabels)
                        .map(([t, l]) => (
                          <option key={t} value={t}>
                            {uiText(l)}
                          </option>
                        ))}
                    </select>
                  </Field>
</div>}
            {action === "log" && season && (
              <>
                <div className="farm-form-grid">
                  <Field label={uiText("Ngày giờ thực hiện *")}>
                    <input
                      name="occurred_at"
                      type="datetime-local"
                      required
                      min={`${season.startDate}T00:00`}
                      max={now}
                      defaultValue={now}
                    />
                  </Field>
                  {["IRRIGATION", "FERTILIZER", "PESTICIDE"].includes(type) && (
                    <>
                      <Field
                        label={
                          type === "PESTICIDE"
                            ? uiText("Liều lượng *")
                            : uiText("Lượng sử dụng *")
                        }
                      >
                        <input
                          name="amount"
                          type="number"
                          inputMode="decimal"
                          min="0.001"
                          max="10000000"
                          step="0.001"
                          required
                        />
                      </Field>
                      <Field label={uiText("Đơn vị *")}>
                        {type === "PESTICIDE" ? (
                          <input
                            name="unit"
                            required
                            maxLength={40}
                            placeholder={uiText("Ví dụ: ml / bình 16 lít")}
                          />
                        ) : (
                          <select name="unit" required>
                            {(type === "IRRIGATION"
                              ? [uiText("lít"), "m³"]
                              : ["kg", "g", uiText("tấn")]
                            ).map((u) => (
                              <option key={u}>{u}</option>
                            ))}
                          </select>
                        )}
                      </Field>
                    </>
                  )}
                  {["FERTILIZER", "PESTICIDE"].includes(type) && (
                    <Field
                      label={
                        type === "FERTILIZER" ? uiText("Tên phân bón *") : uiText("Tên thuốc *")
                      }
                    >
                      <input
                        name="product"
                        minLength={2}
                        maxLength={255}
                        required
                        placeholder={uiText("Nhập đúng tên trên sản phẩm")}
                      />
                    </Field>
                  )}
                  {!["PESTICIDE", "OTHER"].includes(type) &&
                    type !== "PEST_CHECK" && (
                      <Field label={uiText("Phương pháp thực hiện *")}>
                        <input
                          name="method"
                          required
                          minLength={2}
                          maxLength={255}
                          placeholder={
                            type === "IRRIGATION"
                              ? uiText("Ví dụ: tưới nhỏ giọt")
                              : uiText("Ghi phương pháp thực tế")
                          }
                        />
                      </Field>
                    )}
                  {[
                    "SOWING",
                    "IRRIGATION",
                    "FERTILIZER",
                    "PEST_CHECK",
                    "WEEDING",
                  ].includes(type) && (
                    <Field
                      label={
                        type === "PEST_CHECK"
                          ? uiText("Diện tích kiểm tra / ảnh hưởng (ha) *")
                          : uiText("Diện tích thực hiện (ha) *")
                      }
                    >
                      <input
                        name="area_ha"
                        type="number"
                        inputMode="decimal"
                        min="0.000001"
                        max={season.actualAreaHa}
                        step="0.000001"
                        required
                        defaultValue={season.actualAreaHa}
                      />
                    </Field>
                  )}
                  {type === "PESTICIDE" && (
                    <>
                      <Field label={uiText("Hoạt chất (tùy chọn)")}>
                        <input name="active_ingredient" maxLength={255} />
                      </Field>
                      <Field label={uiText("Cách ly theo nhãn (ngày, tùy chọn)")}>
                        <input
                          name="withdrawal_days"
                          type="number"
                          min="0"
                          max="730"
                          step="1"
                        />
                      </Field>
                      <Field label={uiText("Nguồn thông tin cách ly (bắt buộc nếu nhập số ngày)")}>
                        <input
                          name="withdrawal_source"
                          maxLength={1000}
                          placeholder={uiText("Nhãn sản phẩm / tài liệu, phiên bản hoặc đường dẫn")}
                        />
                      </Field>
                      
                    </>
                  )}
                  {type === "PEST_CHECK" && (
                    <>
                      <Field label={uiText("Sâu / bệnh quan sát được *")}>
                        <input
                          name="pest"
                          required
                          minLength={2}
                          maxLength={255}
                          placeholder={uiText("Ghi Không phát hiện nếu phù hợp")}
                        />
                      </Field>
                      <Field label={uiText("Mức độ *")}>
                        <select name="severity" required>
                          <option value="NONE">{uiText("Không phát hiện")}</option>
                          <option value="LOW">{uiText("Nhẹ")}</option>
                          <option value="MEDIUM">{uiText("Trung bình")}</option>
                          <option value="HIGH">{uiText("Nặng")}</option>
                        </select>
                      </Field>
                      <Field label={uiText("Biện pháp / theo dõi *")}>
                        <input
                          name="action"
                          required
                          minLength={2}
                          maxLength={1000}
                        />
                      </Field>
                    </>
                  )}
                </div>
                {task && (
                  <p className="farm-message">{uiText("Hoàn tất công việc: ")}{task.title}</p>
                )}
              </>
            )}
            {action === "harvest" && season && (
              <>
                <Field label={uiText("Đợt thu hoạch *")}><select name="complete_season" defaultValue="yes"><option value="yes">{uiText("Thu hoạch hết — kết thúc mùa vụ")}</option><option value="no">{uiText("Thu hoạch một phần — tiếp tục canh tác")}</option></select></Field>
                
                <div className="farm-form-grid">
                  <Field label={uiText("Ngày thu hoạch *")}>
                    <input
                      name="harvest_date"
                      type="date"
                      min={season.startDate}
                      max={now.slice(0, 10)}
                      defaultValue={now.slice(0, 10)}
                      required
                    />
                  </Field>
                  <Field label={uiText("Sản lượng thực tế *")}>
                    <input
                      name="quantity"
                      type="number"
                      inputMode="decimal"
                      min="0.001"
                      max="1000000"
                      step="0.001"
                      required
                    />
                  </Field>
                  <Field label={uiText("Đơn vị *")}>
                    <select name="unit">
                      <option value="kg">kg</option>
                      <option value="t">{uiText("tấn")}</option>
                    </select>
                  </Field>
                  <Field label={uiText("Phân loại chất lượng ban đầu *")}>
                    <input
                      name="initial_quality"
                      required
                      minLength={2}
                      maxLength={255}
                      placeholder={uiText("Ví dụ: Loại 1, chưa phân loại…")}
                    />
                  </Field>
                </div>
              </>
            )}
            {action === "task" && season && (
              <div className="farm-form-grid">
                <Field label={uiText("Công việc *")}>
                  <input
                    name="title"
                    required
                    minLength={3}
                    maxLength={255}
                    placeholder={uiText("Ví dụ: Kiểm tra sâu bệnh khu phía Đông")}
                  />
                </Field>
                <Field label={uiText("Loại hoạt động *")}>
                  <select name="activity_type" defaultValue="IRRIGATION">
                    {Object.entries(activityLabels)
                      .filter(([t]) => t !== "HARVEST")
                      .map(([t, l]) => (
                        <option key={t} value={t}>
                          {uiText(l)}
                        </option>
                      ))}
                  </select>
                </Field>
                <Field label={uiText("Ngày giờ dự kiến *")}>
                  <input
                    name="planned_at"
                    type="datetime-local"
                    min={`${season.startDate}T00:00`}
                    max={season.endDate ? `${season.endDate}T23:59` : undefined}
                    defaultValue={
                      day
                        ? `${day}T08:00`
                        : now.slice(0, 10) < season.startDate
                          ? `${season.startDate}T08:00`
                          : now
                    }
                    required
                  />
                </Field>
              </div>
            )}
            {action === "handover" && lot && (
              <>
                <p className="farm-message">
                  {uiText("Ban đầu ")}{number(lot.originalKg, uiText.locale)} {uiText(" kg · Đã phân bổ")}{" "}
                  {number(lot.allocatedKg, uiText.locale)} {uiText(" kg · Còn ")}{number(lot.remainingKg, uiText.locale)}{" "}
                  kg
                </p>
                <div className="farm-form-grid">
                  <Field label={uiText("Cơ sở Packer tiếp nhận *")}>
                    <select name="target_org_id" required defaultValue="">
                      <option value="" disabled>
                        {uiText("Chọn cơ sở ")}</option>
                      {data.packers.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name}
                        </option>
                      ))}
                    </select>
                  </Field>
                  <Field label={uiText("Khối lượng bàn giao (kg) *")}>
                    <input
                      name="quantity_kg"
                      type="number"
                      inputMode="decimal"
                      min="0.001"
                      step="0.001"
                      max={lot.remainingKg}
                      required
                    />
                  </Field>
                </div>
                {!data.packers.length && (
                  <p role="alert">
                    {uiText("Chưa có cơ sở tiếp nhận hoạt động. Quản trị viên cần đăng ký Packer. ")}</p>
                )}
              </>
            )}
            {!isSeason && type === "OTHER" && action === "log" && (
              <Field label={uiText("Nội dung công việc *")}>
                <textarea name="notes" rows={3} maxLength={2000} required minLength={3}/>
              </Field>
            )}
            {!isSeason && <details className="app-form-extra">
              <summary>{uiText("Ghi chú (tùy chọn)")}</summary>
            {!(type === "OTHER" && action === "log") && (
              <Field label={uiText("Ghi chú (tùy chọn)")}>
                <textarea
                  name="notes"
                  rows={3}
                  maxLength={2000}
                />
              </Field>
            )}
            </details>}
            </fieldset>
            {["log", "harvest"].includes(action) && <div className="evidence-field"><strong>{uiText("Ảnh minh chứng")}</strong><EvidencePicker files={files} onChange={setFiles} disabled={busy} isPublic={publicPhotos} onPublicChange={setPublicPhotos} onProcessingChange={setPreparingPhotos}/></div>}
            <div className="farmer-actions">
              <button
                type="submit"
                className="farm-button"
                disabled={
                  busy || preparingPhotos || (action === "handover" && !data.packers.length)
                }
              >
                {busy
                  ? uiText("Đang lưu…")
                  : recordSaved ? uiText("Thử lưu ảnh lại") : action === "harvest"
                    ? uiText("Xác nhận thu hoạch & tạo lô")
                    : action === "handover"
                      ? uiText("Gửi yêu cầu bàn giao")
                      : action === "log" ? uiText("Lưu nhật ký") : uiText("Lưu")}
              </button>
              <button
                type="button"
                className="farm-button secondary"
                onClick={onClose}
                disabled={busy}
              >
                {uiText("Hủy ")}</button>
            </div>
          </form>
        )}
      </div>
    </ModalFrame>
  );
}
