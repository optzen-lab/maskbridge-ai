"""
MaskBridge - 任意辞書検出モジュール

辞書一致は補助機能です。MaskBridgeは大規模な固有名詞辞書に依存しない方針です。
顧客固有の語句などで有効化した場合のみ、辞書一致語を強制マスクします。
"""
from __future__ import annotations

from .models import Span


def _variants(term: str, honorifics: list[str]) -> list[str]:
    """設定された敬称を付加した語形バリエーションを返します。"""
    values = [term]
    for h in honorifics:
        values.append(term + h)
    return sorted(set(values), key=len, reverse=True)


def detect_dictionary_entities(text: str, dictionary: dict[str, list[str]], honorifics: list[str]) -> list[Span]:
    """任意辞書に登録された語句を検出します。"""
    spans: list[Span] = []
    for entity_type, terms in (dictionary or {}).items():
        for term in terms or []:
            if not term:
                continue
            for v in _variants(term, honorifics):
                pos = 0
                while True:
                    idx = text.find(v, pos)
                    if idx == -1:
                        break
                    spans.append(
                        Span(
                            start=idx,
                            end=idx + len(v),
                            text=v,
                            entity_type=entity_type,
                            source="dictionary",
                            status="auto_confirmed",
                        )
                    )
                    pos = idx + len(v)
    return spans
