# -*- coding: utf-8 -*-
"""Zotero 書目 → 簡報／摘要的輸入：剝除參考文獻（保留旁文）、長論文切批

`extract_pdf` 的全文 = 各頁正文依序相接，之後才是各頁旁文（圖說、表格註、頁首頁尾、小字）。
舊抽字程式「從 References 標題之後全部切掉」的作法會連旁文一起丟掉，所以這裡先把全文
拆回逐頁的正文與旁文，只從正文剝除參考文獻。

超過單次上限時在頁或段落的邊界切批，旁文跟著原頁所屬的批次；各批合起來剛好涵蓋全部
內容，沒有遺漏或重複。
"""

import os
import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from claude_lit.extractors.pdf_extractor import _REFERENCES_HEADING

from .errors import ExtractionError

DEFAULT_MAX_CHARS = 120000   # 與畫線候選相同（api.zotero._GUIDE_MAX_CHARS）
MIN_MAX_CHARS = 10000
MAX_BATCHES = 6
ENV_MAX_CHARS = "SLIDES_MAX_CHARS"
_SEP = "\n\n"
_REF_GUARD = 0.2   # 正文前 20%（含目錄）內的 References 標題視為誤中


@dataclass
class PageUnit:
    page: int
    main: str
    aside: str = ""


@dataclass
class Batch:
    mains: List[str] = field(default_factory=list)
    asides: List[str] = field(default_factory=list)
    pages: List[int] = field(default_factory=list)

    @property
    def text(self) -> str:
        return render(self.mains, self.asides)

    @property
    def page_range(self) -> str:
        if not self.pages:
            return ""
        lo, hi = min(self.pages), max(self.pages)
        return f"第 {lo} 頁" if lo == hi else f"第 {lo}–{hi} 頁"


def render(mains: List[str], asides: List[str]) -> str:
    body = _SEP.join(m for m in mains if m.strip())
    side = _SEP.join(a for a in asides if a.strip())
    return body + (_SEP + side if body and side else side)


def resolve_max_chars(value: Optional[int]) -> Tuple[int, List[str]]:
    """單次上限：參數 > 環境變數 SLIDES_MAX_CHARS > 預設 120,000。"""
    if value:
        return int(value), []
    raw = (os.getenv(ENV_MAX_CHARS) or "").strip()
    if not raw:
        return DEFAULT_MAX_CHARS, []
    try:
        n = int(raw.replace(",", "").replace("_", ""))
    except ValueError:
        return DEFAULT_MAX_CHARS, [f"{ENV_MAX_CHARS}={raw} 不是整數，改用預設 {DEFAULT_MAX_CHARS:,} 字元"]
    if n < MIN_MAX_CHARS:
        return DEFAULT_MAX_CHARS, [f"{ENV_MAX_CHARS}={raw} 低於下限 {MIN_MAX_CHARS:,}，改用預設 {DEFAULT_MAX_CHARS:,} 字元"]
    return n, []


def page_units(text: str, page_map) -> List[PageUnit]:
    """把 extract_pdf 的全文拆回逐頁的正文與旁文。

    page_map 為 [(起點, 頁碼)]：前段是第 1..n 頁的正文（每頁都有一筆），後段是有旁文的頁。
    """
    if not page_map:
        return [PageUnit(1, text)]
    bounds = [s for s, _ in page_map] + [len(text) + len(_SEP)]
    chunks = [(page_map[i][1], text[bounds[i]:bounds[i + 1] - len(_SEP)]) for i in range(len(page_map))]
    n_main = len(chunks)
    for i, (page, _) in enumerate(chunks):
        if page != i + 1:
            n_main = i
            break
    units = [PageUnit(page, main) for page, main in chunks[:n_main]]
    by_page = {u.page: u for u in units}
    for page, aside in chunks[n_main:]:
        unit = by_page.get(page)
        if unit is None:
            unit = PageUnit(page, "")
            by_page[page] = unit
            units.append(unit)
        unit.aside = (unit.aside + _SEP + aside) if unit.aside else aside
    return units


# 參考文獻之後的附錄：獨立一行、以 Appendix／Supplementary 等開頭的短標題
_APPENDIX_HEADING = re.compile(
    r"^[ \t]*(?:Appendix|Appendices|APPENDIX|Supplementary\s+(?:Materials?|Information|Appendix)"
    r"|Supporting\s+Information|Online\s+Supplement|附錄)\b[^\n]{0,80}$",
    re.IGNORECASE | re.MULTILINE,
)


def strip_references(units: List[PageUnit]) -> Tuple[List[PageUnit], bool]:
    """只從正文剝除參考文獻；旁文（圖說、表格註）一律保留。

    取正文前 20% 之後最後一個獨立的 References／Bibliography 標題行為起點；
    其後若有獨立的 Appendix 標題行，參考文獻到此為止、附錄保留，否則切到正文結尾。
    """
    body = _SEP.join(u.main for u in units)
    guard = len(body) * _REF_GUARD
    cut = None
    for m in reversed(list(_REFERENCES_HEADING.finditer(body))):
        if m.start() >= guard:
            cut = m.start()
            break
    if cut is None:
        return units, False
    app = _APPENDIX_HEADING.search(body, cut + 1)
    resume = app.start() if app else len(body)
    out, pos = [], 0
    for u in units:
        start, end = pos, pos + len(u.main)
        pos = end + len(_SEP)
        # 保留 [start, cut) 與 [resume, end) 兩段
        keep_head = u.main[: max(0, min(cut, end) - start)]
        keep_tail = u.main[max(0, resume - start):] if resume < end else ""
        if start >= resume:
            main = u.main
        elif end <= cut:
            main = u.main
        else:
            main = "\n".join(t for t in (keep_head.rstrip(), keep_tail) if t)
        out.append(PageUnit(u.page, main, u.aside))
    return out, True


def _hard_split(text: str, limit: int) -> List[str]:
    """單一段落仍超過上限：在上限前最後一個空白處切開。"""
    pieces = []
    while len(text) > limit:
        cut = text.rfind(" ", limit // 2, limit)
        cut = cut if cut > 0 else limit
        pieces.append(text[:cut])
        text = text[cut:]
    pieces.append(text)
    return pieces


def split_paragraphs(text: str, limit: int) -> List[str]:
    """在段落（空行）或行的邊界把文字切成每段不超過 limit 的片段；片段相接（以換行）即原文。"""
    if len(text) <= limit:
        return [text]
    lines = text.split("\n")
    pieces: List[str] = []
    cur: List[str] = []
    size = 0
    for line in lines:
        add = len(line) + (1 if cur else 0)
        if cur and size + add > limit:
            pieces.append("\n".join(cur))
            cur, size = [], 0
            add = len(line)
        if len(line) > limit:
            *head, tail = _hard_split(line, limit)
            pieces.extend(head)
            line, add = tail, len(tail)
        cur.append(line)
        size += add
    if cur:
        pieces.append("\n".join(cur))
    return pieces


def make_batches(units: List[PageUnit], max_chars: int) -> List[Batch]:
    """未超過上限 → 一批；否則依頁切批，旁文跟著原頁。一頁本身過長時在段落邊界切開。"""
    all_mains = [u.main for u in units]
    all_asides = [u.aside for u in units]
    if len(render(all_mains, all_asides)) <= max_chars:
        return [Batch(all_mains, all_asides, [u.page for u in units])]

    budget = max_chars - 2 * len(_SEP)
    # 片段：(頁碼, 正文片段, 旁文)；旁文掛在該頁最後一個正文片段上
    segments: List[Tuple[int, str, str]] = []
    for u in units:
        aside_pieces = split_paragraphs(u.aside, budget) if u.aside.strip() else []
        main_pieces = split_paragraphs(u.main, budget) if u.main.strip() else []
        # 該頁最後一個正文片段與旁文合計超過上限時，旁文另成片段
        if main_pieces and aside_pieces and len(main_pieces[-1]) + len(aside_pieces[0]) + 2 * len(_SEP) > budget:
            segments += [(u.page, m, "") for m in main_pieces]
            segments += [(u.page, "", a) for a in aside_pieces]
            continue
        for i, m in enumerate(main_pieces):
            last = i == len(main_pieces) - 1
            segments.append((u.page, m, aside_pieces[0] if last and aside_pieces else ""))
        rest = aside_pieces[1:] if main_pieces else aside_pieces
        segments += [(u.page, "", a) for a in rest]

    batches: List[Batch] = []
    cur = Batch()
    for page, main, aside in segments:
        trial_m = cur.mains + [main]
        trial_a = cur.asides + [aside]
        if (cur.mains or cur.asides) and len(render(trial_m, trial_a)) > max_chars:
            batches.append(cur)
            cur = Batch()
        cur.mains.append(main)
        cur.asides.append(aside)
        if page not in cur.pages:
            cur.pages.append(page)
    if cur.mains or cur.asides:
        batches.append(cur)
    return batches


@dataclass
class PaperInput:
    batches: List[Batch]
    total_chars: int
    references_stripped: bool
    warnings: List[str]


def prepare_paper(text: str, page_map, max_chars: int) -> PaperInput:
    """extract_pdf 的結果 → 剝除參考文獻 → 切批。超過 MAX_BATCHES 批時在呼叫 LLM 前停止。"""
    units, stripped = strip_references(page_units(text, page_map))
    total = len(render([u.main for u in units], [u.aside for u in units]))
    batches = make_batches(units, max_chars)
    warnings: List[str] = []
    if len(batches) > MAX_BATCHES:
        raise ExtractionError(
            f"論文扣除參考文獻後約 {total:,} 字元，以單次上限 {max_chars:,} 字元需分成 "
            f"{len(batches)} 批，超過 {MAX_BATCHES} 批的上限（多為整本書）",
            hint="請先在 Zotero 寫筆記，再用 slides --from-note 由筆記產生簡報檔",
        )
    if len(batches) > 1:
        warnings.append(
            f"論文扣除參考文獻後約 {total:,} 字元，超過單次上限 {max_chars:,}，"
            f"分成 {len(batches)} 批整理重點後合併"
        )
    return PaperInput(batches, total, stripped, warnings)

