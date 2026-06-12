"""
MaskBridge - audit log writer

This module writes operation-level logs. It intentionally avoids storing raw
source text in audit events.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from .session import TZ, session_dir
from .storage import get_base_dir


def append_event(policy: dict[str, Any], session_id: str, event: str, **payload: Any) -> None:
    """Append one JSONL audit event when audit logging is enabled."""
    files = policy.get("storage", {}).get("files", {})
    cfg = files.get("audit_log", {})
    if not cfg.get("enabled", False):
        return
    filename = cfg.get("filename", "audit_log.jsonl")
    path = session_dir(get_base_dir(policy), session_id) / filename
    record = {
        "timestamp": datetime.now(TZ).isoformat(timespec="seconds"),
        "event": event,
        "session_id": session_id,
        **payload,
    }
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
