# -*- coding: utf-8 -*-
"""筆記轉摘要：只根據使用者的 Zotero 筆記寫摘要，每個重點附逐字引文。

讀者用這份摘要確認「自己畫的線是否正確呈現對文獻的理解」，所以：

- 來源只有選取的 Zotero 筆記（「從注釋新增筆記」產生的畫線引文、讀者自己寫的段落），不讀 PDF
- 重點數量隨摘錄多寡，不受簡報張數或詳細程度影響；摘錄沒涵蓋的部分只列為「尚未畫線」
- 每個重點的引文逐字比對來源筆記（沿用 grounding checker）；對不上的重點捨棄並計入警告，
  全數捨棄時報錯、不寫筆記
- 「我的註解」由程式從來源筆記原樣附上，不經模型

呈現（print）不在此層；進度以 ProgressEvent 回報。
"""

import html
import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import unquote

from jinja2 import Template

from claude_lit.checkers.grounding_checker import ground_card
from claude_lit.resource_loader import resolve_resource

from .errors import ExtractionError, LLMGenerationError, ProviderUnavailableError
from .models import (
    NotesSummaryRequest,
    NotesSummaryResult,
    SummaryComparison,
    SummaryPoint,
    SummaryQuote,
)
from .progress import ProgressCallback, ProgressEvent

logger = logging.getLogger("claude_lit_workflow.api.notes_summary")

NOTE_HEADING = "摘要（由筆記產生）"
_MAX_CHARS = 120000
_MAX_TOKENS = 16000          # Gemini 2.5 的思考 token 也計入上限
_MAX_POINTS = 20             # 依主題歸納的重點數上限（約為摘錄數的三分之一）
_MIN_QUOTE_CHARS = 8         # 引文去空白後的最短長度（中文 4 字）
_MIN_QUOTE_CJK = 4
_UNCOVERED_MAX_CJK = 16      # 「尚未畫線」只收短詞（中文 16 字、英文 6 詞內）；超過視為模型描述內容，捨棄
_UNCOVERED_MAX_WORDS = 6
_CJK = re.compile(r"[㐀-鿿豈-﫿]")
_ILLEGAL_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


# ── 解析來源筆記 ────────────────────────────────────────────────────────────

@dataclass
class Excerpt:
    """一則摘錄：畫線原文（附讀者註解）或讀者自己寫的一段筆記。"""

    quote: str
    kind: str                 # highlight（畫線）／note（讀者自己寫的段落）／ai（本工具產生的筆記段落）
    page: Optional[str]
    comment: str
    source: str               # 出處標籤：作者 (年份). 題名
    note_key: str
    paper: str                # 分組用：書目 key（獨立筆記為筆記 key）
    short: str = ""           # 短出處：作者 (年份)
    ann_key: Optional[str] = None


_BLOCKS = {"p", "li", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6", "pre", "div", "td", "th"}
_MARKS = ("highlight", "underline")
_PAGE_IN_CITATION = re.compile(r"\bp{1,2}\.\s*([\w\-–]+)")
_QUOTE_MARKS = "“”\"「」『』‘’'"


class _ExcerptParser(HTMLParser):
    """Zotero 筆記 HTML → 區塊列表：每塊記錄畫線片段、引用（頁碼）、其餘文字。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks: List[Dict[str, Any]] = []
        self.cur: Optional[Dict[str, Any]] = None
        self.stack: List[str] = []        # 目前所在的特殊 span：mark / citation / other
        self.images = 0

    def _new(self, tag: str):
        self._flush()
        self.cur = {"tag": tag, "marks": [], "pages": [], "text": [], "mark_open": None}

    def _flush(self):
        if self.cur is not None:
            self.blocks.append(self.cur)
        self.cur = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in _BLOCKS:
            if tag == "div" and self.cur is None:
                return                      # 外層 div（data-schema-version）不算一塊
            self._new(tag)
            return
        if tag == "br" and self.cur is not None:
            self._target().append("\n")
            return
        if tag == "img":
            self.images += 1
            return
        if tag != "span":
            self.stack.append("other")
            return
        cls = (a.get("class") or "").split()
        if self.cur is None:
            self._new("p")
        if any(c in _MARKS for c in cls):
            page = key = None
            raw = a.get("data-annotation")
            if raw:
                try:
                    data = json.loads(unquote(raw))
                    page, key = data.get("pageLabel"), data.get("annotationKey")
                except (ValueError, AttributeError):
                    pass
            self.cur["marks"].append({"text": [], "page": page, "key": key})
            self.cur["mark_open"] = len(self.cur["marks"]) - 1
            self.stack.append("mark")
        elif "citation" in cls:
            self.stack.append("citation")
        else:
            self.stack.append("other")

    def handle_endtag(self, tag):
        if tag in _BLOCKS:
            if tag == "div" and self.cur is None:
                return
            self._flush()
            return
        if tag == "span" or (tag not in ("br", "img") and self.stack):
            kind = self.stack.pop() if self.stack else None
            if kind == "mark" and self.cur is not None:
                self.cur["mark_open"] = None

    def _target(self) -> List[str]:
        if "citation" in self.stack:
            return self.cur["pages"]
        if self.cur["mark_open"] is not None:
            return self.cur["marks"][self.cur["mark_open"]]["text"]
        return self.cur["text"]

    def handle_data(self, data):
        if self.cur is None:
            if not data.strip():
                return
            self._new("p")
        self._target().append(data)

    def close(self):
        super().close()
        self._flush()


def _clean(text: str) -> str:
    return re.sub(r"[ \t\r\f\v]+", " ", re.sub(r"\s*\n\s*", "\n", text)).strip()


def _strip_quote_marks(text: str) -> str:
    text = text.strip()
    while len(text) >= 2 and text[0] in _QUOTE_MARKS and text[-1] in _QUOTE_MARKS:
        text = text[1:-1].strip()
    return text


def _citation_page(parts: List[str]) -> Optional[str]:
    m = _PAGE_IN_CITATION.search("".join(parts))
    return m.group(1) if m else None


CommentLookup = Callable[[str], Optional[str]]


def parse_note_excerpts(note_html: str, *, source: str, note_key: str, paper: str, short: str = "",
                        generated: bool = False, comment_of: Optional[CommentLookup] = None,
                        ) -> Tuple[List[Excerpt], Dict[str, int]]:
    """Zotero 筆記 → 摘錄列表；回傳 (摘錄, 統計 {images, unresolved})。

    - 「從注釋新增筆記」：`<p><span class="highlight" data-annotation=…>“原文”</span>
      <span class="citation">(作者, 年, p. N)</span></p>`，讀者註解在同一段引用之後，或（Zotero 10）
      另成緊接的段落。註解以 `data-annotation` 的 annotationKey 向 Zotero 取 annotationComment 判斷
      （comment_of）：有註解時，緊接的段落（行數同註解）是它的註解，文字以筆記內的為準；沒有註解時，
      之後的段落是讀者獨立寫的筆記；查不到標注時，退回把緊接的段落都當成註解。
    - 不能對應到畫線的段落：讀者自己寫的筆記（generated=True 時為 AI 摘要），整段當引文；有引用才標頁碼
    - 標題（h1–h6）只是筆記結構，不算摘錄
    """
    parser = _ExcerptParser()
    parser.feed(note_html or "")
    parser.close()
    out: List[Excerpt] = []
    stats = {"images": parser.images, "unresolved": 0}
    pending: Optional[Dict[str, Any]] = None     # 等待註解段落的畫線：{"idx", "left"}；left=None 為相鄰模式
    plain_kind = "ai" if generated else "note"
    for b in parser.blocks:
        if re.fullmatch(r"h[1-6]", b["tag"]):
            pending = None
            continue
        text = _clean("".join(b["text"]))
        text = re.sub(r"^[\s()（）]+$", "", text)
        cite_page = _citation_page(b["pages"])
        marks = [m for m in b["marks"] if _clean("".join(m["text"]))]
        if marks:
            pending = None
            for i, m in enumerate(marks):
                out.append(Excerpt(
                    quote=_strip_quote_marks(_clean("".join(m["text"]))),
                    kind="highlight",
                    page=m["page"] or cite_page,
                    comment=text if i == len(marks) - 1 else "",
                    source=source, note_key=note_key, paper=paper, short=short, ann_key=m.get("key"),
                ))
            last = out[-1]
            if last.comment:
                continue                          # 註解在同一段
            known = comment_of(last.ann_key) if (comment_of and last.ann_key) else None
            if known is None:
                stats["unresolved"] += 1
                pending = {"idx": len(out) - 1, "left": None}
            elif known.strip():
                lines = [ln for ln in known.splitlines() if ln.strip()]
                pending = {"idx": len(out) - 1, "left": max(len(lines), 1)}
            continue
        if not text:
            continue
        if pending is not None:
            ex = out[pending["idx"]]
            ex.comment = f"{ex.comment}\n{text}" if ex.comment else text
            if pending["left"] is not None:
                pending["left"] -= max(len([ln for ln in text.splitlines() if ln.strip()]), 1)
                if pending["left"] <= 0:
                    pending = None
            continue
        out.append(Excerpt(quote=text, kind=plain_kind, page=cite_page, comment="",
                           source=source, note_key=note_key, paper=paper, short=short))
    return [e for e in out if e.quote], stats


# ── 模型輸出解析 ────────────────────────────────────────────────────────────

_SECTION = re.compile(r"^[ \t>*#]*===[ \t]*(重點|比較|尚未畫線)[^=\n]*===[ \t*]*$", re.MULTILINE)
_FIELD = re.compile(r"^[ \t>*\-•]*\**[ \t]*(引文|轉述|依據|比較)[ \t]*\**[ \t]*[：:]\**[ \t]*", re.MULTILINE)


def _fields(block: str) -> List[Tuple[str, str]]:
    matches = list(_FIELD.finditer(block))
    out = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(block)
        out.append((m.group(1), block[m.end():end].strip()))
    return out


def parse_summary_output(text: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    """回傳 (重點 [{quotes, paraphrase}], 比較 [{basis, text}], 尚未畫線 [短詞])。"""
    points, comps, uncovered = [], [], []
    matches = list(_SECTION.finditer(text or ""))
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        block = text[m.end():end].strip()
        kind = m.group(1)
        if kind == "重點":
            fields = _fields(block)
            quotes = [_strip_quote_marks(v) for k, v in fields if k == "引文" and v.strip()]
            para = "\n".join(v for k, v in fields if k == "轉述").strip()
            if quotes or para:
                points.append({"quotes": quotes, "paraphrase": para})
        elif kind == "比較":
            fields = _fields(block)
            basis: List[int] = []
            cur_text = None
            for k, v in fields:
                if k == "依據":
                    if cur_text is not None:
                        comps.append({"basis": basis, "text": cur_text})
                        basis, cur_text = [], None
                    basis = [int(n) for n in re.findall(r"\d+", v)]
                elif k == "比較":
                    cur_text = v
            if cur_text is not None:
                comps.append({"basis": basis, "text": cur_text})
        else:
            for line in block.splitlines():
                term = re.sub(r"^[\s\-*•·\d.、)]+", "", line).strip().strip("「」\"")
                if term and term not in ("無", "None", "none", "N/A"):
                    uncovered.append(term)
    return points, comps, uncovered


# ── 逐字比對 ────────────────────────────────────────────────────────────────

def _long_enough(quote: str) -> bool:
    squashed = re.sub(r"\s+", "", quote)
    if _CJK.search(squashed):
        return len(squashed) >= _MIN_QUOTE_CJK
    return len(squashed) >= _MIN_QUOTE_CHARS


def ground_quote(quote: str, excerpts: List[Excerpt], corpus: str, starts: List[int]
                 ) -> Optional[Tuple[str, int]]:
    """引文 → (來源原文 span, 摘錄索引)；定位不到（含中文無法驗證）回傳 None。

    容許空白、換行連字與引號差異，以及少量字元差異（grounding checker 的 DRIFTED_MINOR）；
    回傳的是來源筆記中的原文，不是模型寫的版本。
    """
    if not _long_enough(quote):
        return None
    g = ground_card(quote, corpus)
    if g.disposition != "keep" or not g.char_offset:
        return None
    s0, s1 = g.char_offset
    from bisect import bisect_right

    idx = max(bisect_right(starts, s0) - 1, 0)
    e_end = starts[idx] + len(excerpts[idx].quote)
    span = corpus[s0:min(s1, e_end)]                # 不跨到下一則摘錄
    span = re.sub(r"\s+", " ", span).strip()
    if not _long_enough(span):
        return None
    return span, idx


def _short_term(term: str) -> bool:
    if _CJK.search(term):
        return len(re.sub(r"\s+", "", term)) <= _UNCOVERED_MAX_CJK
    return len(term.split()) <= _UNCOVERED_MAX_WORDS


def _corpus(excerpts: List[Excerpt]) -> Tuple[str, List[int]]:
    starts, parts, pos = [], [], 0
    for e in excerpts:
        starts.append(pos)
        parts.append(e.quote)
        pos += len(e.quote) + 2
    return "\n\n".join(parts), starts


# ── 輸出 ────────────────────────────────────────────────────────────────────

_KIND_LABEL = {"note": "讀者筆記", "ai": "AI 摘要"}


def _cite(q: SummaryQuote, section_paper: Optional[str]) -> str:
    """引文出處：已依論文分段時只標頁碼；引文屬於別篇時加「作者 (年份)」。"""
    bits = []
    if section_paper is None or q.paper != section_paper:
        if q.short:
            bits.append(q.short)
    if q.page:
        bits.append(f"p. {q.page}")
    if q.kind in _KIND_LABEL:
        bits.append(_KIND_LABEL[q.kind])
    return "（" + "，".join(bits) + "）" if bits else ""


def _grouped(points: List[SummaryPoint], papers: List[Tuple[str, str]]) -> List[Tuple[str, str, List[SummaryPoint]]]:
    """依論文分組：回傳 [(書目 key, 標題, 重點)]，順序同來源。"""
    groups: Dict[str, List[SummaryPoint]] = {}
    for p in points:
        groups.setdefault(p.paper, []).append(p)
    label = dict(papers)
    ordered = [k for k, _ in papers if k in groups] + [k for k in groups if k not in label]
    return [(k, label.get(k, k), groups[k]) for k in ordered]


def _basis_text(c: SummaryComparison, points: List[SummaryPoint]) -> str:
    short = {p.number: p.quotes[0].short for p in points}
    return "、".join(f"重點 {n}（{short[n]}）" if short.get(n) else f"重點 {n}" for n in c.basis)


def summary_markdown(result: NotesSummaryResult, papers: List[Tuple[str, str]],
                     sources: List[Tuple[str, str]], date: str) -> str:
    multi = len(papers) > 1
    lines = [f"# {NOTE_HEADING}：{result.topic}", "",
             f"> 產生於 {date}（{result.provider_used}）。重點由模型歸納與轉述；引文已逐字比對來源筆記，"
             "「我的註解」由程式原樣附上。請對照引文確認轉述是否正確。", ""]
    for key, label, pts in _grouped(result.points, papers):
        section = key if multi else None
        if multi:
            lines += [f"## {label}", ""]
        for p in pts:
            lines += [f"**{p.number}.** {p.paraphrase}", ""]
            for q in p.quotes:
                lines += [f"> 「{q.text}」{_cite(q, section or q.paper)}", ""]
                if q.comment:
                    lines += ["- 我的註解：" + q.comment.replace("\n", "\n  "), ""]
    if multi:
        lines += ["## 比較", ""]
        if result.comparisons:
            lines += [f"- {c.text}（依據：{_basis_text(c, result.points)}）" for c in result.comparisons]
        else:
            lines.append("沒有可比較的重點（沒有同時依據兩篇以上論文、且引文都通過比對的比較）。")
        lines.append("")
    if result.unused:
        lines += ["## 其他畫線與註解", "", "模型沒有採用、由程式原樣列出：", ""]
        for q in result.unused:
            lines.append(f"- 「{q.text}」{_cite(q, None if multi else q.paper)}")
            if q.comment:
                lines.append("  - 我的註解：" + q.comment.replace("\n", "\n    "))
        lines.append("")
    if result.uncovered:
        lines += ["## 尚未畫線", "", *[f"- {u}" for u in result.uncovered], ""]
    lines += ["## 來源筆記", "", *[f"- {label}（筆記 {key}）" for key, label in sources], ""]
    return "\n".join(lines)


def summary_html(result: NotesSummaryResult, papers: List[Tuple[str, str]],
                 sources: List[Tuple[str, str]], date: str) -> str:
    multi = len(papers) > 1
    e = html.escape

    def comment_html(c: str) -> str:
        return "<p>我的註解：" + "<br>".join(e(x) for x in c.split("\n")) + "</p>"

    out = [f"<h1>{e(NOTE_HEADING)}：{e(result.topic)}</h1>",
           f"<p><em>產生於 {e(date)}（{e(result.provider_used)}）。重點由模型歸納與轉述；引文已逐字比對來源筆記，"
           "「我的註解」由程式原樣附上。請對照引文確認轉述是否正確。</em></p>"]
    for key, label, pts in _grouped(result.points, papers):
        section = key if multi else None
        if multi:
            out.append(f"<h2>{e(label)}</h2>")
        for p in pts:
            out.append(f"<p><strong>{p.number}.</strong> {e(p.paraphrase)}</p>")
            for q in p.quotes:
                out.append(f"<blockquote><p>「{e(q.text)}」{e(_cite(q, section or q.paper))}</p></blockquote>")
                if q.comment:
                    out.append(comment_html(q.comment))
    if multi:
        if result.comparisons:
            items = "".join(f"<li>{e(c.text)}（依據：{e(_basis_text(c, result.points))}）</li>"
                            for c in result.comparisons)
            out.append(f"<h2>比較</h2>\n<ul>{items}</ul>")
        else:
            out.append("<h2>比較</h2>\n<p>沒有可比較的重點（沒有同時依據兩篇以上論文、且引文都通過比對的比較）。</p>")
    if result.unused:
        items = "".join(
            f"<li>「{e(q.text)}」{e(_cite(q, None if multi else q.paper))}"
            + (f"<br>我的註解：{'<br>'.join(e(x) for x in q.comment.split(chr(10)))}" if q.comment else "")
            + "</li>"
            for q in result.unused)
        out.append(f"<h2>其他畫線與註解</h2>\n<p>模型沒有採用、由程式原樣列出：</p>\n<ul>{items}</ul>")
    if result.uncovered:
        out.append("<h2>尚未畫線</h2>\n<ul>" + "".join(f"<li>{e(u)}</li>" for u in result.uncovered) + "</ul>")
    out.append("<h2>來源筆記</h2>\n<ul>" + "".join(
        f"<li>{e(label)}（筆記 {e(key)}）</li>" for key, label in sources) + "</ul>")
    return "\n".join(out)


def _safe_filename(name: str, max_len: int = 80) -> str:
    return _ILLEGAL_FILENAME_CHARS.sub("_", name).strip(". ")[:max_len] or "notes_summary"


def _short_label(label: str) -> str:
    """「作者 (年份). 題名」→「作者 (年份)」；沒有年份時用整個標籤。"""
    m = re.match(r"^(.*?\(\d{4}[a-z]?\))\.\s", label)
    return m.group(1) if m else label


def _quote_of(ex: "Excerpt", text: Optional[str] = None) -> SummaryQuote:
    return SummaryQuote(text=text or ex.quote, source=ex.source, page=ex.page, kind=ex.kind,
                        note_key=ex.note_key, comment=ex.comment, short=ex.short, paper=ex.paper)


# ── 主流程 ──────────────────────────────────────────────────────────────────

def _zotero_client():
    from claude_lit.integrations.zotero_client import ZoteroClient

    return ZoteroClient()


_DATA_ANNOTATION = re.compile(r'data-annotation="([^"]+)"')


def annotation_keys(note_html: str) -> List[str]:
    """筆記 HTML 中所有畫線的 annotationKey（依出現順序、不重複）。"""
    keys = []
    for raw in _DATA_ANNOTATION.findall(note_html or ""):
        try:
            key = json.loads(unquote(html.unescape(raw))).get("annotationKey")
        except (ValueError, AttributeError):
            continue
        if key and key not in keys:
            keys.append(key)
    return keys


def _comment_lookup(client, prefetch: Optional[List[str]] = None) -> CommentLookup:
    """annotationKey → annotationComment（純文字）；查不到或不是標注時回傳 None。

    prefetch 的標注先以 `get_items` 批次查詢（每批 50 筆），批次查不到的再逐筆查。
    """
    from .zotero import _strip_html

    cache: Dict[str, Optional[str]] = {}
    if prefetch and hasattr(client, "get_items"):
        try:
            for item in client.get_items(prefetch, item_type="annotation"):
                if item.get("itemType") == "annotation" and item.get("key"):
                    cache[item["key"]] = _strip_html(item.get("annotationComment") or "")
        except Exception as e:  # noqa: BLE001 — 批次失敗就逐筆查
            logger.info("批次查詢標注失敗，改逐筆查詢：%s", e)

    def lookup(key: str) -> Optional[str]:
        if key not in cache:
            try:
                item = client.get_item(key)
            except Exception:  # noqa: BLE001 — 查不到就退回相鄰段落判斷
                item = None
            if not item or item.get("itemType") != "annotation":
                cache[key] = None
            else:
                cache[key] = _strip_html(item.get("annotationComment") or "")
        return cache[key]

    return lookup


def generate_notes_summary(
    request: NotesSummaryRequest,
    *,
    progress: Optional[ProgressCallback] = None,
    client=None,
    llm=None,
) -> NotesSummaryResult:
    """筆記轉摘要。

    Args:
        client: 可注入的 ZoteroClient（測試用）
        llm: 可注入的 LLM 物件（需有 call_llm 與 last_truncated），測試用

    Raises:
        ZoteroError / ExtractionError / ProviderUnavailableError / LLMGenerationError
    """
    from .zotero import NOTES_SLIDES_TAG, read_zotero_notes, upsert_generated_note

    emit = progress or (lambda _e: None)
    emit(ProgressEvent(stage="extract", message="正在讀取 Zotero 筆記..."))
    client = client or _zotero_client()
    notes = read_zotero_notes(request.zotero_notes, client)
    warnings = [w for w in notes.warnings if "圖片" not in w]

    lookup = _comment_lookup(client, [k for s in notes.sources for k in annotation_keys(s.html)])
    groups: Dict[str, List[Excerpt]] = {}
    order: List[str] = []
    images = unresolved = 0
    for s in notes.sources:
        group = s.parent_key or s.key
        ex, stats = parse_note_excerpts(
            s.html, source=s.label, short=_short_label(s.label), note_key=s.key, paper=group,
            generated=s.generated, comment_of=lookup,
        )
        images += stats["images"]
        unresolved += stats["unresolved"]
        if group not in groups:
            groups[group] = []
            order.append(group)
        groups[group].extend(ex)
    label_of = {s.parent_key or s.key: s.label for s in reversed(notes.sources)}
    excerpts: List[Excerpt] = []
    papers: List[Tuple[str, str]] = []
    for g in order:
        excerpts.extend(groups[g])
        if groups[g]:
            papers.append((g, label_of[g]))
    if images:
        warnings.append(f"來源筆記含 {images} 張圖片（如圖片畫線），無法讀取，摘要不含圖片內容")
    if unresolved:
        warnings.append(f"{unresolved} 條畫線查不到對應的 Zotero 標注，改以緊接的段落判斷註解")
    if not excerpts:
        raise ExtractionError(
            "選取的筆記沒有可用的摘錄（畫線引文或自己寫的段落）",
            hint="請在 Zotero 用「從注釋新增筆記」建立含畫線的筆記，或在筆記中寫下內容後再試",
        )
    total_chars = sum(len(e.quote) + len(e.comment) for e in excerpts)
    if total_chars > _MAX_CHARS:
        raise ExtractionError(
            f"筆記摘錄合計 {total_chars:,} 字元，超過單次上限 {_MAX_CHARS:,}",
            hint="請少選幾則筆記後重試",
        )
    paper_count = len(papers) or 1

    emit(ProgressEvent(stage="prompt", message="正在渲染提示詞..."))
    template = Template(
        resolve_resource("templates/prompts/notes_summary_template.jinja2").read_text(encoding="utf-8")
    )
    prompt = template.render(
        excerpts=[{"source": e.short or e.source, "page": e.page, "kind": e.kind, "quote": e.quote,
                   "comment": e.comment} for e in excerpts],
        paper_count=paper_count,
        max_points=min(max(len(excerpts) // 3, 1), _MAX_POINTS),
        language=request.language.value,
        custom_requirements=request.custom_requirements,
    )

    emit(ProgressEvent(stage="llm", message=f"正在根據 {len(excerpts)} 則摘錄撰寫摘要..."))
    if llm is None:
        from claude_lit.generators import SlideMaker

        llm = SlideMaker(llm_provider=request.provider, selection_strategy=request.selection_strategy)
    try:
        output, provider = llm.call_llm(prompt, model=request.model, max_tokens=_MAX_TOKENS,
                                        task_type="slides")
    except RuntimeError as e:
        raise ProviderUnavailableError(
            f"LLM 呼叫失敗：{e}；未產生檔案，也未寫入 Zotero",
            hint="執行 uv run setup 檢查 LLM 供應商設定",
        ) from e
    if getattr(llm, "last_truncated", None):
        raise LLMGenerationError(
            "摘要輸出達到模型的輸出上限，內容不完整；未產生檔案，也未寫入 Zotero",
            hint="請少選幾則筆記，或換輸出上限較大的模型後重試",
        )

    emit(ProgressEvent(stage="parse", message="正在逐字比對引文..."))
    raw_points, raw_comps, raw_uncovered = parse_summary_output(output)
    if not raw_points:
        logger.info("LLM 原始輸出（前 800 字元）：%s", (output or "")[:800])
        raise LLMGenerationError(
            "無法解析摘要（模型輸出不含 ===重點=== 區塊）；未產生檔案，也未寫入 Zotero",
            hint="請更換模型後重試",
        )

    corpus, starts = _corpus(excerpts)
    points: List[SummaryPoint] = []
    renumber: Dict[int, int] = {}
    used: set = set()
    dropped = dropped_quotes = 0
    for i, rp in enumerate(raw_points, 1):
        quotes: List[SummaryQuote] = []
        seen = set()
        idxs = []
        for q in rp["quotes"]:
            hit = ground_quote(q, excerpts, corpus, starts)
            if hit is None:
                dropped_quotes += 1
                continue
            span, idx = hit
            if span in seen:
                continue
            seen.add(span)
            quote = _quote_of(excerpts[idx], span)
            if idx in idxs:
                quote.comment = ""             # 同一則摘錄的註解只附一次
            idxs.append(idx)
            quotes.append(quote)
        if not quotes or not rp["paraphrase"]:
            dropped += 1
            continue
        used.update(idxs)
        number = len(points) + 1
        renumber[i] = number
        points.append(SummaryPoint(number=number, paraphrase=rp["paraphrase"], quotes=quotes,
                                   paper=quotes[0].paper))
    if dropped:
        warnings.append(f"{dropped} 個重點的引文對不上來源筆記（或缺少轉述），已捨棄")
    if dropped_quotes and dropped_quotes > dropped:
        warnings.append(f"另有 {dropped_quotes - dropped} 段引文對不上來源筆記，已從保留的重點中移除")
    if not points:
        logger.info("LLM 原始輸出（前 800 字元）：%s", (output or "")[:800])
        raise LLMGenerationError(
            f"{len(raw_points)} 個重點的引文都對不上來源筆記，已全數捨棄；未產生檔案，也未寫入 Zotero",
            hint="模型可能改寫了引文；請重試或換較強的模型",
        )
    unused = [_quote_of(excerpts[i]) for i in range(len(excerpts)) if i not in used]

    comparisons: List[SummaryComparison] = []
    no_comparison = False
    if paper_count > 1:
        paper_of = {p.number: {q.paper for q in p.quotes} for p in points}
        dropped_comps = single = 0
        for c in raw_comps:
            basis = [renumber.get(n) for n in c["basis"]]
            if not c["text"] or not basis or None in basis:
                dropped_comps += 1
                continue
            covered = set().union(*(paper_of[n] for n in basis))
            if len(covered) < 2:
                single += 1
                continue
            comparisons.append(SummaryComparison(text=c["text"], basis=basis))
        if dropped_comps:
            warnings.append(f"{dropped_comps} 項比較所依據的重點已被捨棄或未註明依據，已一併捨棄")
        if single:
            warnings.append(f"{single} 項比較的依據只來自一篇論文，不算跨篇比較，已捨棄")
        no_comparison = not comparisons
    uncovered = [u for u in raw_uncovered if _short_term(u)]

    topic = notes.title
    provider = provider or "unknown"
    date = datetime.now().strftime("%Y-%m-%d")
    sources = [(s.key, s.label) for s in notes.sources]
    result = NotesSummaryResult(
        output_file="", topic=topic, points=points, comparisons=comparisons, uncovered=uncovered,
        unused=unused, no_comparison=no_comparison,
        dropped=dropped, excerpts=len(excerpts), provider_used=provider,
        zotero_source_notes=list(notes.note_keys), warnings=warnings,
    )

    emit(ProgressEvent(stage="write", message="正在寫入摘要..."))
    if request.output_path:
        out_path = Path(request.output_path)
    else:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = Path("output") / "notes_summary" / f"{_safe_filename(topic)}_{stamp}.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(summary_markdown(result, papers, sources, date), encoding="utf-8")
    result.output_file = str(out_path.resolve())

    if request.zotero_note:
        if not notes.parent_key:
            warnings.append("來源都是獨立筆記（沒有所屬書目），只產生 Markdown 檔，未存成 Zotero 筆記")
        else:
            emit(ProgressEvent(stage="zotero", message="正在把摘要存成 Zotero 筆記..."))
            key, updated = upsert_generated_note(
                client, notes.parent_key, summary_html(result, papers, sources, date),
                NOTES_SLIDES_TAG, sources=list(notes.note_keys),
            )
            result.zotero_note_key, result.zotero_note_updated = key, updated
            result.zotero_item_key = notes.parent_key
    return result
