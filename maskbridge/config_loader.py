"""
MaskBridge - 設定読み込みモジュール

configフォルダ配下のYAML設定を読み込みます。
非エンジニアでもホワイトリストや保存ポリシーを調整できるよう、
コードではなく設定ファイルで動作を変えられる構成にしています。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / "config"


def load_yaml(path: str | Path, default: Any = None) -> Any:
    """Load YAML safely and return default when the file does not exist."""
    p = Path(path)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        return default
    with p.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data if data is not None else default


def load_config() -> dict[str, Any]:
    """Load all MaskBridge configuration files as one dictionary."""
    return {
        "entity_types": load_yaml(CONFIG_DIR / "entity_types.yaml", {}),
        "regex_patterns": load_yaml(CONFIG_DIR / "regex_patterns.yaml", {}),
        "masking_rules": load_yaml(CONFIG_DIR / "masking_rules.yaml", {}),
        "storage_policy": load_yaml(CONFIG_DIR / "storage_policy.yaml", {}),
        "sample_dictionary": load_yaml(CONFIG_DIR / "sample_dictionary.yaml", {}),
        "general_nouns_whitelist": load_yaml(CONFIG_DIR / "general_nouns_whitelist.yaml", {}),
        "health_terms": load_yaml(CONFIG_DIR / "health_terms.yaml", {}),
        "profile_labels": load_yaml(CONFIG_DIR / "profile_labels.yaml", {}),
    }
