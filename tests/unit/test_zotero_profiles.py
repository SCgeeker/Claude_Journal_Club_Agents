# -*- coding: utf-8 -*-
"""vault 輸出 profile（spec: zotero-integration — vault 輸出 profile、主筆記合併、act 卡片格式）"""

from pathlib import Path

import pytest
import yaml

import claude_lit.api.zotero as zmod
from claude_lit.api.errors import ConfigError, ZoteroError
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


CARD1 = f"{KEY}-001.md"   # ANN00001（p. 577，閱讀順序第一）
CARD2 = f"{KEY}-002.md"   # ANN00002


def _new_ann(key, text="New line.", color="#ffd400", sort="00020|000100|00050", ann_type="highlight"):
    return {
        "key": key, "itemType": "annotation", "parentItem": "PDF00001",
        "annotationType": ann_type, "annotationText": text, "annotationComment": "",
        "annotationColor": color, "annotationPageLabel": "600",
        "annotationSortIndex": sort, "tags": [],
    }


@pytest.fixture
def extra_anns():
    """暫時在 Zotero 假資料加入標注，測試結束還原。"""
    added = []

    def add(*anns):
        ANNS.extend(anns)
        added.extend(anns)

    yield add
    for a in added:
        ANNS.remove(a)


class TestActLayout:
    def test_paths_numbered_names_and_glob(self, client, tmp_path):
        base = tmp_path / "0️⃣Annotation"
        res = _act(client, base)
        folder = base / KEY
        assert Path(res.index_file) == (folder / f"{KEY}.md").resolve()
        assert sorted(p.name for p in (folder / "cards").glob(f"{KEY}-*.md")) == [CARD1, CARD2]
        assert _fm(folder / "cards" / CARD1)["zotero_annotation"] == "ANN00001"
        assert _fm(folder / "cards" / CARD2)["zotero_annotation"] == "ANN00002"
        assert res.profile == "act" and res.created == 2

    def test_main_note_frontmatter_and_sections(self, client, tmp_path):
        res = _act(client, tmp_path)
        main = Path(res.index_file)
        fm = _fm(main)
        assert fm["tags"] == ["concept/anno"] and fm["conn"] == [] and fm["geared"] is False
        assert fm["card_count"] == 2 and fm["citekey"] == KEY and fm["year"] == "1999"
        assert fm["type"] == "article" and "container" in fm and fm["access"] == ""
        assert fm["authors"] == "Barsalou, L. W."
        body = main.read_text(encoding="utf-8")
        assert f"[核心主張：知覺符號可實作完整概念系統](cards/{CARD1})" in body
        assert f'- **核心**: "{ANN_TEXT}"' in body
        # 筆記第一行已是標題，清單的「註解」只列其餘部分（此筆記只有一行，故不列）
        assert "- **註解**" not in body
        # 第四輪：保留「概念網絡圖」「Connection Gear」標題（vault 審閱腳本以此定位），內容留空
        heads = [l for l in body.splitlines() if l.startswith("# ")]
        assert heads == ["# 📚 卡片清單", "# 🗺️ 概念網絡圖", "# Connection Gear⚙️"]
        tail = body.split("<!-- /claude-lit:cards -->", 1)[1]
        assert tail.strip() == "# 🗺️ 概念網絡圖\n\n\n# Connection Gear⚙️"
        assert "zotero://select/library/items/ABCD1234" in body

    def test_card_description_verbatim_and_sections(self, client, tmp_path):
        _act(client, tmp_path)
        card = tmp_path / KEY / "cards" / CARD1
        fm = _fm(card)
        assert fm["description"] == ANN_TEXT and "summary" not in fm
        assert fm["zotero_annotation"] == "ANN00001" and fm["zotero_item"] == "ABCD1234"
        assert fm["citekey"] == KEY and str(fm["page"]) == "577"
        # 全人工卡（P2）：標題 = Zotero 筆記第一行；type 由顏色決定
        assert fm["title"] == "核心主張：知覺符號可實作完整概念系統"
        assert fm["type"] == "claim" and fm["imported_from"] == "zotero"
        assert "card/untitled" not in fm["tags"]
        text = card.read_text(encoding="utf-8")
        body = text.split("---", 2)[2].strip()
        lines = body.splitlines()
        assert lines[0] == f"> {ANN_TEXT}"
        assert [l for l in text.splitlines() if l.startswith("#")] == ["## 說明"]
        # 出處行緊接引文、在「## 說明」之前；筆記只有一行（已成標題），「## 說明」真正留空
        assert lines[1] == "" and lines[2].startswith(f"— [[{KEY}]]，[p. 577](zotero://open-pdf/")
        assert lines[-1] == "## 說明" and body.split("## 說明", 1)[1] == ""
        for gone in ("連結網絡", "個人筆記", "待解問題", "來源脈絡", "Human", "🤖"):
            assert gone not in text

    def test_note_only_annotation_and_no_comment(self, client, tmp_path, extra_anns):
        note = _new_ann("ANN00005", text="", ann_type="note", sort="00050|000100|00050")
        note["annotationComment"] = "第一行\n第二行\n\n第三段"
        extra_anns(note)
        _act(client, tmp_path)
        cards = {_fm(p)["zotero_annotation"]: p for p in (tmp_path / KEY / "cards").glob("*.md")}
        fm = _fm(cards["ANN00005"])
        assert fm["title"] == "第一行" and fm["description"] is None
        body = cards["ANN00005"].read_text(encoding="utf-8").split("---", 2)[2].strip()
        assert body.split("\n\n", 1)[0].startswith("— ")
        assert body.endswith("## 說明\n\n第二行\n\n第三段")
        # 沒寫筆記：標題取畫線開頭並標 card/untitled；紅色 = finding
        fm2 = _fm(cards["ANN00002"])
        assert fm2["title"] == "Perceptual symbols are modal." and "card/untitled" in fm2["tags"]
        assert fm2["type"] == "finding"
        plain = cards["ANN00002"].read_text(encoding="utf-8").split("---", 2)[2].strip().splitlines()
        assert plain[0] == "> Perceptual symbols are modal."
        assert [l for l in plain if l.strip()][1:] == [plain[2], "## 說明"] and plain[2].startswith("— ")

    def test_color_rules_decide_which_become_cards(self, client, tmp_path, extra_anns):
        """P1：黃紅洋紅紫成卡；藍有筆記才成卡；綠橘灰留在 Zotero"""
        extra_anns(_new_ann("ANNGREEN", color="#5fb236", sort="00030|000100|00050"))
        extra_anns(_new_ann("ANNORANG", color="#f19837", sort="00031|000100|00050"))
        extra_anns(_new_ann("ANNGRAY1", color="#aaaaaa", sort="00032|000100|00050"))
        extra_anns(_new_ann("ANNBLUE0", color="#2ea8e5", sort="00033|000100|00050"))
        blue = _new_ann("ANNBLUE1", color="#2ea8e5", sort="00034|000100|00050")
        blue["annotationComment"] = "我會沿用的定義"
        extra_anns(blue)
        extra_anns(_new_ann("ANNMAGEN", color="#e56eee", sort="00035|000100|00050"))
        extra_anns(_new_ann("ANNPURPL", color="#a28ae5", sort="00036|000100|00050"))
        res = _act(client, tmp_path)
        made = {_fm(p)["zotero_annotation"]: _fm(p) for p in (tmp_path / KEY / "cards").glob("*.md")}
        assert set(made) == {"ANN00001", "ANN00002", "ANNBLUE1", "ANNMAGEN", "ANNPURPL"}
        assert made["ANNBLUE1"]["type"] == "definition"
        assert made["ANNMAGEN"]["type"] == "contrast" and made["ANNPURPL"]["type"] == "hypothesis"
        msg = next(w for w in res.warnings if "留在 Zotero" in w)
        assert msg.startswith("4 條") and "green 1" in msg and "blue 1" in msg
        assert not any("Zotero 已無對應標注" in w for w in res.warnings)

    def test_explicit_colors_override_rules(self, client, tmp_path, extra_anns):
        extra_anns(_new_ann("ANNGREEN", color="#5fb236", sort="00030|000100|00050"))
        _act(client, tmp_path, colors=["green"])
        made = [_fm(p) for p in (tmp_path / KEY / "cards").glob("*.md")]
        assert [m["zotero_annotation"] for m in made] == ["ANNGREEN"] and made[0]["type"] == "method"

    def test_rerun_appends_without_renumbering(self, client, tmp_path, extra_anns):
        res = _act(client, tmp_path)
        main = Path(res.index_file)
        text = main.read_text(encoding="utf-8")
        text = text.replace("conn: []", 'conn:\n- "[[🔗Embodied concepts]]"')
        text = text.replace("# 🗺️ 概念網絡圖", "# 🗺️ 概念網絡圖\n\n我寫的段落")
        main.write_text(text, encoding="utf-8")
        card2 = tmp_path / KEY / "cards" / CARD2
        card2.write_text(card2.read_text(encoding="utf-8") + "\n人加的一行\n", encoding="utf-8")

        # 新標注的閱讀順序排在最前面，仍接在最大編號之後
        extra_anns(_new_ann("ANN00004", sort="00000|000000|00001"))
        res = _act(client, tmp_path)
        after = main.read_text(encoding="utf-8")
        assert "[[🔗Embodied concepts]]" in after and "我寫的段落" in after
        assert _fm(main)["card_count"] == 3
        assert _fm(tmp_path / KEY / "cards" / f"{KEY}-003.md")["zotero_annotation"] == "ANN00004"
        assert _fm(tmp_path / KEY / "cards" / CARD1)["zotero_annotation"] == "ANN00001"
        assert "人加的一行" in card2.read_text(encoding="utf-8")
        assert res.created == 1 and res.skipped == 2

    def test_removed_card_not_recreated(self, client, tmp_path):
        """PR #9 第二輪實測 C：已交付（移走）的卡片不重建；--force 以原編號重新輸出"""
        _act(client, tmp_path)
        (tmp_path / KEY / "cards" / CARD2).unlink()
        res = _act(client, tmp_path)
        assert res.created == 0 and res.delivered == 1 and res.new_cards == []
        assert not (tmp_path / KEY / "cards" / CARD2).exists()
        res = _act(client, tmp_path, force=True)
        assert _fm(tmp_path / KEY / "cards" / CARD2)["zotero_annotation"] == "ANN00002"

    def test_existing_main_note_without_markers_writes_nothing(self, client, tmp_path):
        folder = tmp_path / KEY
        (folder / "cards").mkdir(parents=True)
        main = folder / f"{KEY}.md"
        main.write_text("---\ntitle: x\ncard_count: 30\n---\n# 📚 卡片清單\n舊流程匯入\n", encoding="utf-8")
        old = folder / "cards" / f"{KEY}-001.md"
        old.write_text("---\ntitle: 舊卡\ndescription: 舊\n---\n", encoding="utf-8")
        before = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
        with pytest.raises(ZoteroError) as e:
            _act(client, tmp_path)
        assert "沒有卡片清單標記" in str(e.value)
        after = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
        assert after == before

    def test_main_note_with_other_name_writes_nothing(self, client, tmp_path):
        """主筆記檔名與資料夾不同（如 Horchak-2024a/Horchak-2024.md）也要擋下。"""
        folder = tmp_path / KEY
        (folder / "cards").mkdir(parents=True)
        (folder / "Barsalou-1999.md").write_text("---\ntitle: x\n---\n舊流程\n", encoding="utf-8")
        (folder / "cards" / f"{KEY}-001.md").write_text("---\ntitle: 舊卡\n---\n", encoding="utf-8")
        before = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
        with pytest.raises(ZoteroError) as e:
            _act(client, tmp_path, force=True)
        assert "Barsalou-1999.md" in str(e.value)
        assert {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()} == before

    def test_foreign_cards_without_main_note_writes_nothing(self, client, tmp_path):
        cards = tmp_path / KEY / "cards"
        cards.mkdir(parents=True)
        (cards / f"{KEY}-001.md").write_text("---\ntitle: 舊卡\ndescription: 舊\n---\n", encoding="utf-8")
        with pytest.raises(ZoteroError) as e:
            _act(client, tmp_path)
        assert "1 張" in str(e.value)
        assert sorted(p.name for p in (tmp_path / KEY).rglob("*.md")) == [f"{KEY}-001.md"]

    def test_empty_folder_is_fine(self, client, tmp_path):
        (tmp_path / KEY / "cards").mkdir(parents=True)
        assert _act(client, tmp_path).created == 2

    def test_orphans_only_cards_with_annotation_key(self, client, tmp_path):
        _act(client, tmp_path)
        cards = tmp_path / KEY / "cards"
        (cards / f"{KEY}-010.md").write_text("---\ntitle: 人寫的卡\n---\n", encoding="utf-8")
        gone = cards / f"{KEY}-011.md"
        gone.write_text("---\ntitle: x\nzotero_annotation: GONE0001\n---\n", encoding="utf-8")
        res = _act(client, tmp_path)
        assert [Path(o).name for o in res.orphans] == [gone.name]
        assert gone.exists()

    def test_color_filter_rerun_no_false_orphans(self, client, tmp_path):
        _act(client, tmp_path)
        res = _act(client, tmp_path, colors=["yellow"])
        assert res.orphans == []
        assert _fm(Path(res.index_file))["card_count"] == 2

    def test_image_annotations_warned(self, client, tmp_path):
        res = _act(client, tmp_path)
        assert any("1 個圖片標注" in w for w in res.warnings)

    @pytest.mark.parametrize("eol", ["\n", "\r\n"])
    def test_line_endings_preserved(self, client, tmp_path, extra_anns, eol):
        res = _act(client, tmp_path)
        main = Path(res.index_file)
        raw = main.read_bytes().decode("utf-8")
        assert "\r\n" not in raw  # 新檔一律 LF
        main.write_bytes(raw.replace("\n", eol).encode("utf-8"))
        extra_anns(_new_ann("ANN00005"))
        _act(client, tmp_path)
        out = main.read_bytes().decode("utf-8")
        assert _fm(main)["card_count"] == 3
        if eol == "\n":
            assert "\r\n" not in out
        else:
            assert out.count("\r\n") == out.count("\n")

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
        assert "description" not in _fm(tmp_path / f"{KEY}-ANN00001.md")


class TestBibFields:
    def test_authors_apa(self):
        item = {"creators": [
            {"creatorType": "author", "firstName": "Ummul-Kiram", "lastName": "Kathawalla"},
            {"creatorType": "author", "firstName": "Moin", "lastName": "Syed"},
            {"creatorType": "editor", "firstName": "X", "lastName": "Editor"},
        ]}
        assert zmod._authors_apa(item) == "Kathawalla, U.-K., & Syed, M."
        three = {"creators": [{"lastName": "A", "firstName": "B"}, {"lastName": "C", "firstName": "D"},
                              {"name": "WHO"}]}
        assert zmod._authors_apa(three) == "A, B., C, D., & WHO"

    @pytest.mark.parametrize("item,expected", [
        ({"url": "https://x.org/a", "DOI": "10.1/x"}, "https://x.org/a"),
        ({"DOI": "10.1/x"}, "https://doi.org/10.1/x"),
        ({}, ""),
    ])
    def test_access(self, item, expected):
        assert zmod._access(item) == expected

    @pytest.mark.parametrize("zt,bib", [
        ("journalArticle", "article"), ("magazineArticle", "article"), ("bookSection", "incollection"),
        ("conferencePaper", "inproceedings"), ("thesis", "phdthesis"), ("report", "techreport"),
        ("book", "book"), ("preprint", "misc"), ("webpage", "misc"),
    ])
    def test_bibtex_type(self, zt, bib):
        assert zmod._BIBTEX_TYPES.get(zt, "misc") == bib


class TestStagingNumbering:
    """PR #9 第二輪實測 C：轉成卡片輸出到專案 output/，編號穩定"""

    def _staging(self, client, **kw):
        return zmod.generate_zotero_cards(
            ZoteroCardsRequest(zotero_item="ABCD1234", profile="staging", **kw), client=client)

    def test_default_output_in_project(self, client, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        monkeypatch.delenv("PROGRAMVERSE_DIR", raising=False)
        res = self._staging(client)
        folder = tmp_path / "output" / "zotero_cards" / KEY
        assert Path(res.index_file) == (folder / f"{KEY}.md").resolve()
        assert res.staging and res.new_cards == [f"{KEY}-001", f"{KEY}-002"]
        assert res.open_uri is None

    def test_moved_folder_keeps_numbers_only_new_cards(self, client, tmp_path, monkeypatch, extra_anns):
        monkeypatch.chdir(tmp_path)
        self._staging(client)
        folder = tmp_path / "output" / "zotero_cards" / KEY
        folder.rename(tmp_path / "copied-to-vault")         # 人把卡片搬進 vault
        extra_anns(_new_ann("ANN00009", "A brand new highlight."))
        res = self._staging(client)
        assert res.new_cards == [f"{KEY}-003"] and res.created == 1 and res.delivered == 2
        assert sorted(p.name for p in (folder / "cards").glob("*.md")) == [f"{KEY}-003.md"]
        main = (folder / f"{KEY}.md").read_text(encoding="utf-8")
        # 主筆記列出全部卡片（含已交付的），引文取自編號紀錄
        for n in ("001", "002", "003"):
            assert f"{KEY}-{n}" in main
        assert ANN_TEXT in main and _fm(folder / f"{KEY}.md")["card_count"] == 3

    def test_force_reoutputs_with_same_numbers(self, client, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        self._staging(client)
        folder = tmp_path / "output" / "zotero_cards" / KEY
        import shutil
        shutil.rmtree(folder)
        res = self._staging(client, force=True)
        assert res.new_cards == [] and res.created == 2
        assert _fm(folder / "cards" / CARD1)["zotero_annotation"] == "ANN00001"
        assert _fm(folder / "cards" / CARD2)["zotero_annotation"] == "ANN00002"

    def test_deleted_numbers_not_reused(self, client, tmp_path, monkeypatch, extra_anns):
        monkeypatch.chdir(tmp_path)
        temp = _new_ann("ANN00009", "Temporary highlight.", sort="00030|000100|00050")
        extra_anns(temp)
        self._staging(client)                                   # 001–003
        temp["annotationType"] = "ink"                           # 003 的畫線從 Zotero 消失（不符類型、不算標注）
        temp["key"] = "GONE0009"
        extra_anns(_new_ann("ANN00010", "Another highlight.", sort="00040|000100|00050"))
        res = self._staging(client)
        assert res.new_cards == [f"{KEY}-004"]                   # 003 不重用
        assert any(f"{KEY}-003" in o for o in res.orphans)

    def test_import_from_vault_folder_then_continue(self, client, tmp_path, monkeypatch, extra_anns):
        from claude_lit.api.card_numbers import import_numbers

        vault = tmp_path / "vault" / "Guest-2025a"
        (vault / "cards").mkdir(parents=True)
        main = vault / "Guest-2025a.md"
        main.write_text("---\ntitle: 主筆記\n---\n人寫的內容\n", encoding="utf-8")
        for n, ann in ((5, "ANN00001"), (7, "ANN00002")):
            (vault / "cards" / f"Guest-2025a-{n:03d}.md").write_text(
                f"---\ntitle: 卡{n}\ndescription: 引文{n}\nzotero_item: ABCD1234\n"
                f"zotero_annotation: {ann}\ncitekey: Guest-2025a\npage: '9'\n---\n", encoding="utf-8")
        before = {p: p.read_bytes() for p in vault.rglob("*") if p.is_file()}
        info = import_numbers(vault)
        assert info["imported"] == 2 and info["max_number"] == 7 and info["item_key"] == "ABCD1234"
        assert {p: p.read_bytes() for p in vault.rglob("*") if p.is_file()} == before   # 唯讀

        monkeypatch.chdir(tmp_path)
        extra_anns(_new_ann("ANN00009", "A brand new highlight."))
        res = self._staging(client)
        assert res.new_cards == [f"{KEY}-008"] and res.delivered == 2
        text = Path(res.index_file).read_text(encoding="utf-8")
        assert f"{KEY}-005" in text and "卡5" in text and "引文7" in text

    def test_import_cli(self, tmp_path, capsys):
        from claude_lit.cli import zotero_lit

        folder = tmp_path / "X-2020"
        folder.mkdir()
        (folder / "X-2020-003.md").write_text(
            "---\ntitle: t\nzotero_item: ITEM0001\nzotero_annotation: A1\n---\n", encoding="utf-8")
        assert zotero_lit.main(["import-numbers", str(folder)]) == 0
        out = capsys.readouterr().out
        assert "已匯入 1 張" in out and "004 開始" in out
        assert zotero_lit.main(["import-numbers", str(tmp_path / "nope")]) == 1
