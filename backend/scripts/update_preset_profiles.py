"""Update account display profiles without replacing accounts or their history."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api_common import audit
from app.database import SessionLocal, engine
from app.models import Organization, UserAccount
from app.operations import backup
from app.preset_accounts import PRESET_PROFILES


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--backup", required=True)
    args = parser.parse_args()
    if engine.url.database != "farmchain" or engine.dialect.name != "mysql":
        raise RuntimeError("Expected the existing FarmChain MySQL database")
    backup(engine, args.backup)
    with SessionLocal() as db:
        admin = db.get(UserAccount, "admin-demo")
        if not admin:
            raise RuntimeError("Expected administrator is missing")
        updated = 0
        for user_id, (name, email, legacy_email) in PRESET_PROFILES.items():
            user = db.get(UserAccount, user_id)
            if not user or user.email not in (email, legacy_email):
                raise RuntimeError(f"Account identity mismatch: {user_id}")
            # Preserve existing personal names; replace the generic customer label.
            name = name if user.full_name == "Khách hàng Demo" else user.full_name
            old = {"fullName": user.full_name, "email": user.email}
            new = {"fullName": name, "email": email}
            if old != new:
                user.full_name, user.email = name, email
                audit(db, admin, "ACCOUNT_PROFILE_UPDATED", "USER_ACCOUNT", user_id,
                      "Cập nhật họ tên và địa chỉ đăng nhập nội bộ, giữ nguyên tài khoản và lịch sử.",
                      old_value=old, new_value=new)
                updated += 1
            organization = db.get(Organization, user.organization_id)
            if organization and organization.email == legacy_email:
                organization.email = email
        db.commit()
        print(json.dumps({"updatedAccounts": updated, "backup": str(Path(args.backup).resolve())}))


if __name__ == "__main__":
    main()
