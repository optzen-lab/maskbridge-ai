"""
MaskBridge - 敬称付き個人名の強制マスク検出モジュール

このモジュールは、「山田さん」「高橋様」「佐藤氏」「太郎くん」のように、
敬称・呼称が付いた人物らしい表現を検出し、個人名として強制マスクします。
人物名辞書は使わず、表面パターンだけで判定します。
"""
from __future__ import annotations

import re

from .models import Span

# 「あの人」のような代名詞が個人名扱いされるのを避けます。
_PRONOUN_PREFIXES = ("この", "その", "あの", "どの")


def detect_honorific_persons(text: str, honorifics: list[str]) -> list[Span]:
    """設定された敬称で終わる文字列を個人名として強制マスクします。"""
    spans: list[Span] = []
    if not honorifics:
        return spans

    honorific_pattern = "|".join(re.escape(h) for h in sorted(honorifics, key=len, reverse=True))
    # 名前部分は漢字・ひらがな・カタカナを許可します。空白を含む長い文節は対象外です。
    pattern = re.compile(rf"(?<![一-龥ぁ-んァ-ヶー])([一-龥ぁ-んァ-ヶー]{{1,12}}(?:{honorific_pattern}))")

    for m in pattern.finditer(text):
        value = m.group(1)
        if any(value.startswith(p) for p in _PRONOUN_PREFIXES):
            continue
        spans.append(
            Span(
                start=m.start(1),
                end=m.end(1),
                text=value,
                entity_type="NAME",
                source="honorific_person",
                status="auto_confirmed",
            )
        )
    return spans
