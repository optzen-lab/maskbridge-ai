"""
MaskBridge - 日付強制マスク検出モジュール

このモジュールは、生年月日・行動日・手術日など、個人特定や
センシティブ情報につながりやすい日付表現を検出し、強制マスクします。
日付は細かい分類をLLMへ渡さず、識別情報 MASK_IDENT_xxxx として扱います。
"""
from __future__ import annotations

import re

from .models import Span

# 令和・平成などを含む和暦、または西暦を含む年月日・年月。
_JP_DATE_RE = re.compile(
    r"(?<![0-9０-９])"
    r"(?:"
    r"(?:\d{4}|[０-９]{4}|令和\d{1,2}|平成\d{1,2}|昭和\d{1,2}|R\d{1,2}|H\d{1,2}|S\d{1,2})年"
    r"\s*\d{1,2}月(?:\s*\d{1,2}日)?"
    r"|"
    r"\d{1,2}月\d{1,2}日"
    r"|"
    r"(?:\d{4}|[０-９]{4})年"
    r")"
)

# 2026/4/15, 2026-04-15, 4/15, 8-14 のような表記。
_SLASH_DATE_RE = re.compile(
    r"(?<![0-9０-９A-Za-z])"
    r"(?:\d{4}[/-]\d{1,2}[/-]\d{1,2}|\d{1,2}[/-]\d{1,2})"
    r"(?![0-9０-９A-Za-z])"
)


def detect_date_entities(text: str) -> list[Span]:
    """日付らしい表現を検出し、強制マスク対象として返します。"""
    spans: list[Span] = []
    for pattern in (_JP_DATE_RE, _SLASH_DATE_RE):
        for m in pattern.finditer(text):
            spans.append(
                Span(
                    start=m.start(),
                    end=m.end(),
                    text=m.group(0),
                    entity_type="IDENT",
                    source="date",
                    status="auto_confirmed",
                )
            )
    return spans
