"""
MaskBridge - LLM prompt builder

This module creates a prompt that instructs the LLM to preserve mask IDs exactly.
The mapping table is not included in the prompt.
"""
from __future__ import annotations

from .models import MappingItem


def build_prompt(masked_text: str, items: list[MappingItem], user_instruction: str = "以下の文章を業務向けに要約してください。") -> str:
    """Build a prompt for external or internal LLM use."""
    ids = ", ".join(i.mask_id for i in items)
    return f"""{user_instruction}

重要な指示:
- 文中の MASK_PLACE_0001、MASK_NAME_0001、MASK_IDENT_0001、MASK_OTHER_0001 のような識別子は絶対に変更・削除・言い換えしないでください。
- 識別子の意味や種別を過度に推測しないでください。
- 元文にない固有名詞・電話番号・住所・属性情報を追加しないでください。
- 文章を整える場合も、識別子同士の関係を維持してください。

使用されている識別子:
{ids}

対象文:
{masked_text}
""".strip()
