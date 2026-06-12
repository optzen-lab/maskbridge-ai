"""
MaskBridge - 健康・医療関連の注意候補検出モジュール

健康情報や医療情報は、氏名・住所とは別のセンシティブ情報です。
ここでは強制マスクせず、赤候補として表示し、人間がマスク要否を判断できるようにします。
"""
from __future__ import annotations

import re
from typing import Any

from .models import Span


def _load_terms(config: dict[str, Any]) -> list[str]:
    """設定ファイルから注意語を読み取り、長い語から優先して返します。"""
    terms = config.get("health_terms", []) if isinstance(config, dict) else []
    return sorted({str(t).strip() for t in terms if str(t).strip()}, key=len, reverse=True)


def detect_health_candidates(text: str, config: dict[str, Any]) -> list[Span]:
    """健康・医療関連語を赤候補として返します。"""
    spans: list[Span] = []
    for term in _load_terms(config):
        for m in re.finditer(re.escape(term), text):
            spans.append(Span(start=m.start(), end=m.end(), text=m.group(0), entity_type="OTHER", source="health", status="candidate"))
    return spans
