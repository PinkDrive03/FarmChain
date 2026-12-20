import { API_URL } from "./api";

export async function prepareEvidence(file: File): Promise<File> {
  if (!file.type.startsWith("image/")) throw new Error("Vui lòng chọn ảnh.");
  if (file.size > 30 * 1024 * 1024) throw new Error("Ảnh vượt quá 30 MB.");
  const url = URL.createObjectURL(file);
  try {
    const image = await new Promise<HTMLImageElement>((resolve, reject) => {
      const item = new Image();
      item.onload = () => resolve(item);
      item.onerror = () => reject(new Error("Không đọc được ảnh. Hãy chọn ảnh JPEG, PNG hoặc WebP."));
      item.src = url;
    });
    const ratio = Math.min(1, 1920 / Math.max(image.naturalWidth, image.naturalHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(image.naturalWidth * ratio));
    canvas.height = Math.max(1, Math.round(image.naturalHeight * ratio));
    const context = canvas.getContext("2d");
    if (!context) throw new Error("Không xử lý được ảnh. Vui lòng thử lại.");
    context.fillStyle = "#fff";
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    // Resize phone photos and remove EXIF/location metadata before upload.
    const blob = await new Promise<Blob>((resolve, reject) => canvas.toBlob(
      value => value ? resolve(value) : reject(new Error("Không xử lý được ảnh. Vui lòng thử lại.")), "image/jpeg", .85));
    if (blob.size > 3 * 1024 * 1024) throw new Error("Ảnh còn quá lớn. Hãy chọn ảnh khác.");
    return new File([blob], file.name.replace(/\.[^.]+$/, "") + ".jpg", { type: "image/jpeg", lastModified: file.lastModified });
  } finally { URL.revokeObjectURL(url); }
}

export async function uploadEvidence(path: string, file: File, isPublic: boolean, lot = false) {
  const body = new FormData();
  body.append("file", file);
  body.append("is_public", String(isPublic));
  if (lot) body.append("document_type", "HARVEST_EVIDENCE");
  try {
    const response = await fetch(API_URL + path, { method: "POST", credentials: "include", body, signal: AbortSignal.timeout(30000) });
    if (!response.ok) {
      const result = await response.json().catch(() => ({}));
      throw new Error(typeof result.detail === "string" ? result.detail : "Không lưu được ảnh. Vui lòng thử lại.");
    }
    return response.json();
  } catch (error) {
    if (error instanceof DOMException && ["TimeoutError", "AbortError"].includes(error.name)) throw new Error("Tải ảnh quá lâu. Vui lòng thử lại.");
    throw error;
  }
}
