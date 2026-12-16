# -*- coding: utf-8 -*-
"""zotero-first-reading：Zotero 書目的簡報輸入（剝除參考文獻、長論文分批）與由 Zotero 筆記產生簡報檔"""

from pathlib import Path

import pytest

import claude_lit.api.slides as smod
import claude_lit.api.zotero as zmod
from claude_lit.api import slide_input as si
from claude_lit.api.errors import (
    ExtractionError,
    LitWorkflowError,
    ProviderUnavailableError,
    ZoteroError,
)
from claude_lit.api.models import SlideRequest
from claude_lit.api.prompts import render_slides_prompt


def build(pages, asides=None):
    """模擬 extract_pdf：各頁正文依序相接，之後才是有旁文的頁。"""
    asides = asides or {}
    chunks, page_map, pos = [], [], 0
    for i, main in enumerate(pages, 1):
        page_map.append((pos, i))
        chunks.append(main)
        pos += len(main) + 2
    for i in sorted(asides):
        page_map.append((pos, i))
        chunks.append(asides[i])
        pos += len(asides[i]) + 2
    return "\n\n".join(chunks), page_map


def para(tag, n=40):
    return f"[{tag}] " + " ".join(f"word{tag}{k}" for k in range(n)) + "."


# ── 拆頁與參考文獻 ────────────────────────────────────────────────────────────


class TestReferences:
    def test_page_units_round_trip(self):
        text, pm = build(["p1 body", "p2 body", ""], {1: "Figure 1. cap", 3: "Table 2 note"})
        units = si.page_units(text, pm)
        assert [(u.page, u.main, u.aside) for u in units] == [
            (1, "p1 body", "Figure 1. cap"), (2, "p2 body", ""), (3, "", "Table 2 note"),
        ]

    def test_strip_references_keeps_asides(self):
        body = para("intro", 200)
        text, pm = build([body, "Discussion ends here.\nReferences\nSmith, J. (2020).", "Jones, K. (2019)."],
                         {2: "Figure 3. Caption after references"})
        units, stripped = si.strip_references(si.page_units(text, pm))
        assert stripped
        out = si.render([u.main for u in units], [u.aside for u in units])
        assert "Discussion ends here." in out
        assert "Smith" not in out and "Jones" not in out
        assert "Figure 3. Caption after references" in out

    def test_references_in_front_matter_ignored(self):
        text, pm = build(["Contents\nReferences\n" + para("a", 300)])
        units, stripped = si.strip_references(si.page_units(text, pm))
        assert not stripped and "Contents" in units[0].main


# ── 分批 ──────────────────────────────────────────────────────────────────────


def _paragraphs(text):
    return [p for p in text.split("\n") if p.startswith("[")]


class TestBatches:
    def test_under_limit_single_batch(self):
        text, pm = build([para(i) for i in range(5)], {2: "[cap2] Figure"})
        paper = si.prepare_paper(text, pm, 100000)
        assert len(paper.batches) == 1 and not paper.warnings
        assert paper.batches[0].text == text   # 沒有參考文獻時與 extract_pdf 全文相同

    def test_over_limit_covers_everything_once(self):
        pages = ["\n".join(para(f"{p}-{k}") for k in range(6)) for p in range(1, 13)]
        asides = {3: "[cap3] Figure 3. caption", 9: "[cap9] Table 9 note"}
        text, pm = build(pages, asides)
        paper = si.prepare_paper(text, pm, 12000)
        assert 1 < len(paper.batches) <= si.MAX_BATCHES
        assert f"分成 {len(paper.batches)} 批" in paper.warnings[0]
        got = [p for b in paper.batches for p in _paragraphs(b.text)]
        want = _paragraphs("\n".join(pages)) + ["[cap3] Figure 3. caption", "[cap9] Table 9 note"]
        assert sorted(got) == sorted(want) and len(got) == len(set(got))
        for b in paper.batches:
            assert len(b.text) <= 12000
        # 旁文跟著原頁所屬的批次
        for tag, page in (("[cap3]", 3), ("[cap9]", 9)):
            b = next(b for b in paper.batches if tag in b.text)
            assert f"[{page}-5]" in b.text

    def test_long_page_split_at_paragraphs(self):
        page = "\n".join(para(k, 60) for k in range(80))
        text, pm = build([page])
        batches = si.make_batches(si.page_units(text, pm), 15000)
        assert len(batches) > 1
        assert "\n".join(b.text for b in batches) == page
        for b in batches:
            assert b.text.startswith("[") and b.text.endswith(".")   # 沒有切在段落中間

    def test_too_many_batches_stops(self):
        pages = [para(p, 2000) for p in range(30)]
        text, pm = build(pages)
        with pytest.raises(ExtractionError) as e:
            si.prepare_paper(text, pm, 20000)
        assert "--from-note" in e.value.hint

    def test_max_chars_env(self, monkeypatch):
        monkeypatch.delenv(si.ENV_MAX_CHARS, raising=False)
        assert si.resolve_max_chars(None) == (120000, [])
        monkeypatch.setenv(si.ENV_MAX_CHARS, "60000")
        assert si.resolve_max_chars(None) == (60000, [])
        assert si.resolve_max_chars(30000) == (30000, [])
        monkeypatch.setenv(si.ENV_MAX_CHARS, "abc")
        n, warns = si.resolve_max_chars(None)
        assert n == 120000 and warns


# ── generate_slides（Zotero 書目） ───────────────────────────────────────────


class FakeSrc:
    item_key = "ABCD1234"
    title = "A long paper"
    cite_key = "Doe-2024"
    attachments = [{"key": "PDF00001"}]
    pdf_path = Path("/nonexistent/paper.pdf")
    attachment_key = "PDF00001"
    pdf_name = "paper.pdf"
    multi_pdf = False
    label = title


class FakeMaker:
    calls = []
    fail_on = None

    def __init__(self, **kw):
        pass

    def generate_prompt(self, **kw):
        FakeMaker.last_prompt = kw
        return "FINAL " + (kw.get("pdf_content") or "")

    def call_llm(self, prompt, **kw):
        FakeMaker.calls.append(prompt)
        if FakeMaker.fail_on == len(FakeMaker.calls):
            raise RuntimeError("quota exceeded")
        if prompt.startswith("FINAL"):
            return "===投影片1===\n標題：重點\n內容：\n• 一\n", "fake"
        return f"- 重點 {len(FakeMaker.calls)}", "fake"

    def parse_slides(self, out):
        return [{"title": "投影片1", "content": "標題：重點\n內容：\n• 一", "type": "content"}]

    def create_markdown(self, slides, path, **kw):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text("md", encoding="utf-8")
        return path


@pytest.fixture
def paper(monkeypatch):
    FakeMaker.calls = []
    FakeMaker.fail_on = None
    state = {"text": None, "notes": []}
    monkeypatch.setattr(smod, "SlideMaker", FakeMaker)
    monkeypatch.setattr(zmod, "resolve_zotero_source", lambda ref, client: FakeSrc())
    monkeypatch.setattr(zmod, "extract_pdf", lambda p: zmod.ExtractedPDF(*state["text"], [], []))
    monkeypatch.setattr(zmod, "save_slides_note", lambda *a, **k: state["notes"].append(a) or ("N1", False))
    monkeypatch.delenv(si.ENV_MAX_CHARS, raising=False)
    return state


def _long_paper(n_pages=12):
    pages = ["\n".join(para(f"{p}-{k}") for k in range(6)) for p in range(1, n_pages + 1)]
    return build(pages)


class TestZoteroSlides:
    def test_normal_length_single_call(self, paper, tmp_path):
        paper["text"] = build([para(i) for i in range(5)])
        res = smod.generate_slides(
            SlideRequest(zotero_item="ABCD1234", output_path=tmp_path / "s.md"), zotero_client=object()
        )
        assert len(FakeMaker.calls) == 1 and res.batches == 1
        assert FakeMaker.last_prompt["max_content_chars"] == 0   # 不截斷（長度由程式控制）
        assert FakeMaker.last_prompt["batched"] is False

    def test_long_paper_batched(self, paper, tmp_path):
        paper["text"] = _long_paper()
        events = []
        res = smod.generate_slides(
            SlideRequest(zotero_item="ABCD1234", zotero_note=True, max_chars=12000,
                         output_path=tmp_path / "s.md"),
            zotero_client=object(), progress=events.append,
        )
        n = res.batches
        assert n > 1 and len(FakeMaker.calls) == n + 1
        assert any(f"分成 {n} 批" in w for w in res.warnings)
        assert FakeMaker.last_prompt["batched"] is True
        merged = FakeMaker.last_prompt["pdf_content"]
        assert merged.index("第 1/") < merged.index(f"第 {n}/")
        assert [e.current for e in events if e.total == n] == list(range(1, n + 1))
        assert paper["notes"]   # 摘要筆記與簡報檔用同一份輸入

    def test_batch_failure_stops(self, paper, tmp_path):
        paper["text"] = _long_paper()
        FakeMaker.fail_on = 2
        out = tmp_path / "s.md"
        with pytest.raises(ProviderUnavailableError) as e:
            smod.generate_slides(
                SlideRequest(zotero_item="ABCD1234", zotero_note=True, max_chars=12000, output_path=out),
                zotero_client=object(),
            )
        assert "第 2/" in str(e.value)
        assert not out.exists() and not paper["notes"]

    def test_too_long_no_llm_call(self, paper, tmp_path):
        paper["text"] = build([para(p, 2000) for p in range(30)])
        with pytest.raises(ExtractionError):
            smod.generate_slides(
                SlideRequest(zotero_item="ABCD1234", max_chars=20000, output_path=tmp_path / "s.md"),
                zotero_client=object(),
            )
        assert FakeMaker.calls == []

    def test_scanned_pdf_no_llm_call(self, paper, tmp_path, monkeypatch):
        def scanned(p):
            raise ExtractionError("這是掃描檔，本工具只處理可直接複製文字的 PDF")
        monkeypatch.setattr(zmod, "extract_pdf", scanned)
        with pytest.raises(ExtractionError, match="掃描檔"):
            smod.generate_slides(SlideRequest(zotero_item="ABCD1234", output_path=tmp_path / "s.md"),
                                 zotero_client=object())
        assert FakeMaker.calls == []


# ── Zotero 筆記 → 簡報檔 ──────────────────────────────────────────────────────


class NoteClient:
    def __init__(self, items):
        self.items = items

    def get_item(self, key):
        from claude_lit.integrations.zotero_client import ZoteroClientError
        if key not in self.items:
            raise ZoteroClientError(f"Zotero 找不到資源：items/{key}")
        return self.items[key]


NOTES = {
    "ABCD1234": {"key": "ABCD1234", "itemType": "journalArticle", "title": "Perceptual symbol systems"},
    "NOTE0001": {"key": "NOTE0001", "itemType": "note", "parentItem": "ABCD1234", "version": 5, "tags": [],
                 "note": "<h1>我的筆記</h1><p>知覺符號是<strong>模態</strong>的。</p>"
                         "<ul><li>論點一</li><li>論點二</li></ul><pre class=\"math\">$$E=mc^2$$</pre>"},
    "NOTE0002": {"key": "NOTE0002", "itemType": "note", "parentItem": "ABCD1234", "version": 9,
                 "tags": [{"tag": zmod.SUMMARY_TAG}], "note": "<h1>簡報摘要：x</h1><p>模型寫的</p>"},
    "NOTE0003": {"key": "NOTE0003", "itemType": "note", "version": 1, "tags": [],
                 "note": "<p>獨立筆記標題</p><p>內文<img data-attachment-key=\"IMG00001\"></p>"},
    "NOTE0004": {"key": "NOTE0004", "itemType": "note", "version": 1, "tags": [], "note": "<p> </p>"},
}


class TestNotes:
    def test_html_to_text(self):
        text, images = zmod.note_html_to_text(NOTES["NOTE0001"]["note"])
        assert text == "# 我的筆記\n\n知覺符號是**模態**的。\n\n- 論點一\n- 論點二\n\n$$E=mc^2$$"
        assert images == 0

    def test_read_notes_order_and_title(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path))
        res = zmod.read_zotero_notes(["NOTE0003", "NOTE0001"], NoteClient(NOTES))
        assert res.text.index("獨立筆記標題") < res.text.index("我的筆記")
        assert res.parent_key == "ABCD1234"               # 第一個有所屬書目的筆記
        assert res.paper_count == 2                        # 獨立筆記各算一篇
        assert any("圖片" in w for w in res.warnings)

    def test_standalone_note_title(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path))
        res = zmod.read_zotero_notes(["NOTE0003"], NoteClient(NOTES))
        assert res.title == "獨立筆記標題"

    def test_generated_note_warns(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path))
        res = zmod.read_zotero_notes(["NOTE0002"], NoteClient(NOTES))
        assert any("尚未編修" in w for w in res.warnings)
        # 寫入紀錄的版本號與現在不同 → 人改過，不警告
        (tmp_path / "zotero_notes.json").write_text(
            '{"NOTE0002": {"parent": "ABCD1234", "tag": "claude-lit/summary", "version": 3}}', encoding="utf-8")
        res = zmod.read_zotero_notes(["NOTE0002"], NoteClient(NOTES))
        assert not any("尚未編修" in w for w in res.warnings)

    @pytest.mark.parametrize("ref,msg", [("ABCD1234", "不是筆記"), ("NOTE0004", "沒有文字"),
                                         ("NOTE9999", "找不到"), ("not a key", "不是 Zotero 筆記")])
    def test_bad_notes(self, ref, msg):
        with pytest.raises(ZoteroError, match=msg):
            zmod.read_zotero_notes([ref], NoteClient(NOTES))

    def test_generate_from_notes(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path))
        FakeMaker.calls = []
        FakeMaker.fail_on = None
        monkeypatch.setattr(smod, "SlideMaker", FakeMaker)
        monkeypatch.setattr(zmod, "extract_pdf", lambda p: pytest.fail("不應讀取 PDF"))
        monkeypatch.setattr(zmod, "save_slides_note", lambda *a, **k: pytest.fail("不應寫回 Zotero"))
        res = smod.generate_slides(
            SlideRequest(zotero_notes=["NOTE0001"], output_path=tmp_path / "s.md"),
            zotero_client=NoteClient(NOTES),
        )
        assert FakeMaker.last_prompt["source_type"] == "zotero_note"
        assert "論點一" in FakeMaker.last_prompt["pdf_content"]
        assert res.topic == "Perceptual symbol systems"
        assert res.zotero_source_notes == ["NOTE0001"] and res.zotero_note_key is None
        from claude_lit.api.deprecation import NOTES_SLIDES

        assert res.warnings == [NOTES_SLIDES]   # 第二輪實測 B：每次提醒內容可能超出筆記

    def test_validation(self):
        assert SlideRequest(zotero_notes=["NOTE0001"], zotero_note=True).zotero_note   # B3：可存成筆記
        with pytest.raises(ValueError):
            SlideRequest(zotero_notes=["NOTE0001"], zotero_item="ABCD1234")
        with pytest.raises(ValueError):
            SlideRequest(zotero_notes=[])
        assert SlideRequest(zotero_notes=["NOTE0001"]).from_zotero
        assert not SlideRequest(topic="x").from_zotero


def test_prompt_template_note_source():
    from claude_lit.generators import SlideMaker
    p = SlideMaker(llm_provider="ollama").generate_prompt(
        topic="t", pdf_content="筆記內容", source_type="zotero_note")
    assert "唯一來源" in p and "筆記內容" in p


def test_prompt_template_no_truncation_for_zotero():
    from claude_lit.generators import SlideMaker
    content = "x " * 50000   # 100,000 字元
    p = SlideMaker(llm_provider="ollama").generate_prompt(
        topic="t", pdf_content=content, max_content_chars=120000)
    assert content.strip() in p


@pytest.mark.parametrize("kw", [{"zotero_item": "ABCD1234"}, {"zotero_notes": ["NOTE0001"]}])
def test_render_slides_prompt_rejects_zotero(kw):
    with pytest.raises(LitWorkflowError) as e:
        render_slides_prompt(SlideRequest(**kw))
    assert "generate_slides" in str(e.value) + (e.value.hint or "")


def test_real_pdf_references_stripped_caption_kept(tmp_path):
    """實際走 extract_pdf：參考文獻之後的圖說仍送進模型"""
    from tests.unit.test_zotero import _make_pdf

    words = "The perceptual symbol theory predicts modal simulation during comprehension".split()

    def body(tag, n):
        return [(72, 720 - 14 * i, f"{tag} line {i} " + " ".join(words)) for i in range(n)]

    p2 = body("P2", 20) + [
        (72, 420, "References", 11, "F2"),
        (72, 400, "Smith, J. (2020). Something. Journal, 1, 2."),
        (72, 386, "Jones, K. (2019). Other. Journal, 3, 4."),
        (72, 90, "Figure 1. Mean reading times by condition", 7),
    ]
    pdf = tmp_path / "p.pdf"
    _make_pdf(pdf, [body("P1", 40), p2])
    ex = zmod.extract_pdf(pdf)
    paper = si.prepare_paper(ex.text, ex.page_map, 120000)
    text = paper.batches[0].text
    assert paper.references_stripped
    assert "Smith, J." not in text and "Jones, K." not in text
    assert "Figure 1. Mean reading times" in text
    assert "P2 line 19" in text


# ── PR #9 本機驗收的回歸測試 ──────────────────────────────────────────────────


class TruncatingMaker(FakeMaker):
    """每批重點在內容超過 limit 字元時回報「因輸出上限停止」。"""
    limit = 10 ** 9

    def call_llm(self, prompt, **kw):
        out = super().call_llm(prompt, **kw)
        self.last_truncated = (not prompt.startswith("FINAL")) and len(prompt) > TruncatingMaker.limit
        return out


class TestDigestTruncation:
    """驗收第 1 點：每批重點被輸出上限截斷時不可無聲遺失"""

    def test_truncated_batch_is_split_and_redone(self, paper, tmp_path, monkeypatch):
        monkeypatch.setattr(smod, "SlideMaker", TruncatingMaker)
        paper["text"] = _long_paper()
        TruncatingMaker.limit = 9000          # 整批（約 12,000 字元）會被截斷，對半後不會
        res = smod.generate_slides(
            SlideRequest(zotero_item="ABCD1234", max_chars=12000, output_path=tmp_path / "s.md"),
            zotero_client=object(),
        )
        assert any("第 1/2 部分" in c for c in FakeMaker.calls)
        assert any("第 2/2 部分" in c for c in FakeMaker.calls)
        assert len(FakeMaker.calls) > res.batches + 1
        # 被截斷的那次輸出不進合併內容，只用對半重做的兩段
        merged = FakeMaker.last_prompt["pdf_content"]
        assert "- 重點 1\n" not in merged and "- 重點 2" in merged and "- 重點 3" in merged

    def test_still_truncated_after_splits_fails_without_output(self, paper, tmp_path, monkeypatch):
        monkeypatch.setattr(smod, "SlideMaker", TruncatingMaker)
        paper["text"] = _long_paper()
        TruncatingMaker.limit = 0             # 永遠被截斷
        out = tmp_path / "s.md"
        with pytest.raises(LitWorkflowError, match="輸出上限"):
            smod.generate_slides(
                SlideRequest(zotero_item="ABCD1234", zotero_note=True, max_chars=12000, output_path=out),
                zotero_client=object(),
            )
        assert not out.exists() and not paper["notes"]

    def test_digest_max_tokens_raised(self):
        assert smod._DIGEST_MAX_TOKENS >= 16000

    @pytest.mark.parametrize("reason,expected", [
        ("MAX_TOKENS", True), ("FinishReason.MAX_TOKENS", True), ("max_tokens", True), ("length", True),
        ("STOP", False), ("end_turn", False), ("stop", False), (None, None),
    ])
    def test_stop_reason_mapping(self, reason, expected):
        from claude_lit.generators.slide_maker import _stopped_at_limit
        assert _stopped_at_limit(reason) is expected

    def test_nvidia_reports_length(self, monkeypatch):
        import claude_lit.generators.slide_maker as sm
        monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-x")
        maker = sm.SlideMaker(llm_provider="nvidia")

        class R:
            def raise_for_status(self):
                pass

            def json(self):
                return {"choices": [{"message": {"content": "半句"}, "finish_reason": "length"}]}
        monkeypatch.setattr(sm.requests, "post", lambda *a, **k: R())
        assert maker.call_nvidia("p", model="m") == "半句" and maker.last_truncated is True


class TestMergeNotTruncated:
    """驗收第 2 點：合併階段不可切掉後段批次"""

    def test_template_does_not_truncate_zotero_content(self):
        from claude_lit.generators import SlideMaker
        content = "段落 " * 40000 + "最後一批的結尾"
        p = SlideMaker(llm_provider="ollama").generate_prompt(
            topic="t", pdf_content=content, max_content_chars=0, batched=True)
        assert "最後一批的結尾" in p

    def test_merged_over_limit_fails_before_final_call(self, paper, tmp_path, monkeypatch):
        class Verbose(FakeMaker):
            def call_llm(self, prompt, **kw):
                out, prov = super().call_llm(prompt, **kw)
                return (out if prompt.startswith("FINAL") else out + " 重點" * 1100), prov
        monkeypatch.setattr(smod, "SlideMaker", Verbose)
        paper["text"] = _long_paper()
        out = tmp_path / "s.md"
        with pytest.raises(LitWorkflowError, match="無法一次合併"):
            smod.generate_slides(
                SlideRequest(zotero_item="ABCD1234", zotero_note=True, max_chars=10000, output_path=out),
                zotero_client=object(),
            )
        assert not any(c.startswith("FINAL") for c in FakeMaker.calls)
        assert not out.exists() and not paper["notes"]


class TestAppendixKept:
    """驗收第 3 點：參考文獻之後的附錄保留"""

    def test_appendix_after_references(self):
        body = para("intro", 300)
        text, pm = build([body, "Discussion ends.\nReferences\nSmith, J. (2020).",
                          "Jones, K. (2019).\nAppendix A. Stimulus list\n[appx] item one item two",
                          "[appx2] more appendix text"])
        units, stripped = si.strip_references(si.page_units(text, pm))
        out = si.render([u.main for u in units], [u.aside for u in units])
        assert stripped and "Smith" not in out and "Jones" not in out
        assert "Appendix A. Stimulus list" in out and "[appx]" in out and "[appx2]" in out
        assert "Discussion ends." in out

    def test_appendix_mention_in_reference_entry_not_heading(self):
        body = para("intro", 300)
        text, pm = build([body, "References\nSmith, J. (2020). See the appendix of the original study, pp. 1-20, for the complete list of all items used."])
        units, _ = si.strip_references(si.page_units(text, pm))
        assert "Smith" not in si.render([u.main for u in units], [])


class TestUndecodableFonts:
    """驗收第 4 點：字型無法解碼（cid）的 PDF 比照掃描檔停止"""

    def test_mostly_cid_raises(self):
        with pytest.raises(ExtractionError, match="無法解碼"):
            zmod._check_undecodable("(cid:133)(cid:72)(cid:3) " * 500 + "A few readable words.")

    def test_some_cid_warns(self):
        text = "Readable text here. " * 500 + "(cid:133)" * 300   # 約 3.4% 的字形
        assert "cid" in (zmod._check_undecodable(text) or "")
        assert zmod._check_undecodable("Readable text here. " * 500) is None

    def test_real_pdf_with_cid_text(self, tmp_path):
        from tests.unit.test_zotero import _make_pdf
        lines = [(72, 720 - 14 * i, "\\(cid:133\\)\\(cid:72\\)\\(cid:3\\)\\(cid:88\\) " * 8) for i in range(40)]
        pdf = tmp_path / "cid.pdf"
        _make_pdf(pdf, [lines, lines])
        with pytest.raises(ExtractionError, match="無法解碼"):
            zmod.extract_pdf(pdf)


class TestUndecodableShareCountsGlyphs:
    """第二輪複測：一個 (cid:N) 算一個字形，可讀正文加上少量集中的代碼只警告、不停止"""

    def test_one_code_is_one_glyph(self):
        assert zmod.undecodable_share("ab (cid:1)(cid:2)") == pytest.approx(2 / 4)
        assert zmod.undecodable_share("plain text") == 0.0

    def test_readable_paper_with_some_cid_only_warns(self):
        # 約 Boudelaa-2019 的情形：英文正文可讀，附錄的阿拉伯文例字無法解碼（舊算法約 35%）
        body = "The morphological priming effect was robust across conditions. " * 300
        appendix = ("(cid:201)(cid:202)(cid:203) " * 400)
        text = body + appendix
        assert zmod.undecodable_share(text) < zmod._CID_ERROR_SHARE
        assert "cid" in (zmod._check_undecodable(text) or "")

    def test_mostly_garbled_still_stops(self):
        text = "(cid:133)(cid:72)(cid:3)(cid:88) " * 2000 + "Readable title only. " * 20
        with pytest.raises(ExtractionError):
            zmod._check_undecodable(text)


# ── PR #9 Zotero 實測後的修正與補充需求 ───────────────────────────────────────


class MemClient(NoteClient):
    """記憶體中的 Zotero：可讀書目與筆記、建立子筆記、PATCH（帶版本號檢查）。"""

    def __init__(self, items):
        super().__init__({k: dict(v) for k, v in items.items()})
        self.n = 0

    def children(self, key, item_type=None):
        return [v for v in self.items.values()
                if v.get("parentItem") == key and (item_type is None or v.get("itemType") == item_type)]

    def create_child_note(self, parent, html, tags):
        self.n += 1
        key = f"GEN0000{self.n}"
        self.items[key] = {"key": key, "itemType": "note", "parentItem": parent, "note": html,
                           "version": 100 + self.n, "tags": [{"tag": t} for t in tags]}
        return key

    def update_note(self, key, html, version):
        if self.items[key]["version"] != version:
            return False
        self.items[key]["note"] = html
        self.items[key]["version"] += 1
        return True


PAPERS = {
    **NOTES,
    "BOCA2022": {"key": "BOCA2022", "itemType": "journalArticle", "title": "Visual imagery and reading",
                 "date": "2022", "creators": [{"creatorType": "author", "lastName": "Bocanegra"},
                                              {"creatorType": "author", "lastName": "Poletiek"},
                                              {"creatorType": "author", "lastName": "Zwaan"}]},
    "IWAN2026": {"key": "IWAN2026", "itemType": "journalArticle", "title": "Embodied numbers",
                 "date": "2026-01", "creators": [{"creatorType": "author", "lastName": "Iwan"}]},
    "NOTEBOC1": {"key": "NOTEBOC1", "itemType": "note", "parentItem": "BOCA2022", "version": 3, "tags": [],
                 "note": "<h1>畫線</h1><p>Bocanegra 的重點</p>"},
    "NOTEBOC2": {"key": "NOTEBOC2", "itemType": "note", "parentItem": "BOCA2022", "version": 3, "tags": [],
                 "note": "<p>Bocanegra 的第二則</p>"},
    "NOTEIWA1": {"key": "NOTEIWA1", "itemType": "note", "parentItem": "IWAN2026", "version": 3, "tags": [],
                 "note": "<h1>摘要</h1><p>Iwan 的重點</p>"},
}


class TestMultiPaperNotes:
    """A1：多篇論文的筆記合併時每一篇都要涵蓋"""

    def test_sources_labelled_and_grouped(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path))
        res = zmod.read_zotero_notes(["NOTEBOC1", "NOTEIWA1", "NOTEBOC2"], NoteClient(PAPERS))
        assert res.paper_count == 2 and res.multi_paper
        assert "Bocanegra et al. (2022). Visual imagery and reading" in res.title
        assert "Iwan (2026). Embodied numbers" in res.title
        t = res.text
        assert t.index("# 論文 1：Bocanegra et al. (2022)") < t.index("Bocanegra 的重點") \
            < t.index("Bocanegra 的第二則") < t.index("# 論文 2：Iwan (2026)") < t.index("Iwan 的重點")
        assert res.parent_key == "BOCA2022"

    def test_same_paper_unchanged(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path))
        res = zmod.read_zotero_notes(["NOTEBOC1", "NOTEBOC2"], NoteClient(PAPERS))
        assert res.paper_count == 1 and res.title == "Visual imagery and reading"
        assert "# 論文" not in res.text

    def test_prompt_requires_every_paper(self):
        from claude_lit.generators import SlideMaker
        mk = SlideMaker(llm_provider="ollama")
        multi = mk.generate_prompt(topic="t", pdf_content="x", source_type="zotero_note", paper_count=2)
        single = mk.generate_prompt(topic="t", pdf_content="x", source_type="zotero_note")
        assert "每一篇都要有自己的投影片" in multi and "每一篇都要有自己的投影片" not in single

    def test_generate_passes_paper_count(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path))
        FakeMaker.calls = []
        FakeMaker.fail_on = None
        monkeypatch.setattr(smod, "SlideMaker", FakeMaker)
        smod.generate_slides(SlideRequest(zotero_notes=["NOTEBOC1", "NOTEIWA1"], output_path=tmp_path / "s.md"),
                             zotero_client=NoteClient(PAPERS))
        assert FakeMaker.last_prompt["paper_count"] == 2


class TestClosingSlides:
    """B1：去除 Q&A、致謝、提問等結尾頁"""

    @staticmethod
    def _s(title):
        return {"title": "投影片9", "content": f"標題：{title}\n內容：\n• x", "type": "content"}

    @pytest.mark.parametrize("title", ["Journal Club 綜合討論與提問", "Q&A", "謝謝聆聽", "Thank You",
                                       "Questions?", "待討論問題", "致謝"])
    def test_closing_removed(self, title):
        assert len(smod.drop_closing_slides([self._s("結論"), self._s(title)])) == 1

    @pytest.mark.parametrize("title", ["綜合討論", "研究限制與未來方向", "Open Questions and Limitations",
                                       "Endogenous attention"])
    def test_content_kept(self, title):
        assert len(smod.drop_closing_slides([self._s("結論"), self._s(title)])) == 2

    def test_markdown_has_no_thank_you(self, tmp_path):
        from claude_lit.generators import SlideMaker
        mk = SlideMaker(llm_provider="ollama")
        out = mk.create_markdown([self._s("結論")], str(tmp_path / "s.md"), title="t")
        text = Path(out).read_text(encoding="utf-8")
        assert "Thank You" not in text and "結論" in text
        assert not text.rstrip().endswith("---")

    def test_prompt_forbids_closing(self):
        from claude_lit.generators import SlideMaker
        p = SlideMaker(llm_provider="ollama").generate_prompt(topic="t", pdf_content="x")
        assert "不要**加入 Q&A" in p


class TestComprehensiveDefault:
    """B2：預設最詳細，輸出上限足夠"""

    def test_defaults(self):
        assert SlideRequest(zotero_item="ABCD1234").detail.value == "comprehensive"

    def test_max_tokens(self):
        assert smod._compute_max_tokens(15, "comprehensive") > 16000
        assert smod._compute_max_tokens(30, "comprehensive") == smod._MAX_TOKENS_CAP >= 32000

    def test_bullets_match_style_description(self):
        from claude_lit.generators import SlideMaker
        p = SlideMaker(llm_provider="ollama").generate_prompt(topic="t", detail_level="comprehensive")
        assert "[重點8" in p and "6-8" in p


class TestNotesSlidesSaved:
    """B3：筆記轉簡報也存成 Zotero 筆記（獨立標籤，不覆寫摘要與來源筆記）"""

    SLIDES = [{"title": "投影片1", "content": "標題：重點\n內容：\n• 一", "type": "content"}]

    def _save(self, client, keys):
        notes = zmod.read_zotero_notes(keys, client)
        return zmod.save_notes_slides_note(client, notes, notes.title, self.SLIDES, provider="fake")

    def test_saved_under_first_parent_with_sources(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path))
        c = MemClient(PAPERS)
        key, updated, warn = self._save(c, ["NOTE0003", "NOTEIWA1", "NOTEBOC1"])
        note = c.items[key]
        assert not updated and warn is None
        assert note["parentItem"] == "IWAN2026"            # 第一則是獨立筆記 → 第一個有書目的
        assert note["tags"] == [{"tag": zmod.NOTES_SLIDES_TAG}]
        assert "來源筆記" in note["note"] and "NOTEBOC1" in note["note"] and "Iwan (2026)" in note["note"]

    def test_overwrite_only_same_sources_unedited(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path))
        c = MemClient(PAPERS)
        before = {k: dict(v) for k, v in c.items.items()}
        k1, _, _ = self._save(c, ["NOTEBOC1", "NOTEBOC2"])
        k2, up2, _ = self._save(c, ["NOTEBOC1", "NOTEBOC2"])
        assert (k2, up2) == (k1, True)                     # 同來源、未編修 → 覆寫
        k3, up3, _ = self._save(c, ["NOTEBOC1"])
        assert k3 != k1 and not up3                        # 來源不同 → 另建
        c.items[k1]["note"] += "<p>我的補充</p>"
        c.items[k1]["version"] += 1
        k4, up4, _ = self._save(c, ["NOTEBOC1", "NOTEBOC2"])
        assert k4 not in (k1, k3) and not up4              # 人改過 → 另建
        for k, v in before.items():                        # 來源筆記與其他筆記都沒被動到
            assert c.items[k] == v

    def test_summary_note_not_overwritten(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path))
        c = MemClient(PAPERS)
        sk, _ = zmod.upsert_generated_note(c, "BOCA2022", "<p>摘要</p>", zmod.SUMMARY_TAG)
        self._save(c, ["NOTEBOC1"])
        self._save(c, ["NOTEBOC1"])
        assert c.items[sk]["note"] == "<p>摘要</p>"

    def test_generated_notes_slides_warns_as_source(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path))
        c = MemClient(PAPERS)
        k, _, _ = self._save(c, ["NOTEBOC1"])
        res = zmod.read_zotero_notes([k], c)
        assert any("尚未編修" in w for w in res.warnings)
        # 以它為來源再產生一次：不會覆寫來源筆記本身
        k2, updated, _ = self._save(c, [k])
        assert k2 != k and not updated

    def test_standalone_only_no_write(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path))
        c = MemClient(PAPERS)
        key, updated, warn = self._save(c, ["NOTE0003"])
        assert key is None and "只產生簡報檔" in warn

    def test_generate_slides_writes_note(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CLAUDE_LIT_STATE_DIR", str(tmp_path))
        FakeMaker.calls = []
        FakeMaker.fail_on = None
        monkeypatch.setattr(smod, "SlideMaker", FakeMaker)
        c = MemClient(PAPERS)
        res = smod.generate_slides(
            SlideRequest(zotero_notes=["NOTEBOC1"], zotero_note=True, output_path=tmp_path / "s.md"),
            zotero_client=c,
        )
        assert res.zotero_note_key and res.zotero_item_key == "BOCA2022"
        assert c.items[res.zotero_note_key]["tags"] == [{"tag": zmod.NOTES_SLIDES_TAG}]
