# -*- coding: utf-8 -*-
"""vault 輸出 profile（spec: zotero-integration — vault 輸出 profile、主筆記合併、act 卡片格式）"""

from pathlib import Path

import pytest
import yaml

import claude_lit.api.zotero as zmod
from claude_lit.api.errors import ConfigError
from claude_lit.api.models import ZoteroCardsRequest
from claude_lit.api.vault_profiles import available_profiles, expand_vars, get_profile

from .test_zotero import ANNS, _no_zotero_env, client, session  # noqa: F401  (fixtures)

KEY = "barsalou1999perceptual"
ANN_TEXT = "A perceptual theory of knowledge can implement a fully functional conceptual system."


def _fm(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8").split("---")[1])


def _act(client, base, **kw):
    return zmod.generate_zotero_cards(
        ZoteroCardsRequest(zotero_item="ABCD1234", output_dir=base, profile="act", **kw), client=client
    )


class TestProfileLoading:
    def test_builtin_profiles(self):
        assert {"default", "act", "ideaverse"} <= set(available_profiles())

    def test_unknown_profile_lists_available(self):
        with pytest.raises(ConfigError) as e:
            get_profile("nope")
        assert "act" in e.value.hint

    def test_env_var_required(self, monkeypatch):
        monkeypatch.delenv("PROGRAMVERSE_DIR", raising=False)
        with pytest.raises(ConfigError) as e:
            expand_vars("${PROGRAMVERSE_DIR}/ACT")
        assert "PROGRAMVERSE_DIR" in str(e.value)

    def test_env_var_default(self, monkeypatch):
        monkeypatch.delenv("X_VAULT", raising=False)
        assert expand_vars("${X_VAULT:-}") == ""
        monkeypatch.setenv("X_VAULT", "PV")
        assert expand_vars("${X_VAULT:-}") == "PV"

    def test_base_dir_from_env(self, client, tmp_path, monkeypatch):
        monkeypatch.setenv("PROGRAMVERSE_DIR", str(tmp_path))
        res = zmod.generate_zotero_cards(
            ZoteroCardsRequest(zotero_item="ABCD1234", profile="act"), client=client
        )
        assert Path(res.index_file) == (tmp_path / "ACT" / "0️⃣Annotation" / KEY / f"{KEY}.md").resolve()

    def test_missing_env_without_out_raises(self, client, monkeypatch):
        monkeypatch.delenv("PROGRAMVERSE_DIR", raising=False)
        with pytest.raises(ConfigError):
            zmod.generate_zotero_cards(ZoteroCardsRequest(zotero_item="ABCD1234", profile="act"), client=client)

    def test_cwd_override(self, client, tmp_path, monkeypatch):
        (tmp_path / "config").mkdir()
        (tmp_path / "config" / "vault_profiles.yaml").write_text(
            "profiles:\n  mine:\n    base_dir: out\n    main_note: '{citekey}/README.md'\n"
            "    cards_dir: '{citekey}/c'\n", encoding="utf-8")
        monkeypatch.chdir(tmp_path)
        res = zmod.generate_zotero_cards(ZoteroCardsRequest(zotero_item="ABCD1234", profile="mine"), client=client)
        assert Path(res.index_file) == (tmp_path / "out" / KEY / "README.md").resolve()
        assert all(Path(f).parent == (tmp_path / "out" / KEY / "c").resolve() for f in res.card_files)


class TestActLayout:
    def test_paths_and_glob(self, client, tmp_path):
        base = tmp_path / "0️⃣Annotation"
        res = _act(client, base)
        folder = base / KEY
        assert Path(res.index_file) == (folder / f"{KEY}.md").resolve()
        assert sorted(p.name for p in (folder / "cards").glob(f"{KEY}-*.md")) == [
            f"{KEY}-ANN00001.md", f"{KEY}-ANN00002.md"]
        assert res.profile == "act" and res.created == 2

    def test_main_note_frontmatter_and_list(self, client, tmp_path):
        res = _act(client, tmp_path)
        main = Path(res.index_file)
        fm = _fm(main)
        assert fm["tags"] == "concept/anno" and fm["conn"] == "to be created" and fm["geared"] == []
        assert fm["card_count"] == 2 and fm["citekey"] == KEY and fm["year"] == "1999"
        body = main.read_text(encoding="utf-8")
        assert "# 📚 卡片清單" in body
        assert f"[核心主張：知覺符號可實作完整概念系統](cards/{KEY}-ANN00001.md)" in body
        assert f'- **核心**: "{ANN_TEXT}"' in body
        assert body.index("ANN00001") < body.index("ANN00002")

    def test_card_summary_verbatim_and_sections(self, client, tmp_path):
        _act(client, tmp_path)
        card = tmp_path / KEY / "cards" / f"{KEY}-ANN00001.md"
        assert _fm(card)["summary"] == ANN_TEXT
        text = card.read_text(encoding="utf-8")
        for heading in ("## 連結網絡", "## 來源脈絡", "## 個人筆記", "## 待解問題"):
            assert heading in text
        assert f"[[{KEY}]]" in text
        assert "核心主張：知覺符號可實作完整概念系統" in text
        assert "🤖" not in text and "## 說明" not in text  # 不產生 LLM 內容

    def test_rerun_keeps_human_fields(self, client, session, tmp_path):
        res = _act(client, tmp_path)
        main = Path(res.index_file)
        text = main.read_text(encoding="utf-8")
        text = text.replace("conn: to be created", 'conn: "[[🔗Embodied concepts]]"')
        text = text.replace("# 📚 卡片清單", "我寫的段落\n\n# 📚 卡片清單")
        main.write_text(text, encoding="utf-8")

        ANNS.append({
            "key": "ANN00004", "itemType": "annotation", "parentItem": "PDF00001",
            "annotationType": "highlight", "annotationText": "New line.", "annotationComment": "",
            "annotationColor": "#ffd400", "annotationPageLabel": "600",
            "annotationSortIndex": "00020|000100|00050", "tags": [],
        })
        try:
            res = _act(client, tmp_path)
        finally:
            ANNS.pop()
        after = main.read_text(encoding="utf-8")
        assert 'conn: "[[🔗Embodied concepts]]"' in after
        assert "我寫的段落" in after
        assert _fm(main)["card_count"] == 3
        assert f"{KEY}-ANN00004" in after
        assert res.created == 1 and res.skipped == 2

    def test_missing_markers_not_overwritten(self, client, tmp_path):
        res = _act(client, tmp_path)
        main = Path(res.index_file)
        main.write_text("---\ntitle: x\n---\n人整理過的主筆記\n", encoding="utf-8")
        res = _act(client, tmp_path)
        assert main.read_text(encoding="utf-8") == "---\ntitle: x\n---\n人整理過的主筆記\n"
        assert any("沒有卡片清單標記" in w for w in res.warnings)

    def test_orphans_ignore_main_note(self, client, tmp_path):
        _act(client, tmp_path)
        stale = tmp_path / KEY / "cards" / f"{KEY}-GONE0001.md"
        stale.write_text("x", encoding="utf-8")
        res = _act(client, tmp_path)
        assert [Path(o).name for o in res.orphans] == [stale.name]

    def test_open_uri(self, client, tmp_path, monkeypatch):
        monkeypatch.setenv("PROGRAMVERSE_DIR", str(tmp_path))
        monkeypatch.setenv("PROGRAMVERSE_VAULT", "ProgramVerse")
        res = zmod.generate_zotero_cards(ZoteroCardsRequest(zotero_item="ABCD1234", profile="act"), client=client)
        assert res.open_uri.startswith("obsidian://open?vault=ProgramVerse&file=ACT/")
        assert res.open_uri.endswith(f"{KEY}.md")


class TestIdeaverseAndDefault:
    def test_ideaverse_main_note_name(self, client, tmp_path):
        res = zmod.generate_zotero_cards(
            ZoteroCardsRequest(zotero_item="ABCD1234", output_dir=tmp_path, profile="ideaverse"), client=client
        )
        assert Path(res.index_file).name == f"{KEY}_index.md"

    def test_default_unchanged(self, client, tmp_path):
        res = zmod.generate_zotero_cards(ZoteroCardsRequest(zotero_item="ABCD1234", output_dir=tmp_path),
                                         client=client)
        assert res.profile == "default" and res.open_uri is None
        assert Path(res.index_file) == (tmp_path / f"{KEY}-index.md").resolve()
        assert "summary" not in _fm(tmp_path / f"{KEY}-ANN00001.md")
