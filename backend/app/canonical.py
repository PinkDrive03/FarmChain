"""FC-C14N-1: UTF-8 NFC, sorted keys, compact JSON; decimals are exact strings.
Floats are normalized through their decimal string; exact measurements use Decimal.
"""

import hashlib
import json
import math
import unicodedata
from datetime import date, datetime, timezone
from decimal import Decimal


def normalize(value):
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value)
    if isinstance(value, datetime):
        return (
            value.replace(tzinfo=value.tzinfo or timezone.utc)
            .astimezone(timezone.utc)
            .isoformat(timespec="microseconds")
            .replace("+00:00", "Z")
        )
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("Non-finite decimal")
        return format(value.normalize(), "f") if value else "0"
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Non-finite number")
        return normalize(Decimal(str(value)))
    if isinstance(value, dict):
        result = {normalize(k): normalize(v) for k, v in value.items()}
        if len(result) != len(value):
            raise ValueError("Duplicate normalized keys")
        return result
    if isinstance(value, (list, tuple)):
        return [normalize(v) for v in value]
    if value is None or isinstance(value, (bool, int)):
        return value
    raise TypeError(f"Unsupported canonical type: {type(value).__name__}")


def canonical_json(value):
    return json.dumps(
        normalize(value),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def data_hash(value):
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()
