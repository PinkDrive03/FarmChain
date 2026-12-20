"use client";

import { useT } from "@/components/language-provider";
import { useCallback, useEffect, useRef, useState } from "react";
import { Camera, ImagePlus, ScanLine, Square } from "lucide-react";
import jsQR from "jsqr";

function readQr(source: CanvasImageSource, width: number, height: number, canvas: HTMLCanvasElement, max = 1600) {
  const context = canvas.getContext("2d", { willReadFrequently: true });
  if (!context || !width || !height) return null;
  const scale = Math.min(1, max / Math.max(width, height));
  canvas.width = Math.max(1, Math.round(width * scale));
  canvas.height = Math.max(1, Math.round(height * scale));
  context.fillStyle = "#fff";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.drawImage(source, 0, 0, canvas.width, canvas.height);
  const pixels = context.getImageData(0, 0, canvas.width, canvas.height);
  return jsQR(pixels.data, pixels.width, pixels.height, { inversionAttempts: "attemptBoth" })?.data ?? null;
}

export function QrScanner({ onCode, onRunningChange }: { onCode: (value: string) => void; onRunningChange?: (running: boolean) => void }) {
  const t = useT();
  const video = useRef<HTMLVideoElement>(null);
  const stream = useRef<MediaStream | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const generation = useRef(0);
  const found = useRef(onCode);
  found.current = onCode;
  const [running, setRunning] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [cameras, setCameras] = useState<MediaDeviceInfo[]>([]);
  const [selected, setSelected] = useState("");
  const stop = useCallback(() => {
    generation.current++;
    if (timer.current) clearTimeout(timer.current);
    stream.current?.getTracks().forEach(track => track.stop());
    stream.current = null;
    if (video.current) video.current.srcObject = null;
    setRunning(false); setBusy(false);
  }, []);
  useEffect(() => { onRunningChange?.(running); }, [running, onRunningChange]);
  useEffect(() => {
    const hidden = () => { if (document.hidden) stop(); };
    document.addEventListener("visibilitychange", hidden);
    return () => { document.removeEventListener("visibilitychange", hidden); stop(); };
  }, [stop]);

  async function start(deviceId?: string) {
    stop(); setError(""); setBusy(true);
    const attempt = ++generation.current;
    try {
      if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) throw Error("Camera cần HTTPS hoặc localhost. Hãy chọn ảnh QR hoặc nhập mã.");
      const media = await navigator.mediaDevices.getUserMedia({ audio: false, video: {
        ...(deviceId ? { deviceId: { exact: deviceId } } : { facingMode: { ideal: "environment" } }),
        width: { ideal: 1920 }, height: { ideal: 1080 },
      } });
      if (attempt !== generation.current) { media.getTracks().forEach(track => track.stop()); return; }
      stream.current = media;
      const v = video.current;
      if (!v) throw Error("Không khởi tạo được màn hình camera.");
      v.srcObject = media;
      await v.play();
      if (attempt !== generation.current) return;
      setRunning(true); setBusy(false);
      setSelected(media.getVideoTracks()[0]?.getSettings().deviceId ?? deviceId ?? "");
      navigator.mediaDevices.enumerateDevices().then(devices => {
        if (attempt === generation.current) setCameras(devices.filter(d => d.kind === "videoinput"));
      }).catch(() => {});
      const canvas = document.createElement("canvas");
      function scan() {
        if (attempt !== generation.current) return;
        const v = video.current;
        try {
          if (v && v.readyState >= 2) {
            const code = readQr(v, v.videoWidth, v.videoHeight, canvas, 1280);
            if (code) { stop(); found.current(code); return; }
          }
        } catch { stop(); setError("Không đọc được hình ảnh camera. Hãy mở lại camera hoặc chọn ảnh QR."); return; }
        timer.current = setTimeout(scan, 180);
      }
      scan();
    } catch (e) {
      if (attempt !== generation.current) return;
      stop();
      if (e instanceof DOMException && e.name === "OverconstrainedError") setSelected("");
      setError(e instanceof DOMException ? (
        e.name === "NotAllowedError" ? "Chưa được cấp quyền camera. Cho phép camera trong trình duyệt hoặc chọn ảnh QR." :
        e.name === "NotFoundError" ? "Không tìm thấy camera. Hãy chọn ảnh QR hoặc nhập mã." :
        e.name === "OverconstrainedError" ? "Camera đã chọn không còn khả dụng. Thử mở camera lại." :
        "Camera đang bận hoặc chưa sẵn sàng. Đóng ứng dụng đang dùng camera và thử lại."
      ) : e instanceof Error ? e.message : "Không mở được camera.");
    }
  }

  async function image(file: File) {
    stop(); setError(""); setBusy(true);
    const attempt = ++generation.current;
    let url = "";
    try {
      if ((!file.type.startsWith("image/") && !/\.(png|jpe?g|webp|svg|avif)$/i.test(file.name)) || file.size > 10 * 1024 * 1024) throw Error("Chọn ảnh QR hoặc tem SVG dưới 10 MB.");
      url = URL.createObjectURL(file);
      const img = new Image(); img.src = url;
      await img.decode().catch(() => { throw Error("Trình duyệt chưa đọc được ảnh này. Hãy dùng ảnh PNG, JPG hoặc tem SVG."); });
      if (attempt !== generation.current) return;
      if (img.naturalWidth * img.naturalHeight > 25000000) throw Error("Ảnh quá lớn. Chọn ảnh dưới 25 megapixel.");
      const canvas = document.createElement("canvas");
      for (const max of [2048, 1200, 700]) {
        const value = readQr(img, img.naturalWidth, img.naturalHeight, canvas, max);
        if (value) { found.current(value); return; }
      }
      throw Error("Chưa tìm thấy QR trong ảnh. Chọn ảnh rõ toàn bộ mã, tránh lóa sáng.");
    } catch (e) { if (attempt === generation.current) setError(e instanceof Error ? e.message : "Không đọc được ảnh QR."); }
    finally { if (url) URL.revokeObjectURL(url); if (attempt === generation.current) setBusy(false); }
  }

  return <section className="consumer-scanner">
    <p className="consumer-eyebrow">{t("TRUY XUẤT NGUỒN GỐC")}</p><h1>{t("Quét QR sản phẩm")}</h1>
    <p className="scanner-instruction">{t("Đưa mã trên tem vào khung hình")}</p>
    <div className="camera-frame" data-running={running}>
      <video ref={video} muted playsInline autoPlay aria-label={t("Hình ảnh camera quét QR")} style={{ visibility: running ? "visible" : "hidden" }}/>
      {!running && <div className="scanner-placeholder"><ScanLine size={62} strokeWidth={1.3}/><span>{t(busy ? "Đang chuẩn bị…" : "Sẵn sàng quét mã")}</span></div>}
      <div className="scanner-target" aria-hidden="true"><i/><i/><i/><i/></div>
      {running && <span className="scanner-live"><span/>{t("Camera đang mở")}</span>}
    </div>
    {error && <p role="alert" className="consumer-error">{t(error)}</p>}
    <div className="consumer-actions">
      {running ? <button type="button" onClick={stop}><Square size={17}/>{t("Dừng camera")}</button> : <button type="button" data-tour="customer-camera" className="primary" disabled={busy} onClick={() => void start(selected || undefined)}><Camera size={19}/>{t(busy ? "Đang mở…" : "Mở camera")}</button>}
      <label data-tour="customer-upload" className="consumer-file"><ImagePlus size={19}/>{t("Chọn ảnh QR")}<input aria-label={t("Chọn ảnh QR")} type="file" accept="image/*,.svg" disabled={busy} onChange={e => { const file = e.target.files?.[0]; if (file) void image(file); e.target.value = ""; }}/></label>
    </div>
    {cameras.length > 1 && <label className="scanner-camera-select">{t("Camera")}<select value={selected} disabled={busy} onChange={e => { setSelected(e.target.value); if (running) void start(e.target.value); }}>{cameras.map((c, i) => <option key={c.deviceId} value={c.deviceId}>{c.label || `${t("Camera")} ${i + 1}`}</option>)}</select></label>}
  </section>;
}
