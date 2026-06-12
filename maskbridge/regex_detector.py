"""
MaskBridge - 正規表現による強制マスク検出モジュール

電話番号、メールアドレス、URL、案件番号など、形式で判断しやすい識別情報を
設定済みの正規表現で検出します。検出結果は置換エンジン側で識別情報系IDに正規化します。
"""
from __future__ import annotations

import re

from .models import Span


def detect_regex_entities(text: str, patterns: dict[str, list[str]]) -> list[Span]:
    """設定された正規表現に一致する範囲を強制マスク対象として返します。"""
    spans: list[Span] = []
    for entity_type, regexes in patterns.items():
        for pattern in regexes or []:
            for m in re.finditer(pattern, text):
                spans.append(
                    Span(
                        start=m.start(),
                        end=m.end(),
                        text=m.group(0),
                        entity_type="IDENT",
                        source="regex",
                        status="auto_confirmed",
                    )
                )
    return spans
