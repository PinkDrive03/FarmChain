"""Vercel ASGI entry point. The existing Next.js frontend stays untouched."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
