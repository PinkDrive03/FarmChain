"""Configure the existing URL-only QR resolver, with backup and admin audit."""
import argparse
import json
import os
import sys
from dataclasses import replace
from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app import qr_config
from app.database import SessionLocal, engine
from app.models import UserAccount, Role, GS1Config, QAInspectionReport, QRCode
from app.operations import backup

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--public-base-url", required=True)
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()
qr_config.settings = replace(qr_config.settings, public_base_url=args.public_base_url, environment="production")
base = qr_config.trace_base_url()
with SessionLocal() as db:
    admin = db.query(UserAccount).join(Role, UserAccount.role_id == Role.role_id).filter(Role.role_code == "ADMIN", UserAccount.status == "ACTIVE").first()
    if not admin:
        raise SystemExit("No active system administrator; no configuration changed.")
    before = {"qr": db.query(QRCode).count(), "reports": db.query(QAInspectionReport).count()}
    existing = db.query(GS1Config).filter_by(status="ACTIVE").first()
    if not args.apply:
        print(json.dumps({"publicBaseUrl": base, "action": "keep_existing" if existing else "initialize_resolver", "businessWrites": False}))
        raise SystemExit(0)
    if not existing:
        folder = Path(os.environ["LOCALAPPDATA"]) / "FarmChain" / "qr-resolver-fix"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / ("before-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f") + ".json")
        backup(engine, path)
    config, _ = qr_config.ensure_qr_config(db, admin)
    db.commit()
    after = {"qr": db.query(QRCode).count(), "reports": db.query(QAInspectionReport).count()}
    assert before == after, "Unexpected business record changes"
    print(json.dumps({"status": "ready", "resolverDomain": config.resolver_domain, "configId": config.config_id,
                      "businessWrites": False, "configurationOnly": True}))
