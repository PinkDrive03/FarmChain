"""Presentation aliases; original codes, evidence and historical rows are immutable."""
import json
from pathlib import Path


LABELS_PATH = Path(__file__).resolve().parents[2] / "lib" / "record-labels.json"
LABELS = json.loads(LABELS_PATH.read_text(encoding="utf-8"))
CODE_ALIASES = {alias.upper(): original for original, alias in LABELS["codes"].items()}


def original_trace_code(code: str) -> str:
    return CODE_ALIASES.get(code.upper(), code.upper())


def display_trace_code(code: str) -> str:
    return LABELS["codes"].get(code, code)
