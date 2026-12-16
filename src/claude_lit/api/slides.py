# -*- coding: utf-8 -*-
"""投影片生成核心 API

編排：來源解析 → prompt 渲染 → LLM 呼叫 → 解析 → 輸出檔案。
呈現（print / emoji）一律不在此層；進度以 ProgressEvent 回報。
"""

import logging
import re
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from jinja2 import Template

from claude_lit.generators import SlideMaker

from claude_lit.resource_loader import resolve_resource

from .errors import ExtractionError, LLMGenerationError, ProviderUnavailableError
from .models import SlideRequest, SlideResult
from .progress import ProgressCallback, ProgressEvent
from .slide_input import Batch, prepare_paper, resolve_max_chars, split_paragraphs
from .sources import resolve_source

logger = logging.getLogger("claude_lit_workflow.api.slides")

# Windows / POSIX 檔名非法字元（含 URL 的 : /）與控制字元
_ILLEGAL_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _sanitize_filename(name: str, max_len: int = 80) -> str:
    """把 topic 轉為安全檔名：非法字元換底線、去頭尾點與空白、限長。

    URL 來源時 topic 可能是整串網址（含 : /），未清理會使路徑非法（WinError 123）。
    """
    cleaned = _ILLEGAL_FILENAME_CHARS.sub("_", name).strip(". ")
    return cleaned[:max_len] or "slides"

# 依詳細程度動態估算 max_tokens（沿用原 SlideMaker.generate_slides 的參數）
_TOKENS_PER_SLIDE = {
    "minimal": 200,
    "brief": 350,
    "standard": 500,
    "detailed": 700,
    "comprehensive": 1200,
}
# Gemini 2.5 的思考 token 也計入輸出上限；comprehensive 15 張約 19,000，留出餘裕
_MAX_TOKENS_CAP = 32000

# 舊來源（PDF、URL、知識庫；已停止開發）的內容上限，對齊 journal_club_template 的預設 truncate(50000)。
# Zotero 書目改用版面感知抽取與 slide_input 的上限（預設 120000，超過則分批），不受此限。
_SLIDES_MAX_CHARS = 50000
# 每批重點的輸出上限。Gemini 2.5 的思考 token 也計入上限，4096 實測會在 Results 中途截斷。
_DIGEST_MAX_TOKENS = 16000
_DIGEST_MAX_POINTS = 40
# 輸出因上限而停止時，把該批對半切開重做；最多切兩層（一批最多變成 4 段）
_DIGEST_MAX_SPLITS = 2
# 傳給模板的 max_content_chars=0 表示不截斷（Zotero 來源已由程式控制長度）
_NO_TRUNCATE = 0


def _zotero_client():
    from claude_lit.integrations.zotero_client import ZoteroClient

    return ZoteroClient()


def _digest_one(maker, template, text: str, label: str, i: int, total: int,
                topic: str, request: SlideRequest, depth: int = 0):
    """整理一段重點；輸出因上限而停止時對半切開重做。回傳 (重點列表, provider)。"""
    prompt = template.render(
        title=topic, part=i, total=total, pages=label, content=text,
        language=request.language.value, max_points=_DIGEST_MAX_POINTS,
    )
    try:
        out, provider = maker.call_llm(
            prompt, model=request.model, max_tokens=_DIGEST_MAX_TOKENS, task_type="slides"
        )
    except RuntimeError as e:
        raise ProviderUnavailableError(
            f"第 {i}/{total} 批（{label}）LLM 呼叫失敗：{e}；未產生檔案，也未寫入 Zotero",
            hint="執行 uv run setup 檢查 LLM 供應商設定後重試",
        ) from e
    if getattr(maker, "last_truncated", None):
        pieces = split_paragraphs(text, len(text) // 2 + 1)
        if depth >= _DIGEST_MAX_SPLITS or len(pieces) < 2:
            raise LLMGenerationError(
                f"第 {i}/{total} 批（{label}）的重點超過模型輸出上限，切小後仍不完整；"
                "未產生檔案，也未寫入 Zotero",
                hint="請換輸出上限較大的模型，或以 --max-chars 調低單次上限後重試",
            )
        logger.info("第 %d/%d 批（%s）輸出達到上限，切成 %d 段重做", i, total, label, len(pieces))
        outs = []
        for k, piece in enumerate(pieces, 1):
            sub, provider = _digest_one(
                maker, template, piece, f"{label}，第 {k}/{len(pieces)} 部分", i, total,
                topic, request, depth + 1,
            )
            outs.extend(sub)
        return outs, provider
    if not (out or "").strip():
        raise LLMGenerationError(
            f"第 {i}/{total} 批（{label}）沒有產生內容；未產生檔案，也未寫入 Zotero",
            hint="請更換模型後重試",
        )
    return [out.strip()], provider


def _digest_batches(maker, batches: List[Batch], topic: str, request: SlideRequest, emit,
                    max_chars: int):
    """每批整理重點（依序）；任一批失敗即停止，不產生缺段的結果。回傳 (合併內容, provider)。"""
    template = Template(
        resolve_resource("templates/prompts/slides_batch_template.jinja2").read_text(encoding="utf-8")
    )
    total = len(batches)
    digests = []
    provider = None
    for i, batch in enumerate(batches, 1):
        emit(ProgressEvent(
            stage="llm", message=f"正在整理第 {i}/{total} 批重點（{batch.page_range}）...",
            current=i, total=total,
        ))
        outs, provider = _digest_one(maker, template, batch.text, batch.page_range, i, total, topic, request)
        digests.append(f"## 第 {i}/{total} 段（{batch.page_range}）\n\n" + "\n\n".join(outs))
    merged = "\n\n".join(digests)
    if len(merged) > max_chars:
        raise LLMGenerationError(
            f"{total} 批重點合計 {len(merged):,} 字元，超過單次上限 {max_chars:,}，無法一次合併；"
            "未產生檔案，也未寫入 Zotero",
            hint="請以 --max-chars 或 SLIDES_MAX_CHARS 調高上限（或換上下文較大的模型）後重試",
        )
    return merged, provider


# 結尾頁：Q&A、致謝、提問、待討論問題等（論文本身的「綜合討論」不算）
_CLOSING_TITLE = re.compile(
    r"Q\s*&\s*A|Q\s*and\s*A|Thank|Acknowledg|致謝|謝謝|感謝|問答|提問|待討論|討論問題|供討論|"
    r"Discussion\s+questions|^\W*(?:Any\s+)?Questions?\W*$|^\W*(?:The\s+)?End\W*$|^\W*結束\W*$",
    re.IGNORECASE,
)


def _slide_heading(slide) -> str:
    """投影片標題：內容第一行的「標題：…」優先，否則用分隔標記上的標題。"""
    m = re.match(r"\s*標題[：:]\s*(.+)", slide.get("content", ""))
    if m:
        return m.group(1).strip()
    return re.sub(r"^投影片\s*\d+\s*[：:]?\s*", "", slide.get("title", "")).strip()


def drop_closing_slides(slides: List[dict]) -> List[dict]:
    """去除結尾的 Q&A、致謝、提問等頁，最後一張留給內容（結論或研究限制）。只檢查最後幾張。"""
    out = list(slides)
    while len(out) > 1 and out[-1].get("type") != "title" and _CLOSING_TITLE.search(_slide_heading(out[-1])):
        out.pop()
    return out


def _compute_max_tokens(slide_count: int, detail: str) -> int:
    per_slide = _TOKENS_PER_SLIDE.get(detail, 500)
    return min(max(slide_count * per_slide + 1000, 4096), _MAX_TOKENS_CAP)


def generate_slides(
    request: SlideRequest,
    *,
    progress: Optional[ProgressCallback] = None,
    api_key: Optional[str] = None,
    ollama_url: Optional[str] = None,
    zotero_client=None,
) -> SlideResult:
    """生成投影片。

    Args:
        request: 生成請求
        progress: 進度 callback（可選）
        api_key: 覆寫 API 金鑰（CLI --api-key 用；不入 request model 以免經 MCP 曝露）
        ollama_url: 覆寫 Ollama URL
        zotero_client: 可注入的 ZoteroClient（測試用；預設依 env 建立）

    Raises:
        SourceNotFoundError / ExtractionError / ProviderUnavailableError / LLMGenerationError
    """
    emit = progress or (lambda _e: None)

    maker_kwargs = {
        "llm_provider": request.provider,
        "selection_strategy": request.selection_strategy,
    }
    if api_key:
        maker_kwargs["api_key"] = api_key
    if ollama_url:
        maker_kwargs["ollama_url"] = ollama_url
    maker = SlideMaker(**maker_kwargs)

    # 1. 來源解析
    zsrc = None
    notes = None
    batches = None
    source_type = "pdf"
    warnings: list = []
    max_content_chars = None  # None = 舊來源，沿用模板的 50000
    if request.zotero_notes:
        from .zotero import read_zotero_notes

        emit(ProgressEvent(stage="extract", message="正在讀取 Zotero 筆記..."))
        zotero_client = zotero_client or _zotero_client()
        notes = read_zotero_notes(request.zotero_notes, zotero_client)
        max_chars, env_warn = resolve_max_chars(request.max_chars)
        from .deprecation import NOTES_SLIDES

        warnings += [NOTES_SLIDES] + env_warn + notes.warnings
        if len(notes.text) > max_chars:
            raise ExtractionError(
                f"筆記合計 {len(notes.text):,} 字元，超過單次上限 {max_chars:,} 字元",
                hint="請少選幾則筆記，或以 --max-chars／SLIDES_MAX_CHARS 調高上限",
            )
        topic = request.topic or notes.title
        content = notes.text
        source_type = "zotero_note"
        max_content_chars = _NO_TRUNCATE
    elif request.zotero_item:
        from .zotero import extract_pdf, resolve_zotero_source

        emit(ProgressEvent(stage="extract", message="正在從 Zotero 取得書目與 PDF..."))
        zotero_client = zotero_client or _zotero_client()
        zsrc = resolve_zotero_source(request.zotero_item, zotero_client)
        emit(ProgressEvent(stage="extract", message="正在抽取 PDF 全文（版面感知）..."))
        extracted = extract_pdf(zsrc.pdf_path)
        if len(extracted.text.strip()) < 200:
            raise ExtractionError(
                "PDF 幾乎沒有可抽取的文字",
                hint="可能是掃描檔；本工具只處理可直接複製文字的 PDF",
            )
        warnings += extracted.warnings
        max_chars, env_warn = resolve_max_chars(request.max_chars)
        warnings += env_warn
        paper = prepare_paper(extracted.text, extracted.page_map, max_chars)
        warnings += paper.warnings
        batches = paper.batches
        topic = request.topic or zsrc.label   # 書目有多個 PDF 時標示所用的 PDF
        content = batches[0].text if len(batches) == 1 else None
        max_content_chars = _NO_TRUNCATE
    else:
        if request.pdf or request.url or request.from_kb:
            emit(ProgressEvent(stage="extract", message="正在抽取內容來源..."))
        source = resolve_source(
            topic=request.topic,
            pdf=request.pdf,
            url=request.url,
            from_kb=request.from_kb,
            content=request.content,
            max_chars=_SLIDES_MAX_CHARS,
        )
        topic = source.topic or "簡報"
        content = source.content
        source_type = source.source_type
        warnings += source.warnings

    max_tokens = _compute_max_tokens(request.slide_count, request.detail.value)

    # 1b. 長論文：每批先整理重點，再合併
    batched = bool(batches and len(batches) > 1)
    used_provider = None
    if batched:
        content, used_provider = _digest_batches(
            maker, batches, topic, request, emit, max_chars
        )

    # 2. Prompt 渲染
    emit(ProgressEvent(stage="prompt", message="正在渲染提示詞..."))
    prompt = maker.generate_prompt(
        topic=topic,
        style=request.style.value,
        detail_level=request.detail.value,
        language=request.language.value,
        slide_count=request.slide_count,
        pdf_content=content,
        source_type=source_type,
        custom_requirements=request.custom_requirements,
        max_content_chars=max_content_chars,
        batched=batched,
        paper_count=notes.paper_count if notes else 1,
    )

    # 3. LLM 呼叫
    emit(ProgressEvent(
        stage="llm",
        message="正在合併各批重點並生成投影片..." if batched else "正在生成投影片內容...",
    ))
    try:
        llm_output, used_provider = maker.call_llm(
            prompt, model=request.model, max_tokens=max_tokens, task_type="slides"
        )
    except RuntimeError as e:
        raise ProviderUnavailableError(
            f"LLM 呼叫失敗{'（合併各批重點時）' if batched else ''}：{e}",
            hint="執行 uv run setup 檢查 LLM 供應商設定",
        ) from e
    if getattr(maker, "last_truncated", None):
        warnings.append("簡報輸出達到模型的輸出上限，最後幾張投影片可能不完整；可減少 --slides 或降低 --detail 後重試")

    # 4. 解析（去除模型自行加上的 Q&A、致謝、提問等結尾頁）
    slides = drop_closing_slides(maker.parse_slides(llm_output))
    if not slides:
        logger.info("LLM 原始輸出（前 800 字元）：%s", llm_output[:800])
        raise LLMGenerationError(
            "無法解析投影片內容（LLM 輸出不含可辨識的投影片結構）",
            hint="請更換模型或降低 detail 後重試",
        )

    # 5. 輸出檔案
    emit(ProgressEvent(stage="write", message="正在寫入輸出檔案..."))
    if request.output_path:
        base_name = str(Path(request.output_path).with_suffix(""))
    else:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        stem = _sanitize_filename(topic)
        if zsrc is not None and zsrc.multi_pdf and zsrc.pdf_name:
            # 書目有多個 PDF：檔名保證含所用的 PDF（標題過長時先截標題）
            stem = (_sanitize_filename(request.topic or zsrc.title, 50) + "_"
                    + _sanitize_filename(Path(zsrc.pdf_name).stem, 30))
        base_name = f"output/{stem}_{request.style.value}_{timestamp}"

    output_files = []
    fmt = request.output_format.value
    if fmt in ("pptx", "both"):
        output_files.append(maker.create_pptx(slides, f"{base_name}.pptx", title=topic))
    if fmt in ("markdown", "both"):
        output_files.append(
            maker.create_markdown(slides, f"{base_name}.md", title=topic, style=request.style.value)
        )

    # 6. 簡報摘要 → Zotero 子筆記
    note_key, note_updated = None, False
    note_parent = zsrc.item_key if zsrc else None
    if request.zotero_note and zsrc is not None:
        from .zotero import save_slides_note

        emit(ProgressEvent(stage="zotero", message="正在把簡報摘要存成 Zotero 筆記..."))
        note_key, note_updated = save_slides_note(
            zotero_client, zsrc.item_key, topic, slides, provider=used_provider,
            attachment=zsrc.attachment_key, multi_pdf=zsrc.multi_pdf,
        )
    elif request.zotero_note and notes is not None:
        from .zotero import save_notes_slides_note

        emit(ProgressEvent(stage="zotero", message="正在把簡報存成 Zotero 筆記..."))
        note_key, note_updated, note_warn = save_notes_slides_note(
            zotero_client, notes, topic, slides, provider=used_provider
        )
        if note_warn:
            warnings.append(note_warn)
        note_parent = notes.parent_key if note_key else None

    return SlideResult(
        output_files=[str(Path(f).resolve()) for f in output_files],
        topic=topic,
        slide_count=len(slides),
        style=request.style.value,
        detail=request.detail.value,
        language=request.language.value,
        output_format=fmt,
        provider_used=used_provider,
        model_used=request.model,
        preview=llm_output[:500],
        zotero_item_key=note_parent,
        zotero_attachment_key=zsrc.attachment_key if zsrc else None,
        pdf_name=zsrc.pdf_name if zsrc else None,
        zotero_note_key=note_key,
        zotero_note_updated=note_updated,
        zotero_source_notes=notes.note_keys if notes else [],
        batches=len(batches) if batches else 1,
        warnings=warnings,
    )
