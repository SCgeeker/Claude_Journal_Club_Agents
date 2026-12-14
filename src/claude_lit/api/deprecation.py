# -*- coding: utf-8 -*-
"""停止開發（功能照常）的提示文字：CLI 印在 stderr，MCP 放進工具說明與結果的 warnings。

以 Zotero 為閱讀與筆記整理的起點後（zotero-first-reading），由模型直接從 PDF 產生卡片的
zettel，以及 Zotero 以外來源的 slides 停止開發；移除另案決定。
"""

CLI_ZETTEL = (
    "zettel 已停止開發（功能照常，不再改善品質）：卡片請改由 Zotero 畫線產生 → "
    "uv run zotero-lit cards ITEM"
)
CLI_SLIDES = (
    "以 PDF／URL／知識庫／主題產生簡報已停止開發（功能照常）：請改用 "
    "uv run slides --zotero ITEM（Zotero 書目）或 --from-note NOTE（Zotero 筆記）"
)
MCP_ZETTEL = (
    "停止開發：generate_zettel 功能照常但不再改善；卡片請改用 zotero_annotation_cards（由 Zotero 畫線產生）"
)
MCP_ZETTEL_PROMPT = (
    "停止開發：zettel-prompt 功能照常但不再改善；卡片請改用 zotero_annotation_cards（由 Zotero 畫線產生）"
)
MCP_SLIDES = (
    "停止開發：以 Zotero 書目與筆記以外的來源產生簡報功能照常但不再改善；"
    "請改用 generate_slides 的 zotero_item 或 zotero_notes"
)
MCP_SLIDES_PROMPT = (
    "停止開發：slides-prompt 不支援 Zotero 來源；簡報請改用 generate_slides 的 zotero_item 或 zotero_notes"
)

# 筆記轉簡報（slides --from-note／generate_slides 的 zotero_notes）：功能保留，但每次都提醒
NOTES_SLIDES = (
    "筆記轉簡報會依簡報模板展開，內容可能超出筆記（模型會補寫筆記沒有的段落），請對照筆記檢查；"
    "要確認自己的畫線是否正確呈現論文，請改用筆記轉摘要：uv run zotero-lit notes-summary NOTE --note"
)


def print_cli_notice(text: str) -> None:
    """一行提示寫到 stderr；不影響 stdout、--json 與結束碼。"""
    import sys

    try:
        print(f"⚠️  {text}", file=sys.stderr, flush=True)
    except Exception:  # noqa: BLE001 — 提示失敗不可影響主流程
        pass
