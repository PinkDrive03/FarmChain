"""Synthetic demo fixtures for disposable PostgreSQL/WASM tests only."""

import json
import os
from pathlib import Path
import sys

os.environ.update(
    FARMCHAIN_DATABASE_URL="sqlite://",
    FARMCHAIN_ENV="test",
    FARMCHAIN_DEMO_MODE="true",
    FARMCHAIN_PASSWORD_ITERATIONS="1000",
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from app.database import Base
from app.seed import seed_database
from app.canonical import normalize

fixture_engine = create_engine("sqlite://")
Base.metadata.create_all(fixture_engine)
with Session(fixture_engine) as db:
    seed_database(db)
result = []
with fixture_engine.connect() as connection:
    for table in Base.metadata.sorted_tables:
        result.append(
            {
                "table": table.name,
                "jsonColumns": [c.name for c in table.columns if str(c.type) == "JSON"],
                "rows": [
                    normalize(dict(r))
                    for r in connection.execute(select(table)).mappings()
                ],
            }
        )
Path(sys.argv[1]).write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
