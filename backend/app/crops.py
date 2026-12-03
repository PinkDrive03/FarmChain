import hashlib
import unicodedata
from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from .models import CropType


def resolve_crop(db, crop_type_id=None, crop_name=None):
    if crop_name:
        name = unicodedata.normalize("NFC", " ".join(crop_name.split()))
        if len(name) < 2:
            raise HTTPException(422, "Hãy nhập loại cây từ 2 ký tự trở lên.")
        existing = (
            db.query(CropType)
            .filter(func.lower(CropType.crop_name) == name.lower())
            .first()
        )
        if existing:
            if existing.status != "ACTIVE":
                raise HTTPException(422, "Loại cây đã ngừng sử dụng.")
            return existing.crop_type_id
        identifier = "crop-" + hashlib.sha256(name.casefold().encode()).hexdigest()[:24]
        # sqlite3 legacy transaction mode does not BEGIN for a SELECT/SAVEPOINT.
        # Start the outer transaction so releasing the savepoint cannot commit a
        # crop if the enclosing area validation/write subsequently rolls back.
        connection = db.connection()
        if (
            connection.dialect.name == "sqlite"
            and not connection.connection.driver_connection.in_transaction
        ):
            connection.exec_driver_sql("BEGIN")
        try:
            with db.begin_nested():
                db.add(
                    CropType(
                        crop_type_id=identifier,
                        crop_name=name,
                        variety="Chưa khai báo",
                        description="",
                    )
                )
                db.flush()
        except IntegrityError:
            existing = db.get(CropType, identifier)
            if not existing:
                raise
        return identifier
    if crop_type_id and db.get(CropType, crop_type_id) and db.get(CropType, crop_type_id).status == "ACTIVE":
        return crop_type_id
    raise HTTPException(422, "Hãy nhập tên loại cây hoặc chọn cây đã có.")
