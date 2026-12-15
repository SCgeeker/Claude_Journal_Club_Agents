# -*- coding: utf-8 -*-
"""vault 輸出 profile：決定 Zotero 卡片落在 vault 的哪裡、用什麼模板。

設定檔 `config/vault_profiles.yaml`（cwd 覆蓋 > 套件內建）。`default` 為舊行為，
不需設定：卡片與 `{citekey}-index.md` 同層，輸出到 `--out` 或 `output/zotero_cards/{citekey}/`。
"""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from claude_lit.api.errors import ConfigError
from claude_lit.resource_loader import resolve_resource

PROFILES_FILE = "config/vault_profiles.yaml"
DEFAULT_PROFILE = "default"

_VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")


@dataclass
class VaultProfile:
    name: str
    base_dir: Optional[str] = None
    vault: Optional[str] = None
    vault_root: Optional[str] = None
    main_note: str = "{citekey}/{citekey}.md"
    cards_dir: str = "{citekey}/cards"
    main_template: str = "templates/markdown/zotero_act_main.jinja2"
    card_template: str = "templates/markdown/zotero_act_card.jinja2"
    cards_block_template: str = "templates/markdown/zotero_act_cards_block.jinja2"
    main_frontmatter: Dict[str, Any] = field(default_factory=dict)
    staging: bool = False     # 輸出到暫存區（如專案 output/），由人複製到 vault
    # 畫線顏色規則（--colors 指定時以 --colors 為準）：
    card_colors: Optional[List[str]] = None              # 這些顏色成卡；None = 全部
    comment_colors: List[str] = field(default_factory=list)  # 這些顏色要有 Zotero 筆記才成卡
    color_types: Dict[str, str] = field(default_factory=dict)  # 顏色 → 卡片 type（claim、finding…）

    @property
    def is_default(self) -> bool:
        return self.name == DEFAULT_PROFILE


def expand_vars(value: str, *, required: bool = True) -> str:
    """展開 `${VAR}`（未設定即報錯）與 `${VAR:-預設}`（未設定用預設）。"""

    def sub(m):
        name, default = m.group(1), m.group(2)
        val = os.getenv(name)
        if val:
            return val
        if default is not None:
            return default
        if not required:
            return ""
        raise ConfigError(
            f"環境變數 {name} 未設定（vault profile 路徑需要它）",
            hint=f"在 .env 加上 {name}=你的路徑，或用 --out 直接指定輸出目錄",
        )

    return _VAR.sub(sub, value)


def load_profiles() -> Dict[str, Dict[str, Any]]:
    try:
        path = resolve_resource(PROFILES_FILE)
    except FileNotFoundError:
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data.get("profiles") or {}


def available_profiles() -> List[str]:
    return [DEFAULT_PROFILE] + [n for n in load_profiles() if n != DEFAULT_PROFILE]


def get_profile(name: Optional[str]) -> VaultProfile:
    name = (name or DEFAULT_PROFILE).strip()
    if name == DEFAULT_PROFILE:
        return VaultProfile(name=DEFAULT_PROFILE)
    profiles = load_profiles()
    if name not in profiles:
        raise ConfigError(
            f"找不到 vault profile「{name}」",
            hint="可用的 profile：" + "、".join(available_profiles()),
        )
    raw = dict(profiles[name] or {})
    known = set(VaultProfile.__dataclass_fields__) - {"name"}
    unknown = set(raw) - known
    if unknown:
        raise ConfigError(
            f"vault profile「{name}」有無法辨識的欄位：{'、'.join(sorted(unknown))}",
            hint=f"可用欄位：{'、'.join(sorted(known))}",
        )
    return VaultProfile(name=name, **raw)


def resolve_base(profile: VaultProfile, output_dir: Optional[Path]) -> Path:
    """`--out` 優先；否則用 profile 的 base_dir（展開環境變數）。"""
    if output_dir:
        return Path(output_dir)
    if not profile.base_dir:
        raise ConfigError(
            f"vault profile「{profile.name}」沒有設定 base_dir",
            hint="在 config/vault_profiles.yaml 設定 base_dir，或用 --out 指定輸出目錄",
        )
    return Path(expand_vars(profile.base_dir))


def vault_name(profile: VaultProfile) -> Optional[str]:
    if not profile.vault:
        return None
    return expand_vars(profile.vault, required=False) or None


def vault_root(profile: VaultProfile) -> Optional[str]:
    if not profile.vault_root:
        return None
    return expand_vars(profile.vault_root, required=False) or None
