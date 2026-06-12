"""
MaskBridge - identifier / spoken identifier force detector

This module detects identifiers that often appear in typed text or speech
transcripts: digit runs, alphabet runs, phone-like digit sequences, and spoken
email markers such as 「アットマーク」 and 「ドット」.
"""
from __future__ import annotations

import re

from .models import Span

_DIGIT_CHARS_RE = re.compile(r"[0-9０-９]")

# Arabic digit sequences with separators such as spaces, hyphens, and 「の」.
_DIGIT_RUN_RE = re.compile(r"(?<![0-9０-９A-Za-z])(?:[0-9０-９]+(?:[\s　\-ー－のノ]+[0-9０-９]+)+|[0-9０-９]{3,})(?![0-9０-９A-Za-z])")

# Long alphabet/alphanumeric fragments are often IDs, account names, or email parts.
_ALPHA_RUN_RE = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z][A-Za-z0-9._\-]{2,}(?![A-Za-z0-9_])")

# Speech-to-text email style: yamada アットマーク example ドット com
_SPOKEN_EMAIL_RE = re.compile(
    r"[A-Za-z0-9._\-ぁ-んァ-ヶー一-龥]{1,40}"
    r"(?:\s|　)*(?:アットマーク|アット|＠|@)(?:\s|　)*"
    r"[A-Za-z0-9._\-ぁ-んァ-ヶー一-龥]{1,40}"
    r"(?:(?:\s|　)*(?:ドット|dot|\.)(?:\s|　)*[A-Za-z0-9ぁ-んァ-ヶー一-龥]{1,20})?"
)

# Spoken number token sequence. Keep this conservative to reduce false positives.
_SPOKEN_NUMBER_TOKEN_RE = re.compile(
    r"(?:ゼロ|れい|零|まる|マル|いち|イチ|一|に|ニ|二|さん|サン|三|よん|ヨン|四|し|シ|ご|ゴ|ゴー|五|ろく|ロク|六|なな|ナナ|七|はち|ハチ|八|きゅう|キュウ|キュー|九|く|ク)"
)
_SPOKEN_NUMBER_SEQ_RE = re.compile(
    r"(?:(?:ゼロ|れい|零|まる|マル|いち|イチ|一|に|ニ|二|さん|サン|三|よん|ヨン|四|し|シ|ご|ゴ|ゴー|五|ろく|ロク|六|なな|ナナ|七|はち|ハチ|八|きゅう|キュウ|キュー|九|く|ク)(?:\s|　|の|ノ|ハイフン|ー|-|、|，)*){3,}"
)


def _digit_count(value: str) -> int:
    return len(_DIGIT_CHARS_RE.findall(value))


def _spoken_token_count(value: str) -> int:
    return len(_SPOKEN_NUMBER_TOKEN_RE.findall(value))


def _span(start: int, end: int, text: str, source: str = "identifier") -> Span:
    return Span(start=start, end=end, text=text, entity_type="IDENT", source="identifier", status="auto_confirmed")


def detect_identifier_entities(text: str, min_digits: int = 3, min_alpha_run: int = 3, spoken_number_min_tokens: int = 3) -> list[Span]:
    """識別情報らしい文字列を検出し、強制マスク対象として返します。"""
    spans: list[Span] = []

    for m in _SPOKEN_EMAIL_RE.finditer(text):
        spans.append(_span(m.start(), m.end(), m.group(0)))

    for m in _DIGIT_RUN_RE.finditer(text):
        if _digit_count(m.group(0)) >= min_digits:
            spans.append(_span(m.start(), m.end(), m.group(0)))

    # TELやMailのような項目ラベル自体は機密ではないため、英字連続としてはマスクしません。
    label_words = {"TEL", "Tel", "tel", "MAIL", "Mail", "mail"}
    for m in _ALPHA_RUN_RE.finditer(text):
        value = m.group(0)
        if value in label_words:
            continue
        if len(value) >= min_alpha_run:
            spans.append(_span(m.start(), m.end(), value))

    for m in _SPOKEN_NUMBER_SEQ_RE.finditer(text):
        value = m.group(0).strip()
        if _spoken_token_count(value) >= spoken_number_min_tokens:
            spans.append(_span(m.start(), m.end(), value))

    return spans
