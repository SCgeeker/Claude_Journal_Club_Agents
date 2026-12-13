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
- 筆記來自多篇論文時，主題列出所有論文、每篇加上出處標題，提示詞要求每篇都涵蓋並比較（2026-12-13 實測：未標出處時只寫了第一篇）。
- **修訂（2026-12-13 維護者）**：原訂「只產生簡報檔，不寫回 Zotero」改為：`--zotero-note`（右鍵動作預設）時也存成第一個有書目的來源筆記所屬書目的子筆記。使用獨立標籤 `claude-lit/notes-slides`，不覆寫摘要筆記、不修改來源筆記；來源相同且未編修才覆寫，否則另建。

### 3a. 筆記轉摘要（2026-12-13 第二輪實測，取代右鍵的筆記轉簡報檔）
實測：以畫線筆記產生的簡報把 Bocanegra-2022 的結論對調（同時呈現→析取、依序呈現→合取被寫反）、年份寫錯、補出筆記沒有的段落。原因是簡報模板與 15 張、comprehensive 迫使模型填充；換更強的模型不是解法。
- 新增 `zotero-lit notes-summary NOTE... [--note]`（MCP `zotero_notes_summary`），不套簡報模板：重點數隨畫線多寡；每個重點附逐字引文與頁碼（跨篇附出處），分開呈現轉述、論文說的與「我的註解」；沒畫線的部分只列為「尚未畫線」。
- 引文沿用 grounding checker 逐字比對來源筆記，對不上的重點捨棄並註明數量，全數捨棄時報錯、不寫筆記。
- 右鍵動作改名「claude-lit：筆記轉摘要」（key `claude-lit-notes-slides` 與標籤 `claude-lit/notes-slides` 不變），Zotero 筆記標題「摘要（由筆記產生）」，另存 Markdown 到 `output/notes_summary/`。
- `slides --from-note` 保留，但每次提醒內容可能超出筆記。

### 3c. 轉成卡片輸出到專案 output/，編號穩定（2026-12-13 第二輪實測）
- 右鍵「轉成卡片」預設改用新的 `staging` profile：輸出到 `output/zotero_cards/{citekey}/`（ACT 格式），不需設定 vault 路徑；由人把新卡複製到 vault。`act`、`ideaverse` 照舊供 CLI 使用。`--open-obsidian` 對 staging 無作用，產生匯入檔時說明。
- 卡片編號記在不隨卡片資料夾搬走的編號紀錄（`~/.claude_lit/card_numbers/{item_key}.json`）：含標題、引文、頁碼，主筆記清單由紀錄產生；已交付（不在輸出資料夾）的卡片不重建，`--force` 以原編號重出；編號只增不減。
- `zotero-lit import-numbers DIR`：從既有資料夾（如 vault 的論文資料夾）匯入編號，唯讀。
- 彈窗顯示輸出資料夾、新卡編號，並提醒只複製新卡、已編修的主筆記只更新卡片清單區。

### 3d. 第三輪複測（2026-12-13）
- 筆記轉摘要漏掉全部讀者註解：Zotero 10「從注釋新增筆記」把註解放在畫線之後的獨立段落。改以 annotationKey 向 Zotero 取註解對應段落，查不到時退回相鄰段落；模型沒採用的畫線與註解由程式列在最後，註解不會因模型取捨而消失。
- 重點改為依主題歸納；比較的依據須涵蓋兩篇論文；AI 產生的來源筆記標為「AI 摘要」。
- act 格式卡片（`act`、`ideaverse`、`staging` 共用）只留讀者內容：畫線原文、原樣註解、出處行；主筆記的「概念網絡圖」「Connection Gear」標題保留、內容留空（第四輪更正：vault 審閱腳本以它們定位）。既有卡片不動，`--force` 才以新模板重出。
- 轉述核對（第四輪補充，維護者同意）：7 次中有 2 次轉述把條件與結果寫反，但引文正確，逐字比對抓不到。產生後另呼叫一次模型逐點核對轉述與引文；不符者重寫一次再核對，仍不符就略去轉述、只留引文與註解；比較也核對；核對失敗則標為未經核對。
- Local API 預設位址改為 `127.0.0.1`（Windows 上 `localhost` 每次查詢約慢 2 秒）；註解以 `itemKey=` 批次查詢。

### 3b. 簡報格式（2026-12-13 維護者補充）
- 去除 Q&A、致謝、提問等結尾頁：提示詞禁止、解析後移除、Markdown 模板不再附加 Thank You。
- `slides` 預設詳細程度改為 `comprehensive`（CLI、API、MCP、右鍵動作；`zettel` 不變），輸出上限提高到 32,000 token。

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

- 新增：`api/notes_summary.py`、`api/card_numbers.py`、`templates/prompts/notes_summary_template.jinja2`
- 修改：`api/slides.py`、`api/models.py`、`api/prompts.py`、`api/zotero.py`、`api/vault_profiles.py`、`config/vault_profiles.yaml`、`api/zotero_actions.py`、`resources/zotero_actions/action.js`、`cli/slides.py`、`cli/zettel.py`、`mcp_server/server.py`、README（雙語）、`usage_guide.jinja2`
- 成本：一般長論文送進模型的文字最多約 2.4 倍；批次處理另加每批一次與合併一次的呼叫。用筆記產生簡報的用量則很低。
- 風險：批次整理可能漏掉跨批的論證，合併時須保留各批的順序與章節。
- 已驗證（2026-12-13，Zotero 10.0.10）：選取筆記可執行右鍵動作。選取範圍含 PDF 畫線時 Zotero 不會建立外掛選單，動作根本不執行；README 註明先用「從注釋新增筆記」。
