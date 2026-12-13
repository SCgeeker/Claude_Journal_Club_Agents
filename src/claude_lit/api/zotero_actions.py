# -*- coding: utf-8 -*-
"""產生 Zotero Actions & Tags 的匯入檔（五個右鍵動作）

五個動作共用套件內的單一腳本模板 `resources/zotero_actions/action.js`，
差別只在注入的 CONFIG（JSON 字面值，路徑的跳脫由 json 處理）。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Dict, List, Optional

import yaml

from .errors import LitWorkflowError

PLACEHOLDER = "/*__CLAUDE_LIT_CONFIG__*/"
DEFAULT_OUT = Path("output") / "zotero-actions" / "claude-lit-actions.yml"
MENUS = ("item", "collection", "tools", "reader", "readerAnnotation")


@dataclass(frozen=True)
class ActionSpec:
    key: str          # 固定 key：重新匯入時覆蓋舊版
    name: str
    menu: str         # 選單標籤（空白會使動作不出現在選單）
    action: str       # slides / highlights / cards / notes-summary
    mode: str         # each：一次一篇；batch：多選一次處理；reader：閱讀器目前的 PDF；notes：選取的筆記
    show_in: str      # item / reader


ACTIONS: List[ActionSpec] = [
    ActionSpec("claude-lit-slides-note", "claude-lit 摘要筆記", "claude-lit：摘要筆記", "slides", "each", "item"),
    ActionSpec("claude-lit-highlights-note", "claude-lit 畫線候選", "claude-lit：畫線候選", "highlights", "each", "item"),
    ActionSpec("claude-lit-cards", "claude-lit 轉成卡片", "claude-lit：轉成卡片", "cards", "batch", "item"),
    ActionSpec("claude-lit-cards-reader", "claude-lit 轉成卡片（閱讀器）", "claude-lit：轉成卡片", "cards", "reader", "reader"),
    # key 沿用舊名（重新匯入時覆蓋舊的「筆記轉簡報檔」）
    ActionSpec("claude-lit-notes-slides", "claude-lit 筆記轉摘要", "claude-lit：筆記轉摘要", "notes-summary", "notes", "item"),
]


class ActionsError(LitWorkflowError):
    """產生匯入檔失敗"""


def script_template() -> str:
    path = resources.files("claude_lit") / "resources" / "zotero_actions" / "action.js"
    return path.read_text(encoding="utf-8")


def _native(path: str) -> str:
    """Windows 路徑一律用反斜線（Zotero 10 的 subprocess 只認反斜線的完整路徑）。"""
    if os.name == "nt" or (len(path) > 1 and path[1] == ":"):
        return path.replace("/", "\\")
    return path


def find_repo(start: Optional[Path] = None) -> Path:
    """專案位置：目前目錄或其上層中，含 claude-lit 的 pyproject.toml 者；否則取套件所在的專案。"""
    candidates = []
    here = (start or Path.cwd()).resolve()
    candidates += [here, *here.parents]
    pkg = Path(__file__).resolve()
    candidates += list(pkg.parents)
    for d in candidates:
        pp = d / "pyproject.toml"
        if pp.is_file() and "claude_lit" in pp.read_text(encoding="utf-8", errors="replace"):
            return d
    raise ActionsError("找不到 claude_lit_workflow 專案位置", hint="請在專案資料夾內執行 uv run zotero-lit actions")


def render_script(spec: ActionSpec, repo: str, uv: Optional[str], profile: Optional[str],
                  open_obsidian: bool) -> str:
    config = {
        "title": spec.menu,
        "action": spec.action,
        "mode": spec.mode,
        "repo": _native(repo),
        "uv": _native(uv) if uv else None,
        "profile": profile if spec.action == "cards" else None,
        "openObsidian": bool(open_obsidian) and spec.action == "cards",
    }
    tmpl = script_template()
    head, sep, rest = tmpl.partition(PLACEHOLDER)
    if not sep:
        raise ActionsError("腳本模板缺少 CONFIG 預留位置")
    # 取代預留位置後的預設物件（到第一個 "};" 為止）
    end = rest.index("};")
    literal = json.dumps(config, ensure_ascii=False, indent=2)
    return head + literal + ";" + rest[end + 2:]


DEFAULT_PROFILE = "staging"   # 轉成卡片預設輸出到專案 output/，由人把新卡複製到 vault


def build_actions(repo: str, uv: Optional[str] = None, profile: Optional[str] = DEFAULT_PROFILE,
                  open_obsidian: bool = False) -> Dict:
    actions = {}
    for spec in ACTIONS:
        actions[spec.key] = {
            "event": 0,
            "operation": 4,
            "data": render_script(spec, repo, uv, profile, open_obsidian),
            "shortcut": "",
            "enabled": True,
            "menu": spec.menu,
            "name": spec.name,
            "showInMenu": {m: m == spec.show_in for m in MENUS},
        }
    return {"type": "ActionsTagsBackup", "actions": actions}


class _Dumper(yaml.SafeDumper):
    pass


def _str(dumper, data):
    style = "|" if "\n" in data else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


_Dumper.add_representer(str, _str)


def render_yaml(payload: Dict) -> str:
    header = ("# claude-lit 右鍵動作：Zotero → Actions & Tags 設定 → Import 匯入本檔\n"
              "# 由 uv run zotero-lit actions 產生；專案搬家或更新後請重新產生再匯入（相同 key 會覆蓋）\n")
    return header + yaml.dump(payload, Dumper=_Dumper, allow_unicode=True, sort_keys=False, width=1 << 20)


def write_actions_file(out: Optional[Path] = None, uv: Optional[str] = None,
                       profile: Optional[str] = DEFAULT_PROFILE,
                       open_obsidian: bool = False, repo: Optional[Path] = None) -> Dict:
    from .vault_profiles import get_profile

    repo_path = (repo or find_repo()).resolve()
    out_path = Path(out) if out else repo_path / DEFAULT_OUT
    warnings = []
    if open_obsidian and get_profile(profile).staging:
        open_obsidian = False
        warnings.append(
            f"--open-obsidian 對 {profile} 無作用：卡片輸出在專案 output/，不在 vault，已忽略；"
            "要直接寫進 vault 並開啟主筆記，請加 --profile act（需設 PROGRAMVERSE_DIR、PROGRAMVERSE_VAULT）"
        )
    if uv and not Path(uv).exists():
        warnings.append(f"--uv 指定的檔案在這台電腦上不存在：{uv}")
    payload = build_actions(str(repo_path), uv=uv, profile=profile, open_obsidian=open_obsidian)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render_yaml(payload), encoding="utf-8", newline="\n")
    return {
        "output_file": str(out_path),
        "repo": _native(str(repo_path)),
        "uv": _native(uv) if uv else None,
        "actions": [a.key for a in ACTIONS],
        "profile": profile,
        "warnings": warnings,
    }
