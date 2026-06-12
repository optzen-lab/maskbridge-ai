"""
MaskBridge - ラベル＋値形式の強制マスク検出モジュール

報告書・プロフィール・聞き取りメモでは、次のような形式がよく使われます。

    氏名：高橋雄二
    氏名 高橋雄二
    父　太郎

このモジュールは、設定ファイル config/profile_labels.yaml に登録されたラベルを使い、
ラベル部分は残したまま、右側の値だけを強制マスク対象として返します。
ラベル候補はコードに直書きせず、運用側で追加しやすいよう設定化しています。
"""
from __future__ import annotations

import re
from typing import Any

from .models import Span

# 値側がこの語だけなら、家族構成などの一般的関係語として残します。
_RELATION_ONLY_WORDS = {
    "父", "母", "兄", "弟", "姉", "妹", "夫", "妻", "子", "長男", "長女", "次男", "次女",
    "祖父", "祖母", "家族", "同居", "単身", "なし", "無し", "不明",
}

# ラベルと値の区切り。
# コロンだけでなく、半角スペース・全角スペース・タブも許可します。
_SEPARATOR = r"(?:[:：]\s*|[ \t　]+)"


def _default_label_config() -> dict[str, Any]:
    """設定ファイルが無い場合の最小ラベル定義を返します。"""
    return {
        "labels": [
            {"label": "氏名", "mask_type": "NAME", "value_mode": "full_value"},
            {"label": "名前", "mask_type": "NAME", "value_mode": "full_value"},
            {"label": "住所", "mask_type": "PLACE", "value_mode": "full_value"},
            {"label": "TEL", "mask_type": "IDENT", "value_mode": "full_value"},
            {"label": "電話", "mask_type": "IDENT", "value_mode": "full_value"},
            {"label": "Mail", "mask_type": "IDENT", "value_mode": "full_value"},
            {"label": "メール", "mask_type": "IDENT", "value_mode": "full_value"},
        ]
    }


def _label_entries(label_config: dict[str, Any] | None) -> list[dict[str, Any]]:
    """profile_labels.yaml からラベル定義を安全に取り出します。"""
    cfg = label_config or _default_label_config()
    entries = cfg.get("labels", []) if isinstance(cfg, dict) else []
    result: list[dict[str, Any]] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        label = str(entry.get("label", "")).strip()
        if not label:
            continue
        result.append(
            {
                "label": label,
                "mask_type": str(entry.get("mask_type", "OTHER")).upper(),
                "value_mode": str(entry.get("value_mode", "full_value")),
                "skip_relation_only": bool(entry.get("skip_relation_only", False)),
            }
        )
    return result


def _is_relation_only(value: str) -> bool:
    """家族構成のように、関係語だけが並ぶ値ならマスク不要と判定します。"""
    parts = [p.strip(" 　、,，/（）()") for p in re.split(r"[、,，/・\s　]+", value) if p.strip(" 　、,，/（）()")]
    return bool(parts) and all(p in _RELATION_ONLY_WORDS for p in parts)


def _compile_label_re(label: str) -> re.Pattern:
    """1つのラベルに対する「行頭ラベル＋区切り＋値」パターンを作成します。"""
    # ラベルは行頭にあるものだけを扱います。
    # これにより、本文中の「父が」「母は」などをラベル扱いしないようにします。
    return re.compile(rf"(?m)^\s*{re.escape(label)}{_SEPARATOR}([^\r\n]+)")


def detect_label_value_entities(text: str, label_config: dict[str, Any] | None = None) -> list[Span]:
    """ラベル＋値の値側を強制マスク対象として返します。

    例:
        氏名：高橋雄二   → 値「高橋雄二」を MASK_NAME 対象
        家族構成：太郎（兄） → 値全体を MASK_OTHER 対象
        父　太郎         → 値「太郎」を MASK_NAME 対象
    """
    spans: list[Span] = []
    for entry in _label_entries(label_config):
        pattern = _compile_label_re(entry["label"])
        for m in pattern.finditer(text):
            raw_value = m.group(1)
            value = raw_value.strip()
            if not value:
                continue
            if entry["skip_relation_only"] and _is_relation_only(value):
                continue

            # 前後空白を除いた値部分の実開始位置を計算します。
            leading = len(raw_value) - len(raw_value.lstrip())
            start = m.start(1) + leading
            end = start + len(value)
            spans.append(
                Span(
                    start=start,
                    end=end,
                    text=value,
                    entity_type=entry["mask_type"],
                    source="label_value",
                    status="auto_confirmed",
                )
            )
    return spans
