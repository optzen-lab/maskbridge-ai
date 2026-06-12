"""
MaskBridge - remapper

This module replaces mask IDs in LLM output with their original strings. It also
reports unresolved IDs and unused mappings so the user can review ID drift.
"""
from __future__ import annotations

import re

from .models import MappingItem

MASK_ID_RE = re.compile(r"(?<![A-Za-z0-9_])MASK_(?:PLACE|NAME|IDENT|OTHER)_\d{4}(?![A-Za-z0-9_])")


def remap_text(masked_output: str, items: list[MappingItem]) -> tuple[str, dict]:
    """Remap MASK_* IDs back to original text and return a validation report."""
    mapping = {i.mask_id: i.original for i in items}
    ids_in_text = sorted(set(MASK_ID_RE.findall(masked_output)))
    unresolved = [mid for mid in ids_in_text if mid not in mapping]
    unused = [mid for mid in mapping if mid not in ids_in_text]

    result = masked_output
    for mask_id, original in sorted(mapping.items(), key=lambda kv: len(kv[0]), reverse=True):
        result = re.sub(rf"(?<![A-Za-z0-9_]){re.escape(mask_id)}(?![A-Za-z0-9_])", original, result)
    return result, {"unresolved_ids": unresolved, "unused_ids": unused, "ids_in_text": ids_in_text}
