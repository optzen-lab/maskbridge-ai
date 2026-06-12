"""
MaskBridge - replacement engine

This module converts detected spans into neutral mask IDs and applies manual
masks. LLM-facing IDs use coarse categories only:
MASK_PLACE_0001, MASK_NAME_0001, MASK_IDENT_0001, MASK_OTHER_0001.
"""
from __future__ import annotations

import re

from .models import MappingItem, Span

MASK_ID_RE = re.compile(r"MASK_(PLACE|NAME|IDENT|OTHER)_(\d{4})")

# All internal entity types are normalized to one of the LLM-facing categories.
TYPE_TO_PREFIX = {
    "PLACE": "MASK_PLACE",
    "ADDRESS": "MASK_PLACE",
    "NAME": "MASK_NAME",
    "PERSON": "MASK_NAME",
    "IDENT": "MASK_IDENT",
    "CONTACT": "MASK_IDENT",
    "NUMBER": "MASK_IDENT",
    "ID": "MASK_IDENT",
    "TEL": "MASK_IDENT",
    "EMAIL": "MASK_IDENT",
    "ZIP": "MASK_IDENT",
    "IP": "MASK_IDENT",
    "URL": "MASK_IDENT",
    "CASE": "MASK_IDENT",
    "OTHER": "MASK_OTHER",
    "NOUN": "MASK_OTHER",
}


def normalize_entity_type(entity_type: str | None) -> str:
    """Normalize any detector type to PLACE / NAME / IDENT / OTHER."""
    raw = (entity_type or "OTHER").upper()
    prefix = TYPE_TO_PREFIX.get(raw, "MASK_OTHER")
    return prefix.replace("MASK_", "")


def _prefix_for_type(entity_type: str | None) -> str:
    return TYPE_TO_PREFIX.get((entity_type or "OTHER").upper(), "MASK_OTHER")


def choose_non_overlapping_spans(spans: list[Span]) -> list[Span]:
    """Choose non-overlapping spans, preferring longer spans first."""
    ordered = sorted(spans, key=lambda s: (-(s.end - s.start), s.start))
    chosen: list[Span] = []
    for span in ordered:
        if not any(span.overlaps(c) for c in chosen):
            chosen.append(span)
    return sorted(chosen, key=lambda s: s.start)


def _next_mask_id(items: list[MappingItem], entity_type: str) -> str:
    """Return the next ID for the normalized category."""
    prefix = _prefix_for_type(entity_type)
    max_n = 0
    for item in items:
        if item.mask_id.startswith(prefix + "_"):
            m = MASK_ID_RE.fullmatch(item.mask_id)
            if m:
                max_n = max(max_n, int(m.group(2)))
    return f"{prefix}_{max_n + 1:04d}"


def apply_replacements(text: str, spans: list[Span], existing_items: list[MappingItem] | None = None) -> tuple[str, list[MappingItem]]:
    """Apply automatic replacements and return masked text plus mapping items."""
    items: list[MappingItem] = list(existing_items or [])

    # Same original string gets the same ID inside one session.
    original_to_id: dict[str, str] = {i.original: i.mask_id for i in items}
    chosen = choose_non_overlapping_spans(spans)

    result = text
    for span in sorted(chosen, key=lambda s: s.start, reverse=True):
        entity_type = normalize_entity_type(span.entity_type)
        mask_id = original_to_id.get(span.text)
        if not mask_id:
            mask_id = _next_mask_id(items, entity_type)
            item = MappingItem(
                mask_id=mask_id,
                entity_type=entity_type,
                original=span.text,
                source=span.source,
                status="auto_confirmed",
            )
            items.append(item)
            original_to_id[span.text] = mask_id
        result = result[: span.start] + mask_id + result[span.end :]

    # ラベル＋値、敬称付き氏名、住所、日付などで一度高確度に確定した語は、
    # 同じセッション内の他の出現箇所も同じIDで置換します。
    # 例: 「氏名 高橋雄二」で確定した後、文頭の「高橋雄二」も同じIDへ置換する。
    high_confidence_sources = {"label_value", "honorific_person", "address", "date", "organization", "identifier", "regex", "dictionary"}
    for item in sorted(items, key=lambda i: len(i.original), reverse=True):
        if item.source not in high_confidence_sources:
            continue
        if len(item.original) < 2 or item.original.startswith("MASK_"):
            continue
        result = result.replace(item.original, item.mask_id)

    return result, items


def manual_replace(text: str, selected_text: str, items: list[MappingItem]) -> tuple[str, MappingItem | None, bool]:
    """Replace user-selected text as OTHER. No manual category selection is required."""
    selected_text = (selected_text or "").strip()
    if not selected_text or selected_text not in text:
        return text, None, False

    for item in items:
        if item.original == selected_text:
            mask_id = item.mask_id
            break
    else:
        mask_id = _next_mask_id(items, "OTHER")
        item = MappingItem(mask_id=mask_id, entity_type="OTHER", original=selected_text, source="manual_selection", status="confirmed")
        items.append(item)

    # Replace all identical appearances in the current masked text for session-local learning.
    return text.replace(selected_text, mask_id), item, True
