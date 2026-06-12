"""
MaskBridge - 赤候補抽出モジュール

このモジュールは、固有名詞を厳密に判定するものではありません。
AIへ送る前に人間が確認すべき語句を、助詞の直前にある語句から軽量に拾います。
MeCab / GiNZA / SudachiPy などの形態素解析ライブラリは使いません。

主な方針:
- 「が・は・を・に・へ・で・と・から・まで・より」の直前語句を候補にします。
- 「の」は所有・修飾関係を作るため、右側が述語でない場合に左側だけを候補にします。
- 代名詞、一般名詞ホワイトリスト、明らかな述語表現は候補から除外します。
- 候補は自動マスクせず、赤表示して人間確認に回します。
"""
from __future__ import annotations

import re
from typing import Any

from .models import Span

# 既にマスク済みのIDは、候補抽出対象から除外します。
MASK_ID_RE = re.compile(r"(?<![A-Za-z0-9_])MASK_(?:PLACE|NAME|IDENT|OTHER)_\d{4}(?![A-Za-z0-9_])")

# 通常候補を作る助詞。「の」は別ルールで扱います。
CASE_PARTICLE_RE = re.compile(r"(が|は|を|に|へ|で|と|から|まで|より)")
NO_PARTICLE_RE = re.compile(r"の")

# 候補の前後から取り除く記号類。
TRIM_CHARS = " \t\r\n　「」『』（）()[]【】,，.．、。:：;；!！?？"

# 軽量ルールで落とす述語・動詞系の語尾。
# ここは「正確な活用解析」ではなく、赤候補のノイズを減らすための安全弁です。
VERB_TAILS = [
    "している", "していた", "しています", "してます", "してました", "してたん", "してた", "して",
    "したい", "した", "する", "される", "された",
    "できます", "できる", "なります", "なった", "なる",
    "あります", "ある", "います", "いる", "いた",
    "でした", "です", "ます", "ました", "ください",
    "思います", "思ったん", "思った", "思うた", "思うて",
    "言いました", "言っていた", "言ってました", "言ってた", "言うてました", "言うてま", "言うてた", "言うて",
    "歩いてました", "歩いてた", "見てました", "見てた", "済ませた",
]


# 「場合は」「場合に」などの条件表現で、直前が述語なら候補化しません。
# 動詞ごとの辞書にせず、「った」「っている」などの語尾パターンで軽量判定します。
PREDICATE_SUFFIXES = [
    "なければならなかった", "なければならない",
    "っていました", "っている", "っていた", "ってます", "ってました", "ってる", "ってた", "った",
    "していました", "している", "していた", "しています", "してます", "してました", "してる", "してた",
    "したい", "した", "する",
    "ていました", "ている", "ていた", "ています", "てます", "てました", "てる", "てた",
    "できなかった", "できない", "できました", "できる", "できた",
    "必要がありました", "必要があった", "必要がある",
    "なかった",
]

# 条件・場合分けを表す語。これらの直後の「は」「に」は単独助詞より優先して扱います。
# 例: 「マスキングしたい場合は」では、「マスキングしたい」を述語として除外します。
CONDITION_BOUNDARY_NOUNS = ["場合", "とき", "時", "際", "ケース", "以外"]

# 単独で出ても候補にしない機能語・話し言葉のつなぎ。
FUNCTION_WORDS = {
    "そうそう", "そのとき", "その時", "とき", "時", "方", "ほう", "辺り", "あたり",
    "ため", "ので", "けど", "ですが", "なんせ", "ふと",
}

# 「ので」「のに」のような接続表現は所有・修飾の「の」として扱いません。
NO_SKIP_NEXT = {"で", "に", "は", "が", "を", "も", "か"}

# 単独行の漢字氏名候補は、文字数を config/masking_rules.yaml で調整します。
# ここではデフォルト値だけを持ち、実際の正規表現は実行時に組み立てます。
_DEFAULT_STANDALONE_NAME_MIN = 2
_DEFAULT_STANDALONE_NAME_MAX = 8


def _as_set(data: Any, key: str) -> set[str]:
    """YAML設定のリスト項目を、前後空白を除去したsetとして読み取ります。"""
    values = data.get(key, []) if isinstance(data, dict) else []
    return {str(v).strip() for v in values if str(v).strip()}


def _label_set(label_config: dict[str, Any] | None) -> set[str]:
    """profile_labels.yaml に登録されたラベル名をsetとして返します。"""
    if not isinstance(label_config, dict):
        return set()
    result: set[str] = set()
    for entry in label_config.get("labels", []) or []:
        if isinstance(entry, dict):
            label = str(entry.get("label", "")).strip()
            if label:
                result.add(label)
    return result


def _is_demonstrative_general_noun(text: str, cfg: dict[str, Any]) -> bool:
    """「この人」「その場所」「あの件」のような指示語＋一般名詞を除外します。"""
    prefixes = list(_as_set(cfg, "demonstrative_prefixes"))
    nouns = list(_as_set(cfg, "demonstrative_general_nouns"))
    return any(text == f"{p}{n}" for p in prefixes for n in nouns)


def _strip_candidate(text: str) -> str:
    """候補文字列の前後記号を落とし、明らかな述語語尾を削ります。"""
    s = text.strip(TRIM_CHARS)
    changed = True
    while changed:
        changed = False
        # 「ました」と「した」のような包含関係があるため、長い語尾から削ります。
        for tail in sorted(VERB_TAILS, key=len, reverse=True):
            if s.endswith(tail) and len(s) > len(tail):
                s = s[: -len(tail)].strip(TRIM_CHARS)
                changed = True
    return s.strip(TRIM_CHARS)


def _find_left_boundary(text: str, particle_start: int, stop_particles: str = "がはをにへでと") -> int:
    """助詞の直前から左へ戻り、候補開始位置を軽量に推定します。"""
    left = particle_start
    stop_chars = "、。,.．\n\r\t 　「」『』（）()[]【】"
    while left > 0 and text[left - 1] not in stop_chars:
        # 直前に別の助詞があれば、その右側から候補を開始します。
        if text[left - 1] in stop_particles:
            break
        left -= 1
    return left


def _phrase_before_particle(text: str, particle_start: int) -> tuple[str, int, int]:
    """通常助詞の直前語句を候補として取り出します。"""
    left = _find_left_boundary(text, particle_start, stop_particles="がはをにへでとの")
    raw = text[left:particle_start]
    candidate = _strip_candidate(raw)
    if not candidate:
        return "", particle_start, particle_start
    rel = raw.rfind(candidate)
    start = left + (rel if rel >= 0 else 0)
    return candidate, start, start + len(candidate)


def _left_phrase_before_no(text: str, no_start: int) -> tuple[str, int, int]:
    """所有・修飾の「の」の左側だけを候補として取り出します。"""
    left = _find_left_boundary(text, no_start, stop_particles="がはをにへでとの")
    raw = text[left:no_start]
    candidate = _strip_candidate(raw)
    if not candidate:
        return "", no_start, no_start
    rel = raw.rfind(candidate)
    start = left + (rel if rel >= 0 else 0)
    return candidate, start, start + len(candidate)


def _right_side_after_no_looks_nominal(text: str, no_end: int) -> bool:
    """「の」の右側が名詞的に続いているかを軽量判定します。"""
    if no_end >= len(text):
        return False
    nxt = text[no_end]
    if nxt in NO_SKIP_NEXT:
        return False
    if nxt in TRIM_CHARS:
        return False
    # 右側がひらがなだけでも「お茶」「もの」など名詞の可能性があるため、ここでは広めに許可します。
    return bool(re.match(r"[一-龥ぁ-んァ-ヶA-Za-z0-9〇○]", nxt))






def _ends_with_predicate_expression(text: str) -> bool:
    """語句の末尾が述語表現らしいかを軽量判定します。

    「行った場合は」「入力する場合に」のような表現を候補化しないための判定です。
    「だった」は固有名詞に続く可能性があるため、ここでは除外語尾に含めません。
    """
    s = text.strip(TRIM_CHARS)
    if not s:
        return False
    for suffix in sorted(PREDICATE_SUFFIXES, key=len, reverse=True):
        if s.endswith(suffix):
            return True
    return False


def _is_condition_boundary_particle(text: str, match: re.Match) -> bool:
    """「場合は」「場合に」など、条件表現に続く助詞かを判定します。

    直前が述語表現の場合は、候補抽出用の助詞として使わず、
    条件表現そのものは本文に残します。
    """
    particle = match.group(1)
    if particle not in {"は", "に"}:
        return False
    left_text = text[:match.start()]
    for noun in CONDITION_BOUNDARY_NOUNS:
        if left_text.endswith(noun):
            before = left_text[: -len(noun)]
            return _ends_with_predicate_expression(before)
    return False

def _is_false_particle_match(text: str, match: re.Match) -> bool:
    """助詞に見えるが、実際には述語・接続表現の一部であるものを除外します。"""
    # 「〜したい場合は」「〜行っている場合に」などは、
    # 「は」「に」を候補抽出用助詞として扱わないようにします。
    if _is_condition_boundary_particle(text, match):
        return True

    particle = match.group(1)
    start = match.start()
    end = match.end()
    prev = text[start - 1] if start > 0 else ""
    nxt = text[end] if end < len(text) else ""

    # 「です」「でした」「でしょう」などの「で」は格助詞として扱いません。
    if particle == "で" and nxt in {"す", "し", "せ"}:
        return True
    # 「のに」の「に」は、候補抽出の助詞として扱いません。
    if particle == "に" and prev == "の":
        return True
    # 「では」の「は」は、単独の係助詞として扱うと述語表現を拾いやすいため除外します。
    if particle == "は" and prev == "で":
        return True
    # 「または」「又は」「もしくは」「あるいは」の中の「は」は候補抽出に使いません。
    left = text[max(0, start - 4):start]
    if particle == "は" and (left.endswith("また") or left.endswith("又") or left.endswith("もしく") or left.endswith("あるい")):
        return True
    return False

def _looks_like_candidate(text: str, cfg: dict[str, Any], label_words: set[str] | None = None) -> bool:
    """赤候補として表示すべき語句かどうかを判定します。"""
    if not text or len(text) < 2:
        return False
    if MASK_ID_RE.search(text):
        return False

    label_words = label_words or set()
    pronouns = _as_set(cfg, "pronouns")
    whitelist = _as_set(cfg, "general_nouns")

    # ラベルとして定義済みの語は、「連絡先は」のように助詞が続いても候補にしません。
    if text in label_words:
        return False

    if text in pronouns or text in FUNCTION_WORDS:
        return False
    if text in VERB_TAILS:
        return False
    if _is_demonstrative_general_noun(text, cfg):
        return False
    if text in whitelist:
        return False

    # 「社長の車」の「社長」のように、単独一般語として許可されたものは候補にしません。
    if text.endswith("や") and text[:-1] in whitelist:
        return False
    if text.endswith("の方") and text[:-2] in whitelist:
        return False

    # ひらがなだけの短い表現や数字だけの表現は候補にしません。
    if re.fullmatch(r"[ぁ-んー]+", text):
        return False
    if re.fullmatch(r"[0-9０-９\-ー]+", text):
        return False
    if re.fullmatch(r"[A-Za-z0-9._\-]+", text):
        return False

    # 「文章自体」のように、一般語＋一般的な接尾表現だけの語は候補にしません。
    if text.endswith("自体") and text[:-2] in whitelist:
        return False

    # 「変更せず」「使用せず」のような述語由来の表現は候補にしません。
    if text.endswith("せず"):
        return False

    # 一般語が末尾に付くだけの短い語はノイズになりやすいため除外します。
    if any(text == w or text.endswith(w) for w in whitelist) and len(text) <= 6:
        return False

    return bool(re.search(r"[一-龥ァ-ヶA-Za-z0-9〇○]", text))


def _span_overlaps(span: tuple[int, int], occupied_ranges: list[tuple[int, int]]) -> bool:
    """候補範囲が、既に強制マスク済みの範囲と重なるかを判定します。"""
    return any(not (span[1] <= a or b <= span[0]) for a, b in occupied_ranges)


def detect_proper_noun_candidates(
    text: str,
    occupied_ranges: list[tuple[int, int]] | None = None,
    whitelist_config: dict[str, Any] | None = None,
    masking_rules: dict[str, Any] | None = None,
    label_config: dict[str, Any] | None = None,
) -> list[Span]:
    """助詞直前ルールにより、赤表示すべき未確定候補を抽出します。"""
    occupied_ranges = occupied_ranges or []
    whitelist_config = whitelist_config or {}
    masking_rules = masking_rules or {}
    label_words = _label_set(label_config)
    spans: list[Span] = []

    # 1. 通常助詞の直前候補を拾います。
    for m in CASE_PARTICLE_RE.finditer(text):
        if _is_false_particle_match(text, m):
            continue
        particle = m.group(1)
        candidate, start, end = _phrase_before_particle(text, m.start())
        if not candidate or not _looks_like_candidate(candidate, whitelist_config, label_words):
            continue
        if _span_overlaps((start, end), occupied_ranges):
            continue
        # 「が・は」は内部的には重点候補ですが、UI表示では通常候補と同じにします。
        status = "candidate_priority" if particle in {"が", "は"} else "candidate"
        spans.append(Span(start=start, end=end, text=candidate, entity_type="OTHER", source="proper_noun", status=status))

    # 2. 「の」の左側候補を拾います。右側は候補にせず、左だけを確認対象にします。
    for m in NO_PARTICLE_RE.finditer(text):
        if not _right_side_after_no_looks_nominal(text, m.end()):
            continue
        candidate, start, end = _left_phrase_before_no(text, m.start())
        if not candidate or not _looks_like_candidate(candidate, whitelist_config, label_words):
            continue
        if _span_overlaps((start, end), occupied_ranges):
            continue
        spans.append(Span(start=start, end=end, text=candidate, entity_type="OTHER", source="proper_noun", status="candidate"))

    # 3. 単独行の漢字氏名候補を拾います。
    #    例: プロフィールや報告書の先頭に「高橋雄二」だけが書かれているケース。
    standalone_cfg = masking_rules.get("standalone_name_candidate", {}) if isinstance(masking_rules, dict) else {}
    if standalone_cfg.get("enabled", True):
        min_chars = int(standalone_cfg.get("min_chars", _DEFAULT_STANDALONE_NAME_MIN))
        max_chars = int(standalone_cfg.get("max_chars", _DEFAULT_STANDALONE_NAME_MAX))
        if min_chars < 1:
            min_chars = _DEFAULT_STANDALONE_NAME_MIN
        if max_chars < min_chars:
            max_chars = max(min_chars, _DEFAULT_STANDALONE_NAME_MAX)
        standalone_re = re.compile(rf"(?m)^\s*([一-龥]{{{min_chars},{max_chars}}})\s*$")
        for m in standalone_re.finditer(text):
            candidate = m.group(1)
            start, end = m.start(1), m.end(1)
            if not _looks_like_candidate(candidate, whitelist_config, label_words):
                continue
            if _span_overlaps((start, end), occupied_ranges):
                continue
            spans.append(Span(start=start, end=end, text=candidate, entity_type="OTHER", source="proper_noun", status="candidate"))

    # 重複や入れ子候補は、左から見て最初の広い候補を優先します。
    ordered = sorted(spans, key=lambda s: (s.start, -(s.end - s.start)))
    chosen: list[Span] = []
    for span in ordered:
        if not any(span.overlaps(c) for c in chosen):
            chosen.append(span)
    return chosen
