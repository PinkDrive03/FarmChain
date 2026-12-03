"""Versioned operational thresholds, never food safety limits."""
from sqlalchemy import select
from .database import Base

DEFAULT_POLICY = {"stallHours": 24, "receiptLossPercent": 5, "processingLossPercent": 10}


def policy(db):
    t = Base.metadata.tables["control_config_version"]
    row = db.execute(select(t).where(t.c.config_key == "operations").order_by(t.c.version.desc()).limit(1)).mappings().first()
    return {"version": row.version if row else 0, "values": row.payload_json if row else dict(DEFAULT_POLICY)}
