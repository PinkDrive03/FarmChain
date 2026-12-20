from __future__ import annotations

import os
import tempfile
import pytest
from pathlib import Path


TEST_DIRECTORY = tempfile.TemporaryDirectory(prefix="farmchain-tests-")
TEST_DB = Path(TEST_DIRECTORY.name) / "test.db"

test_url=os.getenv("FARMCHAIN_TEST_DATABASE_URL","")
if test_url:
    from sqlalchemy.engine import make_url
    parsed=make_url(test_url)
    if not parsed.drivername.startswith('mysql') or not (parsed.database or '').startswith('farmchain_test_trace_'):
        raise RuntimeError('Only a separate farmchain_test_trace_* MySQL database can be used for persistence tests.')
os.environ["FARMCHAIN_DATABASE_URL"] = test_url or f"sqlite:///{TEST_DB.as_posix()}"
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
