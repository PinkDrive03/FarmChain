from __future__ import annotations

import os
import tempfile
import pytest
from pathlib import Path


TEST_DIRECTORY = tempfile.TemporaryDirectory(prefix="farmchain-tests-")
TEST_DB = Path(TEST_DIRECTORY.name) / "test.db"

os.environ["FARMCHAIN_DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["FARMCHAIN_DEMO_MODE"] = "true"
os.environ["FARMCHAIN_PASSWORD_ITERATIONS"] = "1000"
os.environ["FARMCHAIN_ENV"] = "test"
os.environ["FARMCHAIN_AUTO_MIGRATE"] = "false"
os.environ["FARMCHAIN_UPLOAD_DIR"] = str(Path(TEST_DIRECTORY.name) / "uploads")
os.environ["GEMINI_API_KEY"] = ""
os.environ["FARMCHAIN_BLOCKCHAIN_RPC_URL"] = ""
os.environ["FARMCHAIN_BLOCKCHAIN_CONFIRMATIONS"] = "1"


from app.database import SessionLocal, migrate_database  # noqa: E402
from app.database import engine
from app.seed import seed_database  # noqa: E402


migrate_database()
with SessionLocal() as session:
    seed_database(session)


@pytest.fixture(scope="session", autouse=True)
def cleanup_database():
    yield
    engine.dispose()
    TEST_DIRECTORY.cleanup()
