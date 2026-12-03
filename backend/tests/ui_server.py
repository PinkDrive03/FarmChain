"""Disposable UI test API: never connects to the project's configured database.

Run with the backend Python interpreter; API binds only to 127.0.0.1:8001.
All demo records and uploads live in a newly created temporary directory.
"""

import os
from pathlib import Path
import sys
import tempfile

directory = Path(tempfile.mkdtemp(prefix="farmchain-farmer-ui-")).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.update(
    {
        "FARMCHAIN_DATABASE_URL": "sqlite:///" + (directory / "ui.db").as_posix(),
        "FARMCHAIN_MIGRATION_DATABASE_URL": "",
        "FARMCHAIN_ENV": "test",
        "FARMCHAIN_AUTO_MIGRATE": "false",
        "FARMCHAIN_DEMO_MODE": "true",
        "FARMCHAIN_FRONTEND_ORIGIN": "http://127.0.0.1:3001",
        "FARMCHAIN_PUBLIC_BASE_URL": "http://127.0.0.1:3001",
        "FARMCHAIN_SESSION_COOKIE": "farmchain_ui_test",
        "FARMCHAIN_UPLOAD_DIR": str(directory / "uploads"),
        "GEMINI_API_KEY": "",
        "FARMCHAIN_BLOCKCHAIN_RPC_URL": "",
        "SUPABASE_URL": "",
        "SUPABASE_SERVICE_ROLE_KEY": "",
    }
)

from app.database import engine, migrate_database, SessionLocal  # noqa: E402
from app.seed import seed_database  # noqa: E402
from app.main import app  # noqa: E402
import uvicorn  # noqa: E402

assert (
    engine.dialect.name == "sqlite"
    and Path(engine.url.database).resolve() == directory / "ui.db"
)
migrate_database()
with SessionLocal() as session:
    seed_database(session)
print("Disposable UI database:", directory, flush=True)
uvicorn.run(app, host="127.0.0.1", port=8001)
