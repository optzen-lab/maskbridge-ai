"""
MaskBridge - legacy confirmed person detector

This module is kept for compatibility with earlier MVP versions. v4 uses
honorific_person_detector instead of a person-name dictionary.
"""
from __future__ import annotations

from .dictionary_detector import _variants
from .models import Span


def detect_confirmed_persons(text: str, persons: list[str], honorifics: list[str]) -> list[Span]:
    """Legacy dictionary-based person matching. Prefer honorific detection in v4."""
    spans: list[Span] = []
    for term in persons or []:
        term = (term or "").strip()
        if not term:
            continue
        for v in _variants(term, honorifics):
            pos = 0
            while True:
                idx = text.find(v, pos)
                if idx == -1:
                    break
                spans.append(Span(start=idx, end=idx + len(v), text=v, entity_type="NAME", source="dictionary", status="auto_confirmed"))
                pos = idx + len(v)
    return spans
