"""
MaskBridge - 学校・会社等の強制マスク検出モジュール

学校名、会社名、法人名などは、所属・経歴・勤務先・関係先を示す
可能性があるため、候補ではなく強制マスクします。
ただし、LLMへは施設・会社などの細分類を渡さず、MASK_OTHER_xxxx として扱います。
"""
from __future__ import annotations

import re

from .models import Span

# 学校名。県立・市立などの接頭情報も含めて広めに拾います。
_SCHOOL_RE = re.compile(
    r"[一-龥ぁ-んァ-ヶーA-Za-z0-9〇○]{2,40}"
    r"(?:小学校|中学校|高等学校|高校|大学|短期大学|専門学校|幼稚園|保育園|こども園|学院|学園)"
)

# 会社・法人名。前置型と後置型を両方拾います。
_COMPANY_RE = re.compile(
    r"(?:株式会社|有限会社|合同会社|学校法人|医療法人|社会福祉法人|一般社団法人|NPO法人)"
    r"[一-龥ぁ-んァ-ヶーA-Za-z0-9〇○]{1,40}"
    r"|"
    r"[一-龥ぁ-んァ-ヶーA-Za-z0-9〇○]{2,40}"
    r"(?:株式会社|有限会社|合同会社)"
)


# 会社名の直後に役職が続く場合は、会社名部分だけをマスクします。
# 例: 「株式会社プレア代表取締役」→「株式会社プレア」
_TITLE_TAILS = ["代表取締役", "取締役", "社長", "部長", "課長", "係長", "担当者"]


def _trim_company_role(value: str) -> str:
    """会社名の後ろに付いた役職語を切り離します。"""
    for title in _TITLE_TAILS:
        pos = value.find(title)
        if pos > 0:
            return value[:pos]
    return value


def detect_organization_entities(text: str) -> list[Span]:
    """学校名・会社名らしい表現を強制マスク対象として返します。"""
    spans: list[Span] = []
    for pattern in (_SCHOOL_RE, _COMPANY_RE):
        for m in pattern.finditer(text):
            value = _trim_company_role(m.group(0)) if "会社" in m.group(0) or "法人" in m.group(0) else m.group(0)
            if not value:
                continue
            spans.append(
                Span(
                    start=m.start(),
                    end=m.start() + len(value),
                    text=value,
                    entity_type="OTHER",
                    source="organization",
                    status="auto_confirmed",
                )
            )
    return spans
