"""
MaskBridge - session utilities

This module creates session IDs and resolves session directories. Sessions are
not tenant-specific in the MVP because cloud use is limited to demos.
"""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .config_loader import ROOT

try:
    TZ = ZoneInfo("Asia/Tokyo")
except ZoneInfoNotFoundError:
    # Windows local environments may need tzdata; fall back to fixed JST.
    TZ = timezone(timedelta(hours=9))


def new_session_id() -> str:
    """Create a timestamp-based session ID with a short random suffix."""
    return datetime.now(TZ).strftime("%Y%m%d_%H%M%S_") + secrets.token_hex(2)


def session_dir(base_dir: str, session_id: str) -> Path:
    """Return and create the directory for a session."""
    base = Path(base_dir)
    if not base.is_absolute():
        base = ROOT / base
    path = base / session_id
    path.mkdir(parents=True, exist_ok=True)
    return path
