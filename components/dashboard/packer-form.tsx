"use client";
import { useT } from "@/components/language-provider";
import { useRef, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { number, localNow } from "@/lib/farmer";
import { errorText, type PackerData, type PackerLot } from "@/lib/packer";
import { Field } from "./farmer-ui";
import { ModalFrame } from "./modal-frame";
import { useDashboard } from "./dashboard-context";

type Output = {
  code: string;
  quantity: string;
  net: string;
  count: string;
  spec: string;
  grade: string;
  location: string;
  expiry: string;
  basis: string;
};
const newOutput = (raw = false): Output => ({
  code: `${raw ? "NL" : "TP"}-${localNow().slice(0, 10).replaceAll("-", "")}-${crypto.randomUUID().slice(0, 8).toUpperCase()}`,
  quantity: "",
  net: "",
  count: "",
  spec: "",
  grade: "",
  location: "",
  expiry: "",
  basis: "",
});
const localTime = () =>
  localNow() + ":" + String(new Date().getSeconds()).padStart(2, "0");
export function PackerForm({
  action,
  lot,
  data,
  onClose,
  onSaved,
}: {
  action: string;
  lot?: PackerLot;
  data: PackerData;
  onClose: () => void;
  onSaved: (s: string, created?: string[]) => Promise<void>;
}) {
  const uiText = useT();
  const { data: dashboard } = useDashboard();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const key = useRef(crypto.randomUUID());
  const version = useRef(lot?.version);
  const raw = data.lots.filter(
    (l) =>
      l.inCustody &&
      l.inventoryType === "RAW" &&
      l.status === "RECEIVED" &&
      l.inputQuality?.status === "APPROVED" &&
      l.availableKg > 0,
  );
  const [inputs, setInputs] = useState<
    { id: string; kg: string; version: number; grade: string }[]
  >(
    lot && raw.some((l) => l.id === lot.id)
      ? [{ id: lot.id, kg: String(lot.availableKg), version: lot.version, grade: lot.grade ?? "" }]
      : [],
  );
  const [outputs, setOutputs] = useState<Output[]>([
    newOutput(action === "split"),
  ]);
  const [loss, setLoss] = useState("0");
  const [byproduct, setByproduct] = useState("0");
  const [received, setReceived] = useState(
    String(lot?.handover?.expectedKg ?? lot?.quantityKg ?? ""),
  );
  const [difference, setDifference] = useState("LOSS");
  const transform = action === "transform" || action === "split";
  const finished = action === "transform";
  const totalIn = inputs.reduce((n, i) => n + Number(i.kg || 0), 0);
  const qty = (o: Output) =>
    finished
      ? Math.round(Number(o.net || 0) * Number(o.count || 0) * 1000) / 1000
      : Number(o.quantity || 0);
  const totalOut = outputs.reduce((n, o) => n + qty(o), 0);
  const remaining =
    Math.round(
      (totalIn - totalOut - Number(loss || 0) - Number(byproduct || 0)) * 1000,
    ) / 1000;
  const title = (
    {
      receive: "Xác nhận tiếp nhận",
      reject: "Từ chối bàn giao",
      classify: "Phân loại & vị trí kho",
      adjust: "Ghi nhận điều chỉnh tồn",
      transform: "Tạo mẻ đóng gói",
      split: "Tách / gộp nguyên liệu",
      submit: "Gửi hồ sơ kiểm định",
      dispatch: "Xuất kho thành phẩm",
    } as Record<string, string>
  )[action];
  const [expiryFlags, setExpiryFlags] = useState<Record<number, boolean>>({});
  function updateOutput(index: number, field: keyof Output, value: string) {
    setOutputs((current) =>
      current.map((o, i) => (i === index ? { ...o, [field]: value } : o)),
    );
  }
  function toggleInput(l: PackerLot, checked: boolean) {
    setInputs((current) =>
      checked
        ? [
            ...current,
            { id: l.id, kg: String(l.availableKg), version: l.version, grade: l.grade ?? "" },
          ]
        : current.filter((i) => i.id !== l.id),
    );
  }
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    const form = new FormData(e.currentTarget);
    const text = (k: string) => String(form.get(k) ?? "").trim();
    let path = "",
      method = "POST",
      body: Record<string, unknown> = { expected_version: version.current };
    let success = "Đã lưu hồ sơ.";
    try {
      if (transform) {
        if (!inputs.length || remaining !== 0)
          throw new Error(
            "Chọn nguyên liệu và cân bằng đầu vào = đầu ra + phụ phẩm + hao hụt.",
          );
        path = "/api/batches/transform";
        body = {
          inputs: inputs.map((i) => ({
            lot_id: i.id,
            quantity_kg: Number(i.kg),
            expected_version: i.version,
            ...(i.grade.trim() ? { grade: i.grade.trim() } : {}),
          })),
          outputs: outputs.map((o, index) => ({
            code: o.code,
            quantity_kg: qty(o),
            ...(finished
              ? {
                  packaging: {
                    specification: o.spec,
                    unit_net_kg: Number(o.net),
                    unit_count: Number(o.count),
                    packaged_at: new Date(
                      `${text("packaged_at")}+07:00`,
                    ).toISOString(),
                    handler: text("handler"),
                    grade: o.grade,
                    location: o.location,
                    expiry_date: expiryFlags[index] ? o.expiry : null,
                    expiry_basis: expiryFlags[index] ? o.basis : null,
                  },
                }
              : {}),
          })),
          loss_kg: Number(loss),
          byproduct_kg: Number(byproduct),
          byproduct_note: text("byproduct_note") || null,
          output_kind: finished ? "FINISHED" : "RAW",
          note: text("reason"),
        };
        success = finished
          ? "Đã đóng gói, tạo mã QR và cập nhật kho. Có thể xuất kho ngay."
          : "Đã tạo các lô nguyên liệu, bảo toàn phả hệ và cập nhật phần tồn còn lại.";
      } else {
        if (!lot) throw new Error("Cần chọn lô thuộc cơ sở.");
        if (action === "receive") {
          path = `/api/lots/${lot.id}/receive`;
          body = {
            ...body,
            received_kg: Number(received),
            difference_disposition: difference,
            reason: text("reason") || null,
            location: text("location"),
          };
          success =
            "Đã xác nhận tiếp nhận, nhập kho lượng thực nhận và cập nhật phía Farmer.";
        }
        if (action === "reject") {
          path = `/api/lots/${lot.id}/reject-handover`;
          body = { ...body, reason: text("reason") };
          success =
            "Đã từ chối. Phần bàn giao được trả về số dư có thể phân bổ của Farmer.";
        }
        if (action === "classify") {
          path = `/api/packer/lots/${lot.id}/storage`;
          method = "PATCH";
          body = {
            ...body,
            location: text("location"),
            grade: text("grade"),
            reason: text("reason"),
          };
          success =
            "Đã lưu phân hạng và vị trí kho. Đây là phân loại của cơ sở, chưa phải kết quả QA.";
        }
        if (action === "adjust") {
          path = `/api/packer/lots/${lot.id}/stock-adjustments`;
          body = {
            ...body,
            kind: text("kind"),
            delta_kg: -Number(text("quantity_kg")),
            reason: text("reason"),
          };
          success =
            "Đã cập nhật tồn kho.";
        }
        if (action === "submit") {
          path = `/api/packer/lots/${lot.id}/submit-qa`;
          body = {
            ...body,
            qa_org_id: text("qa_org_id"),
            note: text("reason"),
          };
          success =
            "Đã gửi hồ sơ kiểm định.";
        }
        if (action === "dispatch") {
          path = `/api/lots/${lot.id}/dispatch`;
          body = {
            ...body,
            quantity_kg: Number(text("quantity_kg")),
            recipient_org_id: text("recipient_org_id"),
            note: text("reason"),
          };
          success =
            "Đã ghi phiếu xuất và cập nhật tồn kho. Thời điểm xuất ghi nhận từ máy chủ.";
        }
      }
      const result = await api<{ lots?: { id: string }[] }>(path, {
        method,
        headers: { "Idempotency-Key": key.current },
        body: JSON.stringify(body),
      });
      await onSaved(success, transform && finished ? result.lots?.map(o => o.id) : undefined);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <ModalFrame
      titleId="packer-form-title"
      onClose={busy ? undefined : onClose}
      wide
    >
      <div className="farmer-workspace">
        <div className="farm-row">
          <div>
            <h2 id="packer-form-title">{uiText(title)}</h2>
            <p>
              {lot
                ? `${lot.code} · ${lot.crop}`
                : uiText("Chọn nguồn thực tế trong kho; mọi khối lượng tính bằng kg.")}
            </p>
          </div>
          <button
            className="farm-button secondary"
            onClick={onClose}
            disabled={busy}
          >
            {uiText("Đóng ")}</button>
        </div>
        {error && (
          <p role="alert" className="farm-message error">
            {uiText(error)}
          </p>
        )}
        <form onSubmit={submit} className="farm-form" data-tour={`packer-${action}-form`}>
          
          {transform ? (
            <>
              <h3>{uiText("1. Nguyên liệu sử dụng")}</h3>
              {!raw.length && (
                <p role="alert">
                  {uiText("Chưa có nguyên liệu khả dụng. Tiếp nhận bàn giao trước khi tạo mẻ. ")}</p>
              )}
              <div className="packer-input-list">
                {raw.map((l) => {
                  const selected = inputs.find((i) => i.id === l.id);
                  return (
                    <div key={l.id} className="packer-input-row">
                      <label>
                        <input
                          type="checkbox"
                          checked={Boolean(selected)}
                          onChange={(e) => toggleInput(l, e.target.checked)}
                        />
                        <span>
                          <strong>{l.code}</strong>
                          <small>
                            {l.crop} · {l.grade ?? uiText("Chưa phân hạng")} ·{" "}
                            {number(l.availableKg, uiText.locale)} {uiText(" kg khả dụng ")}</small>
                        </span>
                      </label>
                      {selected && <Field label={uiText(`Phân hạng nguyên liệu ${l.code}`)}><input required={finished} maxLength={100} value={selected.grade} onChange={e => setInputs(current => current.map(i => i.id === l.id ? {...i, grade: e.target.value} : i))}/></Field>}
                      {selected && (
                        <Field label={uiText(`Lượng dùng ${l.code} (kg) *`)}>
                          <input
                            type="number"
                            inputMode="decimal"
                            min="0.001"
                            max={l.availableKg}
                            step="0.001"
                            required
                            value={selected.kg}
                            onChange={(e) =>
                              setInputs((current) =>
                                current.map((i) =>
                                  i.id === l.id
                                    ? { ...i, kg: e.target.value }
                                    : i,
                                ),
                              )
                            }
                          />
                        </Field>
                      )}
                    </div>
                  );
                })}
              </div>
              <h3>
                2.{" "}
                {finished ? uiText("Thành phẩm và quy cách") : uiText("Lô nguyên liệu đầu ra")}
              </h3>
              {outputs.map((o, index) => (
                <fieldset key={index} className="packer-output">
                  <legend>{uiText("Lô đầu ra ")}{index + 1}</legend>
                  <div className="farm-form-grid">
                    <Field label={uiText("Mã lô *")}>
                      <input
                        required
                        minLength={4}
                        maxLength={40}
                        pattern="[A-Za-z0-9-]+"
                        value={o.code}
                        onChange={(e) =>
                          updateOutput(index, "code", e.target.value)
                        }
                      />
                    </Field>
                    {!finished ? (
                      <Field label={uiText("Khối lượng đầu ra (kg) *")}>
                        <input
                          type="number"
                          required
                          min="0.001"
                          max="1000000"
                          step="0.001"
                          value={o.quantity}
                          onChange={(e) =>
                            updateOutput(index, "quantity", e.target.value)
                          }
                        />
                      </Field>
                    ) : (
                      <>
                        <Field label={uiText("Quy cách đóng gói *")}>
                          <input
                            required
                            minLength={3}
                            maxLength={255}
                            placeholder={uiText("Ví dụ: túi 1 kg, thùng 10 túi")}
                            value={o.spec}
                            onChange={(e) =>
                              updateOutput(index, "spec", e.target.value)
                            }
                          />
                        </Field>
                        <Field label={uiText("Khối lượng tịnh mỗi đơn vị (kg) *")}>
                          <input
                            type="number"
                            required
                            min="0.001"
                            max="1000000"
                            step="0.001"
                            value={o.net}
                            onChange={(e) =>
                              updateOutput(index, "net", e.target.value)
                            }
                          />
                        </Field>
                        <Field label={uiText("Số đơn vị đóng gói *")}>
                          <input
                            type="number"
                            required
                            min="1"
                            max="10000000"
                            step="1"
                            value={o.count}
                            onChange={(e) =>
                              updateOutput(index, "count", e.target.value)
                            }
                          />
                        </Field>
                        <Field label={uiText("Phân hạng thành phẩm *")}>
                          <input
                            required
                            maxLength={100}
                            value={o.grade}
                            onChange={(e) =>
                              updateOutput(index, "grade", e.target.value)
                            }
                            placeholder={uiText("Ví dụ: Loại A")}
                          />
                        </Field>
                        <Field label={uiText("Vị trí thành phẩm *")}>
                          <input
                            required
                            maxLength={255}
                            value={o.location}
                            onChange={(e) =>
                              updateOutput(index, "location", e.target.value)
                            }
                            placeholder={uiText("Kho / kệ / ô")}
                          />
                        </Field>
                      </>
                    )}
                  </div>
                  {finished && (
                    <>
                      <p>
                        {uiText("Khối lượng thành phẩm:")}{" "}
                        <strong>{number(qty(o), uiText.locale)} kg</strong>
                      </p>
                      <label className="packer-check">
                        <input
                          type="checkbox"
                          checked={Boolean(expiryFlags[index])}
                          onChange={(e) =>
                            setExpiryFlags((current) => ({
                              ...current,
                              [index]: e.target.checked,
                            }))
                          }
                        />{" "}
                        {uiText("Có hạn sử dụng theo căn cứ sản phẩm ")}</label>
                      {expiryFlags[index] && (
                        <div className="farm-form-grid">
                          <Field label={uiText("Hạn sử dụng *")}>
                            <input
                              type="date"
                              required
                              value={o.expiry}
                              onChange={(e) =>
                                updateOutput(index, "expiry", e.target.value)
                              }
                            />
                          </Field>
                          <Field label={uiText("Căn cứ hạn dùng *")}>
                            <input
                              required
                              minLength={3}
                              maxLength={1000}
                              value={o.basis}
                              onChange={(e) =>
                                updateOutput(index, "basis", e.target.value)
                              }
                              placeholder={uiText("Nhãn sản phẩm / tài liệu kỹ thuật có thể đối chiếu")}
                            />
                          </Field>
                        </div>
                      )}
                    </>
                  )}
                  {outputs.length > 1 && (
                    <button
                      type="button"
                      className="farm-button secondary"
                      onClick={() =>
                        setOutputs((current) =>
                          current.filter((_, i) => i !== index),
                        )
                      }
                    >
                      {uiText("Bỏ đầu ra này ")}</button>
                  )}
                </fieldset>
              ))}
              <button
                type="button"
                className="farm-button secondary"
                disabled={outputs.length >= 20}
                onClick={() =>
                  setOutputs((current) => [...current, newOutput(!finished)])
                }
              >
                {uiText("Thêm lô đầu ra ")}</button>
              <h3>{uiText("3. Đối chiếu xử lý")}</h3>
              <div className="farm-form-grid">
                <Field label={uiText("Hao hụt xử lý (kg) *")}>
                  <input
                    type="number"
                    min="0"
                    max="1000000"
                    step="0.001"
                    required
                    value={loss}
                    onChange={(e) => setLoss(e.target.value)}
                  />
                </Field>
                <Field label={uiText("Phụ phẩm (kg) *")}>
                  <input
                    type="number"
                    min="0"
                    max="1000000"
                    step="0.001"
                    required
                    value={byproduct}
                    onChange={(e) => setByproduct(e.target.value)}
                  />
                </Field>
                {Number(byproduct) > 0 && (
                  <Field label={uiText("Loại phụ phẩm & cách xử lý *")}>
                    <input
                      name="byproduct_note"
                      required
                      minLength={5}
                      maxLength={1000}
                    />
                  </Field>
                )}
                {finished && (
                  <>
                    <Field label={uiText("Ngày giờ đóng gói *")}>
                      <input
                        name="packaged_at"
                        type="datetime-local"
                        step="1"
                        required
                        max={localTime()}
                        defaultValue={localTime()}
                      />
                    </Field>
                    <Field label={uiText("Người phụ trách *")}>
                      <input
                        name="handler"
                        required
                        minLength={2}
                        maxLength={255}
                        defaultValue={dashboard.user.fullName}
                      />
                    </Field>
                  </>
                )}
              </div>
              <div className={`farm-message ${remaining !== 0 ? "error" : ""}`}>
                {uiText("Đầu vào ")}{number(totalIn, uiText.locale)} {uiText(" kg = Đầu ra ")}{number(totalOut, uiText.locale)} {uiText(" + Phụ phẩm ")}{number(Number(byproduct || 0), uiText.locale)} {uiText(" + Hao hụt")}{" "}
                {number(Number(loss || 0), uiText.locale)} {uiText(" · Còn lệch ")}{number(remaining, uiText.locale)} kg.
                
              </div>
            </>
          ) : (
            <>
              {!lot ? (
                <p role="alert">{uiText("Cần chọn lô trong bảng trước khi thao tác.")}</p>
              ) : (
                <>
                  {action === "receive" && (
                    <>
                      <p className="farm-message">
                        {uiText("Bàn giao dự kiến")}{" "}
                        {number(lot.handover?.expectedKg ?? lot.quantityKg, uiText.locale)} kg
                        · {lot.handover?.farmer}
                      </p>
                      <div className="farm-form-grid">
                        <Field label={uiText("Khối lượng thực nhận (kg) *")}>
                          <input
                            type="number"
                            required
                            inputMode="decimal"
                            min="0.001"
                            max={lot.quantityKg}
                            step="0.001"
                            value={received}
                            data-tour="packer-received-weight"
                            onChange={(e) => setReceived(e.target.value)}
                          />
                        </Field>
                        <Field label={uiText("Vị trí nhập kho *")}>
                          <input
                            name="location"
                            required
                            maxLength={255}
                            placeholder={uiText("Kho / kệ / ô")}
                          />
                        </Field>
                      </div>
                      {Number(received) < lot.quantityKg && (
                        <Field label={uiText("Xử lý phần chênh lệch *")}>
                          <select
                            value={difference}
                            onChange={(e) => setDifference(e.target.value)}
                          >
                            <option value="LOSS">
                              {uiText("Hao hụt thực tế / cần đối chiếu ")}</option>
                            {lot.handover?.sourceLotId && (
                              <option value="RETURN">
                                {uiText("Không tiếp nhận phần còn lại, trả về Farmer ")}</option>
                            )}
                          </select>
                        </Field>
                      )}
                      <p>
                        {uiText("Chênh lệch:")}{" "}
                        {number(
                          Math.max(0, lot.quantityKg - Number(received || 0)), uiText.locale
                        )}{" "}
                        kg.{" "}
                        {difference === "RETURN"
                          ? uiText("Phần không nhận sẽ được giải phóng để Farmer bàn giao lại.")
                          : uiText("Chênh lệch được ghi trong phiếu nhập; tồn chỉ tăng bằng lượng thực nhận.")}
                      </p>
                    </>
                  )}
                  {action === "classify" && (
                    <div className="farm-form-grid">
                      <Field label={uiText("Vị trí kho *")}>
                        <input
                          name="location"
                          required
                          maxLength={255}
                          defaultValue={lot.location ?? ""}
                        />
                      </Field>
                      <Field label={uiText("Phân hạng *")}>
                        <input
                          name="grade"
                          required
                          maxLength={100}
                          defaultValue={lot.grade ?? ""}
                          placeholder={uiText("Nhập kết quả phân loại thực tế")}
                        />
                      </Field>
                    </div>
                  )}
                  {action === "adjust" && (
                    <>
                      <p className="farm-message">{uiText("Tồn khả dụng ")}{number(lot.availableKg, uiText.locale)} kg.</p>
                      <div className="farm-form-grid">
                        <Field label={uiText("Loại ghi giảm *")}>
                          <select name="kind">
                            <option value="DAMAGE">{uiText("Hư hỏng")}</option>
                            <option value="LOSS">{uiText("Hao hụt")}</option>
                            <option value="COUNT_CORRECTION">
                              {uiText("Điều chỉnh giảm sau kiểm kê ")}</option>
                          </select>
                        </Field>
                        <Field label={uiText("Khối lượng ghi giảm (kg) *")}>
                          <input
                            name="quantity_kg"
                            type="number"
                            required
                            min="0.001"
                            max={lot.availableKg}
                            step="0.001"
                          />
                        </Field>
                      </div>
                    </>
                  )}
                  {action === "submit" && (
                    <>
                      <p className="farm-message">
                        {lot.status === "QA_SUPPLEMENT"
                          ? uiText("Phản hồi các yêu cầu bổ sung trong hồ sơ phía dưới trước khi gửi lại QA.")
                          : lot.status === "REJECTED"
                            ? uiText("Hồ sơ không đạt được giữ nguyên. Gửi lại tạo phiên bản mới, chờ QA tái kiểm định.")
                            : uiText("Hồ sơ mới bao gồm các nguồn, nhật ký, phiếu nhập, phân loại và đóng gói.")}
                      </p>
                      {data.qaOrganizations.length===1?<input type="hidden" name="qa_org_id" value={data.qaOrganizations[0].id}/>:<Field label={uiText("Đơn vị QA *")}>
                        <select
                          name="qa_org_id"
                          required
                          defaultValue={
                            lot.qaOrgId ?? data.qaOrganizations[0]?.id ?? ""
                          }
                        >
                          <option value="" disabled>
                            {uiText("Chọn QA ")}</option>
                          {data.qaOrganizations.map((o) => (
                            <option key={o.id} value={o.id}>
                              {o.name}
                            </option>
                          ))}
                        </select>
                      </Field>}
                    </>
                  )}
                  {action === "dispatch" && (
                    <>
                      <p className="farm-message">
                        {uiText(lot.commercialReason)} {uiText(" · Khả dụng")}{" "}
                        {number(lot.availableKg, uiText.locale)} {uiText(" kg. Thời điểm xuất ghi từ máy chủ khi xác nhận. ")}</p>
                      <div className="farm-form-grid">
                        <Field label={uiText("Đơn vị nhận hàng *")}>
                          <select
                            name="recipient_org_id"
                            required
                            defaultValue=""
                          >
                            <option value="" disabled>
                              {uiText("Chọn đơn vị nhận ")}</option>
                            {data.recipients.map((o) => (
                              <option key={o.id} value={o.id}>
                                {o.name}
                              </option>
                            ))}
                          </select>
                        </Field>
                        <Field label={uiText("Khối lượng xuất (kg) *")}>
                          <input
                            name="quantity_kg"
                            type="number"
                            required
                            min={Number(lot.packaging?.unit_net_kg ?? 0.001)}
                            max={lot.availableKg}
                            step={lot.packaging?.unit_net_kg ?? "0.001"}
                          />
                        </Field>
                      </div>
                      {lot.packaging && (
                        <p>
                          {uiText("Xuất theo đơn vị nguyên, mỗi đơn vị")}{" "}
                          {number(Number(lot.packaging.unit_net_kg), uiText.locale)} kg.
                        </p>
                      )}
                    </>
                  )}
                </>
              )}
            </>
          )}
          <Field
            label={
              action === "dispatch"
                ? uiText("Ghi chú xuất kho (tùy chọn)")
                : uiText("Lý do / nội dung đối chiếu *")
            }
          >
            <textarea
              name="reason"
              defaultValue={action==="submit"&&lot?.status==="PACKAGED"?"Đề nghị kiểm định thành phẩm":undefined}
              rows={3}
              maxLength={2000}
              minLength={action === "adjust" ? 10 : 5}
              required={action !== "dispatch"}
            />
          </Field>
          <div className="farmer-actions">
            <button
              type="submit"
              data-tour="packer-confirm"
              className="farm-button"
              disabled={
                busy ||
                (!lot && !transform) ||
                (transform && (!inputs.length || remaining !== 0)) ||
                (action === "dispatch" && !lot?.commercialEligible)
              }
            >
              {busy
                ? uiText("Đang lưu…")
                : transform
                  ? uiText("Xác nhận mẻ và cập nhật kho")
                  : uiText("Xác nhận")}
            </button>
            <button
              type="button"
              className="farm-button secondary"
              disabled={busy}
              onClick={onClose}
            >
              {uiText("Hủy ")}</button>
          </div>
        </form>
      </div>
    </ModalFrame>
  );
}
