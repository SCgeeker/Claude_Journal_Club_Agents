# -*- coding: utf-8 -*-
"""筆記轉摘要：摘錄解析、逐字比對、捨棄規則、輸出與 Zotero 筆記。"""

import json
from urllib.parse import quote as urlquote

import pytest

from claude_lit.api.errors import ExtractionError, LLMGenerationError
from claude_lit.api.models import Language, NotesSummaryRequest
from claude_lit.api.notes_summary import (
    NOTE_HEADING,
    generate_notes_summary,
    parse_note_excerpts,
    parse_summary_output,
)
from claude_lit.api.zotero import NOTES_SLIDES_TAG
from tests.unit.test_slide_input import MemClient


def _hl(text, page, key=None):
    data = {"pageLabel": page, "position": {}}
    if key:
        data["annotationKey"] = key
    ann = urlquote(json.dumps(data))
    cite = urlquote(json.dumps({"citationItems": [], "properties": {}}))
    return (f'<span class="highlight" data-annotation="{ann}">“{text}”</span> '
            f'<span class="citation" data-citation="{cite}">(<span class="citation-item">'
            f'Bocanegra et al., 2022, p. {page}</span>)</span>')


SIM = ("When the words were presented simultaneously, participants made disjunctive "
       "judgments about the two concepts.")
SEQ = ("When the words were presented sequentially, participants made conjunctive "
       "judgments instead.")
OWN = "我覺得這個對比很關鍵，要回頭看實驗二。"
# Zotero 10「從注釋新增筆記」：註解另成緊接的段落
NOTE_HTML = (
    '<div data-schema-version="9"><h1>Annotations<br>(2026/12/13)</h1>'
    f"<p>{_hl(SIM, '3', 'ANNSIM01')}</p><p>這裡是同時呈現</p>"
    f"<p>{_hl(SEQ, '4', 'ANNSEQ01')}</p>"
    f"<p>{OWN}</p>"
    "</div>"
)


def _ann(key, comment):
    return {"key": key, "itemType": "annotation", "parentItem": "PDF00001", "annotationComment": comment}


ITEMS = {
    "BOCA2022": {"key": "BOCA2022", "itemType": "journalArticle", "title": "Visual imagery and reading",
                 "date": "2022", "creators": [{"creatorType": "author", "lastName": "Bocanegra"},
                                              {"creatorType": "author", "lastName": "Zwaan"}]},
    "IWAN2026": {"key": "IWAN2026", "itemType": "journalArticle", "title": "Embodied numbers",
                 "date": "2026", "creators": [{"creatorType": "author", "lastName": "Iwan"}]},
    "ANNSIM01": _ann("ANNSIM01", "這裡是同時呈現"),
    "ANNSEQ01": _ann("ANNSEQ01", ""),
    "NOTEANN1": {"key": "NOTEANN1", "itemType": "note", "parentItem": "BOCA2022", "version": 3,
                 "tags": [], "note": NOTE_HTML},
    "NOTEIWA1": {"key": "NOTEIWA1", "itemType": "note", "parentItem": "IWAN2026", "version": 3,
                 "tags": [], "note": f"<p>{_hl('Numbers are grounded in spatial representations of magnitude.', '7')}</p>"},
    "NOTEAI01": {"key": "NOTEAI01", "itemType": "note", "parentItem": "IWAN2026", "version": 3,
                 "tags": [{"tag": "claude-lit/summary"}],
                 "note": "<h1>簡報摘要</h1><p>Magnitude is mapped onto a mental number line.</p>"},
}


VERIFY_MARK = "請核對下列每一項"
REWRITE_MARK = "請只根據這些引文重寫轉述"


def _items(prompt):
    """核對提示詞中的 (項目編號, 轉述)。"""
    import re as _re
    return _re.findall(r"【項目 (\d+)】.*?轉述：(.*?)\n", prompt, _re.S)


def verdicts(bad=()):
    """回覆核對：轉述含 bad 中任一字串者判不符，其餘一致。"""
    def answer(prompt):
        out = []
        for n, para in _items(prompt):
            wrong = any(b in para for b in bad)
            out.append(f"===核對 {n}===\n引文：同時 → 析取\n轉述：…\n判定：{'不符' if wrong else '一致'}\n"
                       f"原因：{'條件與結果對調' if wrong else '無'}\n")
        return "\n".join(out)
    return answer


class FakeLLM:
    """摘要提示詞回 output；核對提示詞交給 verify；重寫提示詞交給 rewrite。"""

    def __init__(self, output, truncated=False, verify=None, rewrite=None):
        self.output, self.truncated, self.prompts = output, truncated, []
        self.verify = verify or verdicts()
        self.rewrite = rewrite or (lambda prompt: "轉述：重寫後的轉述")
        self.last_truncated = False

    def call_llm(self, prompt, model=None, max_tokens=None, task_type=None):
        self.prompts.append(prompt)
        if VERIFY_MARK in prompt:
            out = self.verify(prompt)
        elif REWRITE_MARK in prompt:
            out = self.rewrite(prompt)
        else:
            self.last_truncated = self.truncated
            return self.output, "fake"
        if isinstance(out, Exception):
            raise out
        self.last_truncated = False
        return out, "fake"


def _run(tmp_path, monkeypatch, output, keys=("NOTEANN1",), note=True, **kw):
    monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path / "state"))
    client = MemClient(ITEMS)
    llm = FakeLLM(output, **kw)
    req = NotesSummaryRequest(zotero_notes=list(keys), zotero_note=note,
                              output_path=tmp_path / "out" / "summary.md")
    return generate_notes_summary(req, client=client, llm=llm), client, llm


def _lookup(table):
    return lambda key: table.get(key)


class TestParseExcerpts:
    def test_comment_in_following_paragraph(self):
        """PR #9 第三輪 A1：Zotero 10 的註解另成一段"""
        ex, st = parse_note_excerpts(NOTE_HTML, source="B", note_key="N", paper="P",
                                     comment_of=_lookup({"ANNSIM01": "這裡是同時呈現", "ANNSEQ01": ""}))
        assert [e.kind for e in ex] == ["highlight", "highlight", "note"]
        assert ex[0].quote == SIM and ex[0].page == "3" and ex[0].comment == "這裡是同時呈現"
        assert ex[1].page == "4" and ex[1].comment == ""
        assert ex[2].quote == OWN and ex[2].page is None      # 沒有註解的畫線之後：獨立筆記
        assert st == {"images": 0, "unresolved": 0}

    def test_note_text_wins_over_zotero_comment(self):
        ex, _ = parse_note_excerpts(NOTE_HTML, source="B", note_key="N", paper="P",
                                    comment_of=_lookup({"ANNSIM01": "原本的註解", "ANNSEQ01": ""}))
        assert ex[0].comment == "這裡是同時呈現"

    def test_multiline_comment(self):
        html = f"<p>{_hl(SIM, '3', 'K1')}</p><p>第一行</p><p>第二行</p><p>獨立段落</p>"
        ex, _ = parse_note_excerpts(html, source="B", note_key="N", paper="P",
                                    comment_of=_lookup({"K1": "第一行\n第二行"}))
        assert ex[0].comment == "第一行\n第二行" and ex[1].quote == "獨立段落"

    def test_unresolved_falls_back_to_adjacent(self):
        ex, st = parse_note_excerpts(NOTE_HTML, source="B", note_key="N", paper="P", comment_of=_lookup({}))
        assert ex[0].comment == "這裡是同時呈現" and ex[1].comment == OWN and len(ex) == 2
        assert st["unresolved"] == 2

    def test_same_paragraph_comment(self):
        html = f"<p>{_hl(SIM, '3', 'K1')} 同段註解</p><p>{OWN}</p>"
        ex, _ = parse_note_excerpts(html, source="B", note_key="N", paper="P", comment_of=_lookup({}))
        assert ex[0].comment == "同段註解" and ex[1].kind == "note"

    def test_heading_skipped_and_page_from_citation(self):
        html = ('<h2>心得</h2><p>自己寫的一段話 <span class="citation">(<span class="citation-item">'
                'X, 2020, p. 12</span>)</span></p>')
        ex, _ = parse_note_excerpts(html, source="X", note_key="N", paper="P")
        assert len(ex) == 1 and ex[0].kind == "note" and ex[0].page == "12"
        assert "X, 2020" not in ex[0].quote

    def test_generated_note_is_ai(self):
        ex, _ = parse_note_excerpts("<p>模型寫的</p>", source="X", note_key="N", paper="P", generated=True)
        assert ex[0].kind == "ai"


class TestParseOutput:
    def test_sections(self):
        pts, comps, unc = parse_summary_output(
            "===重點===\n引文：「A quote here」\n轉述：意思\n\n===比較===\n依據：重點 1、重點 2\n比較：異同\n"
            "===尚未畫線===\n- 研究方法\n無\n"
        )
        assert pts == [{"quotes": ["A quote here"], "paraphrase": "意思"}]
        assert comps == [{"basis": [1, 2], "text": "異同"}]
        assert unc == ["研究方法"]


GOOD = f"""===重點===
引文：{SIM}
轉述：同時呈現 → 析取判斷。

===重點===
引文：When the words were presented sequentially, participants made conjunctive judgments
轉述：依序呈現 → 合取判斷。

===尚未畫線===
研究方法
"""


class TestGenerate:
    def test_points_grounded_with_page_comment(self, tmp_path, monkeypatch):
        r, client, llm = _run(tmp_path, monkeypatch, GOOD)
        assert [p.number for p in r.points] == [1, 2]
        q = r.points[0].quotes[0]
        assert q.page == "3" and q.comment == "這裡是同時呈現"   # 程式附上，不經模型
        assert r.points[1].quotes[0].text.startswith("When the words were presented sequentially")
        assert r.dropped == 0 and r.uncovered == ["研究方法"]
        note = client.items[r.zotero_note_key]
        assert NOTE_HEADING in note["note"] and "我的註解：這裡是同時呈現" in note["note"]
        assert note["parentItem"] == "BOCA2022"
        assert {t["tag"] for t in note["tags"]} == {NOTES_SLIDES_TAG}
        md = (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
        assert "p. 3" in md and "## 來源筆記" in md
        assert "讀者註解：這裡是同時呈現" in llm.prompts[0]

    def test_every_comment_survives_model_choice(self, tmp_path, monkeypatch):
        """A1：模型沒採用的畫線（含註解）由程式列在最後"""
        out = "===重點===\n引文：When the words were presented sequentially, participants made conjunctive\n轉述：x\n"
        r, client, _ = _run(tmp_path, monkeypatch, out)
        assert [q.text for q in r.unused] == [SIM, OWN]
        assert r.unused[0].comment == "這裡是同時呈現"
        md = (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
        assert "## 其他畫線與註解" in md and "我的註解：這裡是同時呈現" in md
        assert "這裡是同時呈現" in client.items[r.zotero_note_key]["note"]

    def test_thematic_point_keeps_each_comment(self, tmp_path, monkeypatch):
        """A3：多段引文歸在同一重點，各自附註解"""
        out = f"===重點===\n引文：{SIM}\n引文：{SEQ}\n轉述：呈現方式決定判斷類型\n"
        r, _, llm = _run(tmp_path, monkeypatch, out)
        assert len(r.points) == 1 and [q.page for q in r.points[0].quotes] == ["3", "4"]
        assert r.points[0].quotes[0].comment == "這裡是同時呈現" and r.points[0].quotes[1].comment == ""
        assert "依主題歸納" in llm.prompts[0]

    def test_wrong_quote_dropped_with_warning(self, tmp_path, monkeypatch):
        out = GOOD + "\n===重點===\n引文：Participants always made conjunctive judgments when simultaneous.\n轉述：錯的\n"
        r, _, _ = _run(tmp_path, monkeypatch, out)
        assert len(r.points) == 2 and r.dropped == 1
        assert any("1 個重點" in w for w in r.warnings)

    def test_paraphrased_quote_does_not_survive(self, tmp_path, monkeypatch):
        out = "===重點===\n引文：Simultaneous presentation led to disjunctive judgments.\n轉述：x\n"
        with pytest.raises(LLMGenerationError, match="全數捨棄"):
            _run(tmp_path, monkeypatch, out)
        assert not (tmp_path / "out" / "summary.md").exists()

    def test_whitespace_drift_replaced_by_source_span(self, tmp_path, monkeypatch):
        drift = SIM.replace("simultaneously, participants", "simultane- ously,  participants")
        r, _, _ = _run(tmp_path, monkeypatch, f"===重點===\n引文：{drift}\n轉述：x\n")
        assert r.points[0].quotes[0].text == SIM

    def test_few_excerpts_no_filler_sections(self, tmp_path, monkeypatch):
        r, _, llm = _run(tmp_path, monkeypatch, GOOD)
        assert "===比較===" not in llm.prompts[0]   # 單篇不要求比較
        assert r.comparisons == [] and not r.no_comparison
        md = (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
        assert "## 比較" not in md and md.count("- 研究方法") == 1

    def test_long_uncovered_lines_dropped(self, tmp_path, monkeypatch):
        r, _, _ = _run(tmp_path, monkeypatch,
                       GOOD + "這篇論文的研究方法使用了三個實驗並以混合效果模型分析受試者與題目的隨機效果\n")
        assert r.uncovered == ["研究方法"]

    def test_truncated_output_is_error(self, tmp_path, monkeypatch):
        with pytest.raises(LLMGenerationError, match="輸出上限"):
            _run(tmp_path, monkeypatch, GOOD, truncated=True)

    def test_own_note_quote_has_no_page(self, tmp_path, monkeypatch):
        r, _, _ = _run(tmp_path, monkeypatch, "===重點===\n引文：我覺得這個對比很關鍵\n轉述：讀者認為關鍵\n")
        q = r.points[0].quotes[0]
        assert q.kind == "note" and q.page is None

    def test_ai_note_labelled(self, tmp_path, monkeypatch):
        """A4：本工具產生的來源筆記標為 AI 摘要"""
        r, _, llm = _run(tmp_path, monkeypatch,
                         "===重點===\n引文：Magnitude is mapped onto a mental number line.\n轉述：x\n",
                         keys=("NOTEAI01",))
        assert r.points[0].quotes[0].kind == "ai"
        assert "AI 產生的摘要" in llm.prompts[0]
        md = (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
        assert "AI 摘要" in md and "讀者筆記" not in md

    def test_multi_paper_comparisons_need_two_papers(self, tmp_path, monkeypatch):
        """A2：比較的依據須涵蓋兩篇論文"""
        out = (GOOD.split("===尚未畫線===")[0]
               + "===重點===\n引文：Numbers are grounded in spatial representations of magnitude.\n轉述：數字有空間表徵\n"
               + "===重點===\n引文：made up quote that is not in any note\n轉述：x\n"
               + "===比較===\n依據：重點 1、重點 3\n比較：都談表徵\n依據：重點 1、重點 2\n比較：只有一篇\n"
               + "依據：重點 1、重點 4\n比較：不該留\n===尚未畫線===\n無\n")
        r, client, _ = _run(tmp_path, monkeypatch, out, keys=("NOTEANN1", "NOTEIWA1"))
        assert len(r.points) == 3 and r.dropped == 1
        assert [c.basis for c in r.comparisons] == [[1, 3]]
        assert any("只來自一篇" in w for w in r.warnings)
        assert r.points[2].paper == "IWAN2026"
        note = client.items[r.zotero_note_key]["note"]
        assert "<h2>Bocanegra &amp; Zwaan (2022). Visual imagery and reading</h2>" in note
        # 已依論文分段：引文只標頁碼；比較用「作者 (年份)」
        assert "（p. 7）" in note and "Embodied numbers，p. 7" not in note
        assert "重點 3（Iwan (2026)）" in note

    def test_multi_paper_without_valid_comparison(self, tmp_path, monkeypatch):
        out = (GOOD.split("===尚未畫線===")[0]
               + "===重點===\n引文：Numbers are grounded in spatial representations of magnitude.\n轉述：y\n"
               + "===比較===\n依據：重點 1、重點 2\n比較：只有一篇\n")
        r, _, _ = _run(tmp_path, monkeypatch, out, keys=("NOTEANN1", "NOTEIWA1"))
        assert r.comparisons == [] and r.no_comparison
        md = (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
        assert "沒有可比較的重點" in md

    def test_no_excerpts_error(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path))
        items = {**ITEMS, "NOTEEMP1": {"key": "NOTEEMP1", "itemType": "note", "parentItem": "BOCA2022",
                                       "version": 1, "tags": [], "note": "<h1>只有標題</h1>"}}
        req = NotesSummaryRequest(zotero_notes=["NOTEEMP1"])
        with pytest.raises(ExtractionError):
            generate_notes_summary(req, client=MemClient(items), llm=FakeLLM(GOOD))

    def test_language_passed(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path))
        llm = FakeLLM(GOOD)
        req = NotesSummaryRequest(zotero_notes=["NOTEANN1"], language=Language.english,
                                  output_path=tmp_path / "s.md")
        generate_notes_summary(req, client=MemClient(ITEMS), llm=llm)
        assert "in English" in llm.prompts[0]


def test_cli_notes_summary_json(monkeypatch, capsys, tmp_path):
    from claude_lit.api.models import NotesSummaryResult
    from claude_lit.cli import zotero_lit

    monkeypatch.chdir(tmp_path)
    seen = {}

    def fake(req, progress=None):
        seen["req"] = req
        return NotesSummaryResult(output_file="/o/s.md", topic="T", points=[], provider_used="fake",
                                  zotero_note_key="N1", zotero_item_key="P1")

    monkeypatch.setattr(zotero_lit, "generate_notes_summary", fake)
    assert zotero_lit.main(["notes-summary", "NOTEAAA1", "NOTEBBB2", "--note", "--json"]) == 0
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert out["ok"] and out["action"] == "notes-summary" and out["item"] == "NOTEAAA1,NOTEBBB2"
    assert seen["req"].zotero_notes == ["NOTEAAA1", "NOTEBBB2"] and seen["req"].zotero_note


def test_comments_fetched_in_one_batch(tmp_path, monkeypatch):
    """PR #9 第四輪：標注以 itemKey 批次查詢，不逐筆查"""
    from claude_lit.api.notes_summary import annotation_keys

    assert annotation_keys(NOTE_HTML) == ["ANNSIM01", "ANNSEQ01"]

    class BatchClient(MemClient):
        def __init__(self, items):
            super().__init__(items)
            self.batches, self.singles = [], []

        def get_items(self, keys, item_type=None):
            self.batches.append(list(keys))
            return [self.items[k] for k in keys if k in self.items]

        def get_item(self, key):
            self.singles.append(key)
            return super().get_item(key)

    monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path))
    client = BatchClient(ITEMS)
    req = NotesSummaryRequest(zotero_notes=["NOTEANN1"], output_path=tmp_path / "s.md")
    r = generate_notes_summary(req, client=client, llm=FakeLLM(GOOD))
    assert client.batches == [["ANNSIM01", "ANNSEQ01"]]
    assert not {"ANNSIM01", "ANNSEQ01"} & set(client.singles)
    assert r.points[0].quotes[0].comment == "這裡是同時呈現"


# ── 轉述核對（PR #9 第四輪補充需求）────────────────────────────────────────

WRONG = "同時呈現 → conjunctive（交集）；依序呈現 → disjunctive（聯集）"
RIGHT = "同時呈現 → disjunctive（聯集）；依序呈現 → conjunctive（交集）"
BOTH = f"===重點===\n引文：{SIM}\n引文：{SEQ}\n轉述：{WRONG}\n\n===重點===\n引文：{OWN}\n轉述：讀者認為對比關鍵\n"


def _quotes_and_comments_intact(r, md):
    texts = [q.text for p in r.points for q in p.quotes] + [q.text for q in r.unused]
    assert SIM in texts and OWN in texts
    assert "我的註解：這裡是同時呈現" in md


class TestParaphraseCheck:
    def test_all_passed(self, tmp_path, monkeypatch):
        r, _, llm = _run(tmp_path, monkeypatch, GOOD)
        assert r.checked == 2 and r.omitted == r.unchecked == r.rewritten == 0
        assert all(p.check == "passed" for p in r.points)
        verify = [p for p in llm.prompts if VERIFY_MARK in p][0]
        assert OWN not in verify            # 只給轉述與該重點的引文，不給其他摘錄
        md = (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
        assert "轉述經模型另行核對，仍可能有錯，請對照引文" in md

    def test_reversed_then_rewritten(self, tmp_path, monkeypatch):
        r, client, llm = _run(tmp_path, monkeypatch, BOTH, verify=verdicts(bad=[WRONG]),
                              rewrite=lambda p: f"轉述：{RIGHT}")
        p1 = r.points[0]
        assert p1.check == "rewritten" and p1.paraphrase == RIGHT
        assert r.rewritten == 1 and r.checked == 2 and r.omitted == 0
        rewrite = [p for p in llm.prompts if REWRITE_MARK in p][0]
        assert "條件與結果對調" in rewrite and SIM in rewrite and OWN not in rewrite
        md = (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
        assert WRONG not in md and RIGHT in md
        _quotes_and_comments_intact(r, md)

    def test_still_wrong_after_rewrite_omits_paraphrase(self, tmp_path, monkeypatch):
        r, client, _ = _run(tmp_path, monkeypatch, BOTH, verify=verdicts(bad=[WRONG, "仍然錯"]),
                            rewrite=lambda p: f"轉述：{WRONG}（仍然錯）")
        p1 = r.points[0]
        assert p1.check == "omitted" and p1.paraphrase == "" and len(p1.quotes) == 2
        assert r.omitted == 1 and any("已略去轉述" in w for w in r.warnings)
        md = (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
        assert "轉述與原文不符，已略去，請直接看原文" in md and WRONG not in md
        assert "重點 1 的轉述與原文不符，已略去" in md.splitlines()[2]
        _quotes_and_comments_intact(r, md)
        assert "我的註解：這裡是同時呈現" in client.items[r.zotero_note_key]["note"]

    def test_rewrite_call_fails_omits(self, tmp_path, monkeypatch):
        r, _, _ = _run(tmp_path, monkeypatch, BOTH, verify=verdicts(bad=[WRONG]),
                       rewrite=lambda p: RuntimeError("boom"))
        assert r.points[0].check == "omitted" and r.points[1].check == "passed"

    def test_verify_call_fails_marks_unchecked(self, tmp_path, monkeypatch):
        r, _, _ = _run(tmp_path, monkeypatch, BOTH, verify=lambda p: RuntimeError("503"))
        assert all(p.check == "unchecked" for p in r.points) and r.unchecked == 2 and r.checked == 0
        assert r.points[0].paraphrase == WRONG      # 照常輸出，但標明未經核對
        md = (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
        assert "重點 1、2 未經核對，不可視為已通過" in md and "（未經核對）" in md
        assert any("轉述核對失敗" in w for w in r.warnings)
        _quotes_and_comments_intact(r, md)

    def test_verify_unparsable_marks_unchecked(self, tmp_path, monkeypatch):
        r, _, _ = _run(tmp_path, monkeypatch, BOTH, verify=lambda p: "看起來都對")
        assert r.unchecked == 2

    def test_verify_skips_a_point(self, tmp_path, monkeypatch):
        def only_first(prompt):
            return "===核對 1===\n引文：x\n轉述：x\n判定：一致\n原因：無\n"
        r, _, _ = _run(tmp_path, monkeypatch, BOTH, verify=only_first)
        assert [p.check for p in r.points] == ["passed", "unchecked"]
        assert any("重點 2 未經核對" in w for w in r.warnings)

    def test_comparison_dropped_when_basis_omitted(self, tmp_path, monkeypatch):
        out = (f"===重點===\n引文：{SIM}\n轉述：{WRONG}\n"
               "===重點===\n引文：Numbers are grounded in spatial representations of magnitude.\n轉述：數字有空間表徵\n"
               "===比較===\n依據：重點 1、重點 2\n比較：兩篇都談表徵\n")
        r, _, _ = _run(tmp_path, monkeypatch, out, keys=("NOTEANN1", "NOTEIWA1"),
                       verify=verdicts(bad=[WRONG]), rewrite=lambda p: f"轉述：{WRONG}")
        assert r.points[0].check == "omitted"
        assert r.comparisons == [] and r.comparisons_dropped == 1 and r.no_comparison

    def test_comparison_mismatch_dropped(self, tmp_path, monkeypatch):
        out = (f"===重點===\n引文：{SIM}\n轉述：同時 → 析取\n"
               "===重點===\n引文：Numbers are grounded in spatial representations of magnitude.\n轉述：數字有空間表徵\n"
               "===比較===\n依據：重點 1、重點 2\n比較：兩篇結論相反\n依據：重點 1、重點 2\n比較：兩篇都談表徵\n")
        r, _, _ = _run(tmp_path, monkeypatch, out, keys=("NOTEANN1", "NOTEIWA1"),
                       verify=verdicts(bad=["結論相反"]))
        assert [c.text for c in r.comparisons] == ["兩篇都談表徵"] and r.comparisons[0].check == "passed"
        assert r.comparisons_dropped == 1

    def test_cli_json_reports_counts(self, tmp_path, monkeypatch, capsys):
        from claude_lit.api.models import NotesSummaryResult

        r = NotesSummaryResult(output_file="/o", topic="T", points=[], provider_used="x",
                               checked=3, rewritten=1, omitted=1, unchecked=2)
        data = r.model_dump(mode="json")
        assert {k: data[k] for k in ("checked", "rewritten", "omitted", "unchecked")} == \
            {"checked": 3, "rewritten": 1, "omitted": 1, "unchecked": 2}


class TestVerifyParaphrase:
    """可單獨呼叫的核對函式（本機以真模型驗收漏抓與誤判）"""

    QUOTES = [
        "disjunctive judgments when participants represent feature combinations simultaneously",
        "conjunctive judgments when they represent them sequentially",
    ]

    def test_fixed_reversed_case_prompt_and_verdict(self):
        from claude_lit.api.notes_summary import verify_paraphrase

        llm = FakeLLM("", verify=verdicts(bad=[WRONG]))
        v = verify_paraphrase(WRONG, self.QUOTES, llm=llm)
        assert not v.consistent and v.reason == "條件與結果對調"
        prompt = llm.prompts[0]
        assert all(q in prompt for q in self.QUOTES) and WRONG in prompt
        assert "條件 → 結果" in prompt and "不要只回答是或否" in prompt
        assert verify_paraphrase(RIGHT, self.QUOTES, llm=FakeLLM("", verify=verdicts(bad=[WRONG]))).consistent

    def test_missing_item_raises(self):
        from claude_lit.api.notes_summary import VerifyError, verify_paraphrase

        with pytest.raises(VerifyError):
            verify_paraphrase(RIGHT, self.QUOTES, llm=FakeLLM("", verify=lambda p: "===核對 2===\n判定：一致\n"))

    def test_parse_verdicts_tolerates_markdown(self):
        from claude_lit.api.notes_summary import parse_verdicts

        v = parse_verdicts("**===核對 3===**\n- **判定**：**不符**\n- **原因**：方向相反\n")
        assert not v[3].consistent and "方向相反" in v[3].reason


def test_prompts_keep_action_meaning(tmp_path, monkeypatch):
    """PR #9 第五輪：「表徵」被譯為「呈現」導致轉述常被略去"""
    r, _, llm = _run(tmp_path, monkeypatch, BOTH, verify=verdicts(bad=[WRONG]), rewrite=lambda p: f"轉述：{RIGHT}")
    summary = llm.prompts[0]
    rewrite = [p for p in llm.prompts if REWRITE_MARK in p][0]
    for prompt in (summary, rewrite):
        assert "保留原文動作的主詞與意義" in prompt and "呈現是 present" in prompt
