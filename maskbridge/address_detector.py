"""
MaskBridge - 住所・場所の強制マスク検出モジュール

このモジュールは、日本語の住所・地名らしい文字列を検出し、強制マスクします。
住所断片は再識別リスクが高いため、候補ではなく自動的にマスクします。
"""
from __future__ import annotations

import re

from .models import Span

# 都道府県＋市区町村、または市区町村を拾います。
_PLACE_HEAD_RE = re.compile(
    r"(?:[一-龥ぁ-んァ-ヶー]{2,12}(?:都|道|府|県))?"
    r"[一-龥ぁ-んァ-ヶー]{1,20}(?:市|区|町|村|郡)"
)

# 「香川県出身」のような都道府県単独も拾います。
# 「バイクで国道」のように、語尾が「道」で終わる一般表現を誤検出しないよう、
# 都道府県名は実在する47都道府県名だけを対象にします。
_PREF_ONLY_RE = re.compile(r"(?:北海道|青森県|岩手県|宮城県|秋田県|山形県|福島県|茨城県|栃木県|群馬県|埼玉県|千葉県|東京都|神奈川県|新潟県|富山県|石川県|福井県|山梨県|長野県|岐阜県|静岡県|愛知県|三重県|滋賀県|京都府|大阪府|兵庫県|奈良県|和歌山県|鳥取県|島根県|岡山県|広島県|山口県|徳島県|香川県|愛媛県|高知県|福岡県|佐賀県|長崎県|熊本県|大分県|宮崎県|鹿児島県|沖縄県)(?!立)")

# Tail characters that often appear in Japanese addresses.
_ALLOWED_TAIL_RE = re.compile(r"^[一-龥ぁ-んァ-ヶー0-9０-９\-ー－丁目番地号のノヶケ大字字]+")
_DIGIT_RE = re.compile(r"[0-9０-９]")
_TRIM_RE = re.compile(r"[、。,.．\s　]+$")

# Stop extending when common particles appear after the address.
_STOP_CHARS = "でにへをがはと、。,.．\n\r\t "


def _trim_to_last_digit(candidate: str) -> str:
    """If candidate contains digits, keep text through address-like digit tail."""
    last_digit = None
    for i, ch in enumerate(candidate):
        if _DIGIT_RE.fullmatch(ch):
            last_digit = i
    if last_digit is None:
        return candidate

    # Include common address suffix chars after the last digit.
    end = last_digit + 1
    while end < len(candidate) and candidate[end] in "-ー－丁目番地号0123456789０１２３４５６７８９":
        end += 1
    return candidate[:end]


def detect_address_like_entities(text: str, max_tail_chars: int = 50, digit_scan_chars: int = 50) -> list[Span]:
    """Detect address/place spans.

    Rule:
    - If only 「倉敷市」「岡山県」 etc. is found, mask that place expression.
    - If a number appears within a short distance after city/ward/town/village,
      extend the mask through the numeric address portion.
    """
    spans: list[Span] = []

    for m in _PLACE_HEAD_RE.finditer(text):
        start = m.start()
        head = m.group(0)

        # If the greedy regex swallowed a preceding particle, trim it.
        # Example: 「住所は岡山県浅口市」 should start at 「岡山県」, not 「住所は」.
        trim_pos = max(head.rfind(ch) for ch in "はがをにへでと")
        if trim_pos >= 0:
            start += trim_pos + 1
            head = head[trim_pos + 1 :]

        tail_area = text[m.end() : m.end() + max_tail_chars]
        tail_match = _ALLOWED_TAIL_RE.match(tail_area)
        tail = tail_match.group(0) if tail_match else ""

        # Stop at particles/punctuation if they appear before any digit tail.
        stop_positions = [tail.find(ch) for ch in _STOP_CHARS if tail.find(ch) >= 0]
        if stop_positions:
            tail = tail[: min(stop_positions)]

        candidate = _TRIM_RE.sub("", head + tail)

        # If a number appears nearby, include text through the address number.
        after_head = candidate[len(head) :]
        if _DIGIT_RE.search(after_head[:digit_scan_chars]):
            candidate = _trim_to_last_digit(candidate)
        else:
            # No number nearby: mask only the place head, not arbitrary tail.
            candidate = head

        if len(candidate) < 2:
            continue

        spans.append(
            Span(
                start=start,
                end=start + len(candidate),
                text=candidate,
                entity_type="PLACE",
                source="address",
                status="auto_confirmed",
            )
        )

    # 都道府県単独の地名を追加します。市区町村を含む既存範囲と重なる場合は追加しません。
    for m in _PREF_ONLY_RE.finditer(text):
        if any(not (m.end() <= s.start or s.end <= m.start()) for s in spans):
            continue
        spans.append(
            Span(
                start=m.start(),
                end=m.end(),
                text=m.group(0),
                entity_type="PLACE",
                source="address",
                status="auto_confirmed",
            )
        )

    return spans
