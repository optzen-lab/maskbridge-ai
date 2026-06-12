"""
MaskBridge - レビューHTML生成モジュール

このモジュールは、画面確認用のHTMLを生成します。
- 青表示: 既にマスク済みのID
- 赤表示: まだマスクされていない確認候補

候補の重要度は内部情報として保持しますが、利用者が迷わないように表示差は付けません。
"""
from __future__ import annotations

import html
import re

from .config_loader import load_config
from .health_candidate_detector import detect_health_candidates
from .models import MappingItem, Span
from .proper_noun_detector import detect_proper_noun_candidates

MASK_ID_RE = re.compile(r"(?<![A-Za-z0-9_])(MASK_(?:PLACE|NAME|IDENT|OTHER)_\d{4})(?![A-Za-z0-9_])")


def _mask_id_title(mask_id: str) -> str:
    """マスクIDの種別を画面表示用の説明に変換します。"""
    if mask_id.startswith("MASK_PLACE"):
        return "置換済み: 場所・住所"
    if mask_id.startswith("MASK_NAME"):
        return "置換済み: 個人名"
    if mask_id.startswith("MASK_IDENT"):
        return "置換済み: 識別情報"
    return "置換済み: その他"


def _blue_mask_sub(match: re.Match) -> str:
    """マスク済みIDを青表示用のspanで囲みます。"""
    mask_id = match.group(1)
    return f'<span class="masked" title="{html.escape(_mask_id_title(mask_id))}">{html.escape(mask_id)}</span>'


def _choose_non_overlapping_candidates(candidates: list[Span]) -> list[Span]:
    """重複候補を整理し、長い候補を優先して返します。"""
    chosen: list[Span] = []
    for c in sorted(candidates, key=lambda s: (s.start, -(s.end - s.start))):
        if not any(c.overlaps(x) for x in chosen):
            chosen.append(c)
    return sorted(chosen, key=lambda s: s.start)


def _wrap_candidates_avoid_overlap(text: str, candidates: list[Span]) -> str:
    """候補範囲が重ならないように、赤表示用のspanを付与します。"""
    chosen = _choose_non_overlapping_candidates(candidates)

    parts: list[str] = []
    last = 0
    for c in sorted(chosen, key=lambda s: s.start):
        before = html.escape(text[last:c.start])
        before = MASK_ID_RE.sub(_blue_mask_sub, before)
        parts.append(before)
        # 重点候補も通常候補と同じ見た目にします。
        css_class = "candidate"
        parts.append(
            f'<span class="{css_class}" data-text="{html.escape(c.text, quote=True)}" '
            f'data-type="OTHER" title="未置換候補。ダブルクリックでその他としてマスク">'
            f'{html.escape(c.text)}</span>'
        )
        last = c.end
    tail = html.escape(text[last:])
    tail = MASK_ID_RE.sub(_blue_mask_sub, tail)
    parts.append(tail)
    return "".join(parts)


def render_review_html(masked_text: str) -> tuple[str, list[dict]]:
    """レビュー用HTMLと候補メタデータを返します。"""
    cfg = load_config()
    candidates = detect_proper_noun_candidates(
        masked_text,
        whitelist_config=cfg.get("general_nouns_whitelist", {}),
        masking_rules=cfg.get("masking_rules", {}),
        label_config=cfg.get("profile_labels", {}),
    )
    # 健康・医療関連語は、強制マスクではなく注意候補として追加します。
    candidates.extend(detect_health_candidates(masked_text, cfg.get("health_terms", {})))
    chosen = _choose_non_overlapping_candidates(candidates)
    html_text = _wrap_candidates_avoid_overlap(masked_text, chosen)
    return html_text, [
        {"text": c.text, "entity_type": "OTHER", "start": c.start, "end": c.end, "status": c.status} for c in chosen
    ]


def mapping_table(items: list[MappingItem]) -> list[dict]:
    """対応表を画面表示しやすい辞書リストに変換します。"""
    return [item.to_dict() for item in items]
