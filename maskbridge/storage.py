"""
MaskBridge - セッション保存補助モジュール

config/storage_policy.yaml の設定に従い、マスク済み本文・対応表・操作ログを
読み書きします。対応表は復号に必要な重要情報なので、本番オンプレ運用では
保存場所・アクセス権限・保存期間に注意してください。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import MappingItem
from .session import session_dir


def _file_policy(policy: dict[str, Any], key: str) -> tuple[bool, str]:
    """指定された保存キーの有効フラグとファイル名を返します。"""
    files = policy.get("storage", {}).get("files", {})
    cfg = files.get(key, {})
    return bool(cfg.get("enabled", False)), str(cfg.get("filename", f"{key}.txt"))


def get_base_dir(policy: dict[str, Any]) -> str:
    """セッションデータの保存先ディレクトリを返します。"""
    return str(policy.get("storage", {}).get("base_dir", "data/sessions"))


def write_text_if_enabled(policy: dict[str, Any], session_id: str, key: str, content: str) -> None:
    """保存ポリシーで有効な場合だけ、テキストファイルを書き込みます。"""
    enabled, filename = _file_policy(policy, key)
    if not enabled:
        return
    path = session_dir(get_base_dir(policy), session_id) / filename
    path.write_text(content, encoding="utf-8")


def write_mapping_if_enabled(policy: dict[str, Any], session_id: str, items: list[MappingItem]) -> None:
    """保存ポリシーで有効な場合だけ、対応表を書き込みます。"""
    enabled, filename = _file_policy(policy, "mapping")
    if not enabled:
        return
    path = session_dir(get_base_dir(policy), session_id) / filename
    data = {"session_id": session_id, "items": [i.to_dict() for i in items]}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def read_mapping(policy: dict[str, Any], session_id: str) -> list[MappingItem]:
    """セッションの対応表を読み込みます。存在しない場合は空リストを返します。"""
    _enabled, filename = _file_policy(policy, "mapping")
    path = session_dir(get_base_dir(policy), session_id) / filename
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [MappingItem(**item) for item in data.get("items", [])]


def read_text(policy: dict[str, Any], session_id: str, key: str) -> str:
    """セッションのテキストファイルを読み込みます。存在しない場合は空文字を返します。"""
    _enabled, filename = _file_policy(policy, key)
    path = session_dir(get_base_dir(policy), session_id) / filename
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def _undo_path(policy: dict[str, Any], session_id: str) -> Path:
    """直前手動操作の取消し用スナップショット保存先を返します。"""
    return session_dir(get_base_dir(policy), session_id) / "undo_manual.json"

def write_manual_undo_snapshot(policy: dict[str, Any], session_id: str, masked_text: str, items: list[MappingItem]) -> None:
    """手動マスク直前の状態を1回分だけ保存します。

    Undoは直前の手動操作1回分だけを対象にします。
    自動マスク全体を戻す用途ではありません。
    """
    data = {
        "masked_text": masked_text,
        "items": [i.to_dict() for i in items],
    }
    _undo_path(policy, session_id).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

def read_manual_undo_snapshot(policy: dict[str, Any], session_id: str) -> tuple[str, list[MappingItem]] | None:
    """直前手動操作の取消し用スナップショットを読み込みます。"""
    path = _undo_path(policy, session_id)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return str(data.get("masked_text", "")), [MappingItem(**item) for item in data.get("items", [])]

def clear_manual_undo_snapshot(policy: dict[str, Any], session_id: str) -> None:
    """Undo実行後にスナップショットを削除し、連続Undoを防ぎます。"""
    path = _undo_path(policy, session_id)
    if path.exists():
        path.unlink()
