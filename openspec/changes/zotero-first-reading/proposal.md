# Proposal: zotero-first-reading

## Why

維護者決定（2026-12-13）：後續開發以 Zotero 為文獻閱讀與筆記整理的起點。卡片來自使用者親自畫的線與註解；由模型直接從 PDF 產生卡片的 `zettel`，以及 Zotero 以外來源的 `slides`，停止開發並逐步退役。**從 Zotero 書目產生簡報檔保留。**

但保留下來的 `slides --zotero`（含右鍵「摘要筆記」）仍用舊的抽字程式，目前的摘要品質受到影響。2026-12-13 以本機文庫抽樣：

| 項目 | 結果 |
|---|---|
| 多欄論文的句子完整率（100 篇中占 59 篇） | 舊 0.23、新 0.90；舊版低於 0.5 者 51 篇，新版 2 篇 |
| 單欄論文的句子完整率（41 篇） | 舊 0.97、新 0.97 |
| 扣除參考文獻後超過 50,000 字元 | 395 篇中 195 篇（49%），後段未送進模型 |
| 超過 120,000 字元 | 395 篇中 14 篇（4%） |

另外，舊抽字程式不排除掃描檔、不提醒未定稿；MCP 的 `slides-prompt` 接受 `zotero_item`，但 `render_slides_prompt` 沒有讀取該書目。

## What Changes

### 1. `slides --zotero` 改用版面感知抽取
- 使用 `api.zotero.extract_pdf`，與畫線候選、轉成卡片共用同一套；掃描檔停止並說明，未定稿與版面警告列入 `SlideResult.warnings`，右鍵彈窗因此看得到。
- 參考文獻只從**正文**剝除。新抽取把圖說、表格註等旁文排在全文最後，若沿用「從 References 標題之後全部切掉」，會連旁文一起丟掉。
- 字元上限由 50,000 提高為 120,000（與卡片生成相同）。仍超過時先捨棄旁文，再截正文尾端，並發警告。
- 簡報檔與摘要筆記使用同一份輸入。

### 2. 修正 `slides-prompt` 的 Zotero 來源
`render_slides_prompt` 依 `zotero_item` 取得書目標題與 PDF，內容與 `generate_slides` 相同。

### 3. 標示停止開發（功能照常）
- 範圍：`zettel` 的所有用法；`slides` 的 `--pdf`、`--url`、`--from-kb`、`--analyze-first` 與只給主題；MCP 的 `generate_zettel`、`zettel-prompt`，以及 `generate_slides`、`slides-prompt` 的非 Zotero 來源。
- 執行時在 stderr 顯示一行提示，說明改用的 Zotero 指令；不影響 stdout、`--json`、結束碼與輸出檔案。
- MCP 工具說明開頭註明停止開發，結果的 `warnings` 含同樣提示。
- README（雙語）、`guide` 說明以 Zotero 流程為主，舊工具移到「停止開發」一節。

## 不含

- 不移除任何功能。使用一段時間後（建議一學期）另案決定移除。
- 不改 `zettel` 與 `slides --pdf` 的抽字程式，不再為它們修正品質問題。
- 不刪除既有卡片與知識庫資料。

## Impact

- 修改：`api/slides.py`、`api/prompts.py`、`cli/slides.py`、`cli/zettel.py`、`mcp_server/server.py`、README（雙語）、`usage_guide.jinja2`
- 成本：長論文送進模型的文字最多約 2.4 倍，摘要的用量與時間會增加。
- 風險：上下文較小的模型（如部分本地模型）可能無法處理 120,000 字元，錯誤訊息須看得出原因。
