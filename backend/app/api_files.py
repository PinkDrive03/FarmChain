from __future__ import annotations

from .record_labels import original_trace_code

import hashlib
import io
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response, RedirectResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.orm import Session

from .api_common import get_scoped_lot, require_roles, role_code, uid, audit, has_role
from .database import get_db, utcnow
from .models import FileAsset, FileAssetContent, LotDocument, QRCode, CultivationActivityAttachment, CultivationActivity
from .settings import settings
from .passport import build_passport

router = APIRouter()
DB = Annotated[Session, Depends(get_db)]
Staff = Annotated[object, Depends(require_roles("FARMER", "PACKER", "QA", "ADMIN"))]
MIMES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


def validate_file(data, declared):
    if (
        declared == "application/pdf"
        and data.startswith(b"%PDF-")
        and b"%%EOF" in data[-4096:]
    ):
        return "application/pdf"
    try:
        with Image.open(io.BytesIO(data)) as img:
            mime = MIMES.get(img.format)
            if not mime or img.width * img.height > 25_000_000:
                raise ValueError("Image dimensions or format rejected")
            img.verify()
        if mime != declared:
            raise ValueError("MIME mismatch")
        return mime
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
    ) as exc:
        raise HTTPException(
            422,
            "Chỉ cho phép PDF hợp lệ và ảnh JPEG/PNG/WebP tối đa 25 megapixel; MIME phải khớp nội dung.",
        ) from exc


async def store_file(file_id, data, mime):
    provider = settings.file_storage
    if provider not in {"auto", "database", "supabase", "local"}:
        raise HTTPException(503, "Cấu hình lưu trữ không hợp lệ.")
    if provider == "supabase" or (provider == "auto" and settings.supabase_url and settings.supabase_service_key):
        if not settings.supabase_url or not settings.supabase_service_key:
            raise HTTPException(503, "Kho lưu trữ chưa được cấu hình.")
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                f"{settings.supabase_url}/storage/v1/object/{settings.storage_bucket}/{file_id}",
                headers={
                    "Authorization": f"Bearer {settings.supabase_service_key}",
                    "apikey": settings.supabase_service_key,
                    "Content-Type": mime,
                    "x-upsert": "false",
                },
                content=data,
            )
            response.raise_for_status()
        return f"supabase:{file_id}"
    if provider in {"auto", "database"}:
        return f"database:{file_id}"
    if settings.environment.lower() in {"production", "prod"}:
        raise HTTPException(
            503,
            "Storage chưa được cấu hình; không lưu file vào filesystem tạm của serverless.",
        )
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    target = settings.upload_dir / file_id
    with target.open("xb") as output:
        output.write(data)
    return f"local:{file_id}"


async def serve_file(row, db):
    if not row:
        raise HTTPException(404, "Không tìm thấy file.")
    headers = {
        "Content-Disposition": f"{'inline' if row.mime_type.startswith('image/') else 'attachment'}; filename*=UTF-8''{quote(row.file_name)}",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
    }
    if row.storage_url == f"database:{row.file_id}":
        stored = db.get(FileAssetContent, row.file_id)
        if not stored:
            raise HTTPException(404, "Không tìm thấy nội dung file.")
        data = bytes(stored.content)
        if len(data) != row.file_size or hashlib.sha256(data).hexdigest() != row.checksum:
            raise HTTPException(409, "Checksum file không hợp lệ.")
        return Response(data, media_type=row.mime_type, headers=headers)
    if row.storage_url.startswith("supabase:"):
        key = row.storage_url.split(":", 1)[1]
        if not key.startswith("file-") or "/" in key or "\\" in key:
            raise HTTPException(409, "Định danh file không hợp lệ.")
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                response = await client.post(
                    f"{settings.supabase_url}/storage/v1/object/sign/{settings.storage_bucket}/{key}",
                    headers={
                        "Authorization": f"Bearer {settings.supabase_service_key}",
                        "apikey": settings.supabase_service_key,
                    },
                    json={"expiresIn": 60},
                )
                response.raise_for_status()
            signed = response.json().get("signedURL")
            if not isinstance(signed, str) or not signed.startswith("/object/sign/"):
                raise ValueError("Invalid signed storage URL")
            return RedirectResponse(
                settings.supabase_url + "/storage/v1" + signed,
                status_code=307,
                headers=headers,
            )
        except (httpx.HTTPError, ValueError, KeyError):
            raise HTTPException(503, "Storage tạm thời không khả dụng.")
    if row.storage_url.startswith("local:"):
        key = row.storage_url.split(":", 1)[1]
        base = settings.upload_dir.resolve()
        target = (base / key).resolve()
        if target.parent != base or not target.is_file():
            raise HTTPException(404, "Không tìm thấy file.")
        data = target.read_bytes()
        if hashlib.sha256(data).hexdigest() != row.checksum:
            raise HTTPException(409, "Checksum file không hợp lệ.")
        return Response(data, media_type=row.mime_type, headers=headers)
    raise HTTPException(
        409, "File cũ chưa được di chuyển sang kho lưu trữ được quản lý."
    )


async def persist_file(db, user, file_id, data, mime, name):
    if mime.startswith("image/"):
        with Image.open(io.BytesIO(data)) as image:
            if image.getexif() or any("xmp" in k.lower() for k in image.info):
                oriented = ImageOps.exif_transpose(image)
                cleaned = Image.new(oriented.mode, oriented.size)
                cleaned.paste(oriented)
                output = io.BytesIO()
                cleaned.save(output, format=image.format, **({"quality": 90} if image.format == "JPEG" else {}))
                data = output.getvalue()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, "Ảnh sau xử lý vượt giới hạn dung lượng.")
    try:
        location = await store_file(file_id, data, mime)
    except httpx.HTTPError:
        raise HTTPException(503, "Không thể lưu ảnh. Vui lòng thử lại.")
    row = FileAsset(file_id=file_id, uploaded_by_user_id=user.user_id,
        organization_id=user.organization_id, file_name=name,
        storage_url=location, mime_type=mime, file_size=len(data),
        checksum=hashlib.sha256(data).hexdigest(), uploaded_at=utcnow())
    db.add(row)
    db.flush()  # Parent exists before the blob FK is inserted; nothing committed yet.
    if location == f"database:{file_id}":
        db.add(FileAssetContent(file_id=file_id, content=data))
    return row


@router.post("/api/lots/{lot_id}/files", status_code=201)
async def upload(
    lot_id: str,
    db: DB,
    user: Staff,
    file: Annotated[UploadFile, File()],
    document_type: Annotated[str, Form(max_length=80)] = "EVIDENCE",
    is_public: Annotated[bool, Form()] = False,
):
    lot = get_scoped_lot(db, user, lot_id)
    farmer_photo = has_role(db, user, "FARMER") and file.content_type in MIMES.values() and document_type in {"HARVEST_EVIDENCE", "CULTIVATION_EVIDENCE"}
    if is_public and not farmer_photo and (
        not (has_role(db,user,"QA") or role_code(db,user)=="ADMIN") or lot.status != "APPROVED"
    ):
        raise HTTPException(
            403, "Chỉ QA/Admin được công khai chứng từ của lô đã phê duyệt."
        )
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    await file.close()
    if not data or len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, "File rỗng hoặc vượt giới hạn dung lượng.")
    mime = validate_file(data, file.content_type)
    file_id = uid("file")
    name = (
        Path((file.filename or "evidence").replace("\\", "/"))
        .name.replace("\r", "")
        .replace("\n", "")[:200]
    )
    row = await persist_file(db, user, file_id, data, mime, name)
    document = LotDocument(
        document_id=uid("document"),
        lot_id=lot_id,
        file_id=file_id,
        uploaded_by_user_id=user.user_id,
        document_type=document_type,
        uploaded_at=utcnow(),
        is_public=is_public,
    )
    db.add(document)
    audit(
        db,
        user,
        "FILE_UPLOADED",
        "LOT_DOCUMENT",
        document.document_id,
        "Chứng từ " + document_type,
    )
    db.commit()
    return {
        "id": file_id,
        "documentId": document.document_id,
        "checksum": row.checksum,
        "isPublic": is_public,
    }


@router.get("/api/lots/{lot_id}/files")
def files(lot_id: str, db: DB, user: Staff):
    get_scoped_lot(db, user, lot_id, lock=False)
    rows = (
        db.query(FileAsset, LotDocument)
        .join(LotDocument, LotDocument.file_id == FileAsset.file_id)
        .filter(LotDocument.lot_id == lot_id)
        .all()
    )
    return {
        "items": [
            {
                "id": f.file_id,
                "name": f.file_name,
                "type": d.document_type,
                "size": f.file_size,
                "checksum": f.checksum,
                "isPublic": d.is_public,
                "mimeType": f.mime_type,
            }
            for f, d in rows
        ]
    }


@router.get("/api/lots/{lot_id}/files/{file_id}")
async def download(lot_id: str, file_id: str, db: DB, user: Staff):
    # Concurrent thumbnails must not take an exclusive stock lock. In an async
    # handler that wait can block the loop before another response releases it.
    lot = get_scoped_lot(db, user, lot_id, lock=False)
    link = db.query(LotDocument).filter_by(lot_id=lot_id, file_id=file_id).first()
    if not link:
        from .packer import cultivation_log_ids
        asset = db.get(FileAsset, file_id)
        can_read_source = asset and (asset.organization_id == user.organization_id or any(has_role(db, user, role) for role in ["PACKER", "QA", "ADMIN"]))
        if can_read_source:
            link = (db.query(CultivationActivityAttachment).join(CultivationActivity)
                .filter(CultivationActivityAttachment.file_id == file_id,
                        CultivationActivity.log_id.in_(cultivation_log_ids(db, lot))).first())
    if not link:
        raise HTTPException(404, "Không tìm thấy file thuộc lô.")
    return await serve_file(db.get(FileAsset, file_id), db)


@router.get("/api/public/trace/{code}/files/{file_id}")
async def public_download(code: str, file_id: str, db: DB):
    qr = db.query(QRCode).filter_by(batch_code=original_trace_code(code)).first()
    if not qr:
        raise HTTPException(404, "Mã truy xuất không tồn tại.")
    passport = build_passport(db, qr)
    visible = {f["id"] for f in passport["documents"]}
    visible.update(f["id"] for activity in passport["cultivationLogs"] for f in activity.get("files", []))
    if file_id not in visible:
        raise HTTPException(404, "File không công khai.")
    return await serve_file(db.get(FileAsset, file_id), db)
