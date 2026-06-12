"""
MaskBridge - 共通データモデル

MaskBridge内で使う小さなデータ構造を定義します。
Spanは検出された文字範囲、MappingItemはマスクIDと元文字列の対応情報を表します。
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal

# sourceは意味分類ではなく、どの処理で検出されたかを示す運用上の区分です。
Source = Literal[
    "regex",
    "identifier",
    "dictionary",
    "honorific_person",
    "address",
    "proper_noun",
    "manual_selection",
    "date",
    "organization",
    "label_value",
    "health",
]


@dataclass
class Span:
    """置換前に検出された文字範囲を表します。"""

    start: int
    end: int
    text: str
    entity_type: str
    source: Source
    status: str = "auto_confirmed"

    def overlaps(self, other: "Span") -> bool:
        """この範囲が別の範囲と重なっている場合にTrueを返します。"""
        return not (self.end <= other.start or other.end <= self.start)


@dataclass
class MappingItem:
    """LLM出力を復号・再対応付けするために保存する対応情報です。"""

    mask_id: str
    entity_type: str
    original: str
    source: Source
    status: str = "confirmed"

    def to_dict(self) -> dict:
        """JSON保存できる辞書形式に変換します。"""
        return asdict(self)
