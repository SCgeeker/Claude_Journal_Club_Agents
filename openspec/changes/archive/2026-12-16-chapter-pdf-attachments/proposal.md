# Proposal: chapter-pdf-attachments

## Why

維護者以分章節的書實測（2026-12-16，PR #10 留言）：一個書目掛有全書與各章 PDF 時，「摘要筆記」「畫線候選」處理的不是選取的那一章，而是 Zotero 回傳的第一個 PDF 附件（Poldrack-2026 用到第 12 章、Vanek-2027 用到分檔 7），而且沒有任何警告。

原因：
1. 右鍵動作 `topLevel()` 只傳書目 key，閱讀器中執行也一樣。
2. `ZoteroClient.resolve_item()` 收到附件 key 時往上爬到書目，附件 key 遺失。
3. `resolve_zotero_source()` 取第一個找得到檔案的 PDF。
4. 畫線候選的連結固定用 `attachments[0]`。
5. 生成筆記只以「書目＋標籤」辨識舊筆記；只修選檔的話，做第 2 章的摘要會覆寫未編修的第 1 章摘要。

## What Changes

### 選檔（摘要筆記、畫線候選；右鍵、CLI、MCP 一致）
- 參照為 PDF 附件（或其畫線）時只處理該 PDF；`ZoteroClient.resolve_ref()` 回傳（書目, 附件）。
- 參照為書目：只有一個 PDF 時不變；有多個 PDF 時報錯並列出附件名稱，提示改選章節 PDF；在呼叫 LLM 之前停止。
- 指定的附件不是 PDF、檔案不在本機或不屬於任何書目：報錯，不改用其他附件。
- 右鍵動作：選取 PDF 附件、PDF 畫線或在閱讀器中執行時傳附件 key；以附件或書目去重，同時選同一本書的多個章節時逐章執行。

### 筆記與輸出
- 筆記寫入紀錄加附件 key，只覆寫同一附件、同一類型且未編修的筆記；舊紀錄沒有附件 key 時，書目有多個 PDF 就不覆寫、另建新筆記。
- 書目有多個 PDF 時，筆記標題標示所用的 PDF（如「簡報摘要：書名（Poldrack-2026 1.pdf）」）；輸出檔名也含 PDF 名稱。
- 結果加 `zotero_attachment_key`、`pdf_name`；執行紀錄記 `pdf=名稱(key)`。
- 畫線候選的連結使用實際處理的附件。

### 轉成卡片
- 選取 PDF 附件時只轉該 PDF 的畫線；選書目時照舊轉全部。
- 編號仍以整本書共用一份紀錄；孤兒判斷仍看全部附件。
- 書目有多個 PDF 時，卡片 frontmatter 加 `pdf`，出處行與主筆記清單標示附件名稱（各章頁碼可能都從 1 起）。

## Impact

- 程式：`integrations/zotero_client.py`、`api/zotero.py`、`api/slides.py`、`api/card_numbers.py`、`api/models.py`、`cli/script_io.py`、CLI／MCP 說明文字
- 右鍵動作：`resources/zotero_actions/action.js`（需重新產生並匯入）、`scripts/zotero-actions/harness.mjs`
- 模板：`zotero_act_card.jinja2`、`zotero_act_cards_block.jinja2`（兩份副本）
- 單一 PDF 的論文行為不變
