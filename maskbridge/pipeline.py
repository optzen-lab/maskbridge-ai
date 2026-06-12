"""
MaskBridge - マスキング処理パイプライン

このモジュールは、初期マスク、レビューHTML生成、手動マスクを統括します。
確度の高い情報は強制マスクし、判断が必要な語句は赤候補として人間確認に回します。
"""
from __future__ import annotations

from typing import Any

from .address_detector import detect_address_like_entities
from .audit_log import append_event
from .config_loader import load_config
from .date_detector import detect_date_entities
from .dictionary_detector import detect_dictionary_entities
from .honorific_person_detector import detect_honorific_persons
from .label_value_detector import detect_label_value_entities
from .identifier_detector import detect_identifier_entities
from .organization_detector import detect_organization_entities
from .regex_detector import detect_regex_entities
from .renderer import mapping_table, render_review_html
from .replacer import apply_replacements, manual_replace
from .session import new_session_id
from .storage import (
    clear_manual_undo_snapshot,
    read_manual_undo_snapshot,
    read_mapping,
    read_text,
    write_manual_undo_snapshot,
    write_mapping_if_enabled,
    write_text_if_enabled,
)


def _occupied_ranges_from_spans(spans) -> list[tuple[int, int]]:
    """既に強制マスク済みの範囲を start/end タプルで返します。"""
    return [(s.start, s.end) for s in spans]


def run_initial_mask(text: str, dictionary: dict[str, list[str]] | None = None) -> dict[str, Any]:
    """初期強制マスクを実行し、レビューHTMLを生成します。"""
    cfg = load_config()
    policy = cfg["storage_policy"]
    rules = cfg["masking_rules"]
    regex_patterns = cfg["regex_patterns"]
    dictionary = dictionary or cfg["sample_dictionary"]
    honorifics = rules.get("honorifics", [])
    address_cfg = rules.get("address", {}) or {}
    ident_cfg = rules.get("identifier", {}) or {}

    session_id = new_session_id()
    append_event(policy, session_id, "session_created")

    spans = []

    # 1. 日付は一部だけ残ると危険なため、識別情報として先に強制マスクします。
    spans.extend(detect_date_entities(text))

    # 2. ラベル＋値形式の値側を強制マスクします。
    #    ラベル定義は config/profile_labels.yaml で運用側が調整できます。
    spans.extend(detect_label_value_entities(text, cfg.get("profile_labels", {})))

    # 3. 学校名・会社名などの所属・関係先情報を強制マスクします。
    spans.extend(detect_organization_entities(text))

    # 4. 正規表現で明確に分かる識別情報を強制マスクします。
    if rules.get("auto_replace_regex_entities", True):
        spans.extend(detect_regex_entities(text, regex_patterns))

    # 5. 音声文字起こしで崩れた電話番号・メール風表現も強制マスクします。
    spans.extend(
        detect_identifier_entities(
            text,
            min_digits=int(ident_cfg.get("min_digits", 3)),
            min_alpha_run=int(ident_cfg.get("min_alpha_run", 3)),
            spoken_number_min_tokens=int(ident_cfg.get("spoken_number_min_tokens", 3)),
        )
    )

    # 6. 住所・地名断片は再識別リスクが高いため強制マスクします。
    if rules.get("auto_replace_address_entities", True):
        spans.extend(
            detect_address_like_entities(
                text,
                max_tail_chars=int(address_cfg.get("max_tail_chars", 50)),
                digit_scan_chars=int(address_cfg.get("digit_scan_chars", 50)),
            )
        )

    # 7. 敬称付き人物名は、辞書ではなく表面パターンで強制マスクします。
    if rules.get("auto_replace_honorific_persons", True):
        spans.extend(detect_honorific_persons(text, honorifics))

    # 8. サイト固有辞書。標準では無効です。
    if rules.get("auto_replace_dictionary_entities", False):
        spans.extend(detect_dictionary_entities(text, dictionary, honorifics))

    masked_text, items = apply_replacements(text, spans)
    review_html, candidates = render_review_html(masked_text)

    write_text_if_enabled(policy, session_id, "original_input", text)
    write_text_if_enabled(policy, session_id, "masked_input", masked_text)
    write_mapping_if_enabled(policy, session_id, items)
    append_event(policy, session_id, "initial_mask_completed", auto_items=len(items), candidates=len(candidates))

    return {
        "session_id": session_id,
        "masked_text": masked_text,
        "review_html": review_html,
        "candidates": candidates,
        "mapping": mapping_table(items),
    }


def apply_manual_mask(session_id: str, selected_text: str) -> dict[str, Any]:
    """ユーザーが確定した手動マスクを OTHER として適用し、レビュー表示を更新します。"""
    cfg = load_config()
    policy = cfg["storage_policy"]
    items = read_mapping(policy, session_id)
    masked_text = read_text(policy, session_id, "masked_input")
    # Undoは直前1回分だけに限定するため、手動置換の直前状態を上書き保存します。
    before_text = masked_text
    before_items = list(items)
    new_text, item, ok = manual_replace(masked_text, selected_text, items)
    if ok:
        write_manual_undo_snapshot(policy, session_id, before_text, before_items)
        write_text_if_enabled(policy, session_id, "masked_input", new_text)
        write_mapping_if_enabled(policy, session_id, items)
        append_event(policy, session_id, "manual_selection_masked", mask_id=item.mask_id if item else None, entity_type="OTHER")
    review_html, candidates = render_review_html(new_text)
    return {
        "ok": ok,
        "session_id": session_id,
        "masked_text": new_text,
        "review_html": review_html,
        "candidates": candidates,
        "mapping": mapping_table(items),
    }


def undo_last_manual_mask(session_id: str) -> dict[str, Any]:
    """直前の手動マスク1回分を取り消し、レビュー表示を更新します。"""
    cfg = load_config()
    policy = cfg["storage_policy"]
    snapshot = read_manual_undo_snapshot(policy, session_id)
    if snapshot is None:
        return {"ok": False, "error": "取り消せる手動操作がありません。"}

    masked_text, items = snapshot
    write_text_if_enabled(policy, session_id, "masked_input", masked_text)
    write_mapping_if_enabled(policy, session_id, items)
    clear_manual_undo_snapshot(policy, session_id)
    append_event(policy, session_id, "manual_mask_undone")

    review_html, candidates = render_review_html(masked_text)
    return {
        "ok": True,
        "session_id": session_id,
        "masked_text": masked_text,
        "review_html": review_html,
        "candidates": candidates,
        "mapping": mapping_table(items),
    }
