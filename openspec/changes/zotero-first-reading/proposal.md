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

另外：

- 舊抽字程式不排除掃描檔、不提醒未定稿。
- MCP 的 `slides-prompt` 接受 `zotero_item`，但沒有讀取該書目：實測回傳的提示詞不含論文標題與內容，主題只寫「簡報」，模型照寫會憑空編造。
- 讀完論文後，使用者的重點在 Zotero 筆記裡，目前卻只能從 PDF 全文產生簡報。

## What Changes

### 1. `slides --zotero` 改用版面感知抽取
- 使用 `api.zotero.extract_pdf`，與畫線候選、轉成卡片共用同一套；掃描檔停止並說明，未定稿與版面警告列入 `SlideResult.warnings`，右鍵彈窗因此看得到。
- 參考文獻只從**正文**剝除。新抽取把圖說、表格註等旁文排在全文最後，若沿用「從 References 標題之後全部切掉」，會連旁文一起丟掉。
- 簡報檔與摘要筆記使用同一份輸入；不再截斷論文，過長者改用批次處理（見第 2 節）。

### 2. 長論文批次處理
- 單次長度上限預設 120,000 字元（與畫線候選相同），可用 `--max-chars` 或環境變數 `SLIDES_MAX_CHARS` 調低，供上下文較小的模型使用。
- 剝除參考文獻後超過上限，就切成數批：在段落或頁的邊界切開，旁文跟著原頁所屬的批次。每批先整理重點，最後合併成一份簡報或摘要。
- 依抽樣，預設上限下約 4% 的論文會用到批次處理。
- 進度顯示目前批次；結果的 `warnings` 註明用了幾批。任何一批失敗就整份停止，不輸出缺段的結果。
- 超過 6 批（預設約 72 萬字元，多為整本書）時停止並建議改用筆記產生，避免意外的大量用量。

### 3. 用 Zotero 筆記產生簡報檔
- `slides --from-note NOTE [NOTE ...]`：以一則或多則 Zotero 筆記為唯一來源，不讀 PDF。MCP 的 `generate_slides` 加上對應參數 `zotero_notes`。
- 右鍵動作新增「claude-lit：筆記轉簡報檔」：在 Zotero 選取筆記後執行，彈窗顯示輸出檔位置。
- 來源是本工具產生且未經編修的筆記（摘要、畫線候選）時，發警告建議先編修，因為摘要的摘要會放大錯誤。
- 只產生簡報檔，不寫回 Zotero，以免覆寫既有摘要筆記。

### 4. `slides-prompt` 退役
標示停止開發；指定 `zotero_item` 時直接報錯，說明改用 `generate_slides`，不再回傳沒有論文內容的提示詞。

### 5. 標示停止開發（功能照常）
- 範圍：`zettel` 的所有用法；`slides` 的 `--pdf`、`--url`、`--from-kb`、`--analyze-first` 與只給主題；MCP 的 `generate_zettel`、`zettel-prompt`、`slides-prompt`，以及 `generate_slides` 的非 Zotero 來源。
- 執行時在 stderr 顯示一行提示，說明改用的 Zotero 指令；不影響 stdout、`--json`、結束碼與輸出檔案。
- MCP 工具說明開頭註明停止開發，結果的 `warnings` 含同樣提示。
- README（雙語）、`guide` 說明以 Zotero 流程為主，舊工具移到「停止開發」一節。

## 不含

- 不移除任何功能（`slides-prompt` 的 `zotero_item` 除外，它從未生效）。使用一段時間後（建議一學期）另案決定移除。
- 不改 `zettel` 與 `slides --pdf` 的抽字程式，不再為它們修正品質問題。
- 不刪除既有卡片與知識庫資料。
- 畫線候選的長論文仍只處理前 120,000 字元（既有行為，已有警告），列入 BACKLOG。

## Impact

- 修改：`api/slides.py`、`api/models.py`、`api/prompts.py`、`api/zotero_actions.py`、`resources/zotero_actions/action.js`、`cli/slides.py`、`cli/zettel.py`、`mcp_server/server.py`、README（雙語）、`usage_guide.jinja2`
- 成本：一般長論文送進模型的文字最多約 2.4 倍；批次處理另加每批一次與合併一次的呼叫。用筆記產生簡報的用量則很低。
- 風險：批次整理可能漏掉跨批的論證，合併時須保留各批的順序與章節。
- **未驗證**：Actions & Tags 在選取筆記時是否會顯示條目選單、傳入的 `items` 是否含筆記，需本機實測；不行時仍可用指令與 MCP。
