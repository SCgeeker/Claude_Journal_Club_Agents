## MODIFIED Requirements

### Requirement: Zotero 書目解析
系統 MUST 接受 8 碼 item key、`zotero://select/.../items/KEY` 連結或 citekey 作為書目參照，透過 Zotero Local API 解析出頂層書目；參照為附件或標注時 MUST 往上解析到頂層書目，並 MUST 保留參照所指的附件（標注取其所屬附件）。citekey MUST 依序取自 `citationKey` 欄位、Extra 的 `Citation Key:` 行、Better BibTeX JSON-RPC，皆無時產生 `Author-Year`。

#### Scenario: 以 citekey 找書目
- **WHEN** 以 Extra 含 `Citation Key: barsalou1999perceptual` 的書目之 citekey 解析
- **THEN** 回傳該書目，citekey 為 `barsalou1999perceptual`

#### Scenario: Local API 未啟用
- **WHEN** Zotero 回應 403
- **THEN** 拋出錯誤，hint 指示到 Zotero 設定 → 進階 啟用

#### Scenario: 以章節 PDF 的 key 解析
- **WHEN** 以某書目第 1 章 PDF 附件的 key 解析
- **THEN** 回傳該書目，並保留第 1 章附件

### Requirement: 重跑時的生成筆記
寫入生成筆記（簡報摘要、畫線候選）時，若同書目已有本工具上次寫入、同標籤、同一 PDF 附件、且版本號未變（未被編輯）的筆記，系統 MUST 以 `If-Unmodified-Since-Version` 覆寫它；筆記已被編輯、無寫入紀錄、附件不同或 Zotero 回應 412 時 MUST 另建新筆記，不得改動既有筆記。寫入紀錄 MUST 記下所用的附件 key；舊紀錄沒有附件 key 且書目有多個 PDF 時 MUST NOT 覆寫。

#### Scenario: 編輯過的筆記不被覆寫
- **WHEN** 使用者編輯了上次生成的摘要筆記後重跑
- **THEN** 原筆記內容不變，另建一則新筆記

#### Scenario: 各章各一則
- **WHEN** 先做第 1 章的摘要、再做第 2 章、再重做第 1 章
- **THEN** 共兩則摘要筆記；重做第 1 章只覆寫第 1 章那則

## ADDED Requirements

### Requirement: 指定 PDF 附件
簡報摘要與畫線候選的參照為 PDF 附件（或其標注）時，系統 MUST 只處理該 PDF；該附件不是 PDF、檔案不在本機或不屬於任何書目時 MUST 報錯，MUST NOT 改用其他附件。參照為書目且只有一個 PDF 時 MUST 使用它；有多個 PDF 時 MUST 在呼叫 LLM 之前報錯並列出附件名稱，hint 提示改選 PDF 附件。

#### Scenario: 第一個附件不是指定的章節
- **WHEN** 書目的第一個 PDF 是第 12 章，以第 1 章附件的 key 產生畫線候選
- **THEN** 處理第 1 章，候選連結指向第 1 章附件

#### Scenario: 書目有多個 PDF
- **WHEN** 選取掛有全書與各章 PDF 的書目產生摘要
- **THEN** 報錯並列出附件名稱，LLM 未被呼叫

### Requirement: 標示所用的 PDF
書目有多個 PDF 時，簡報摘要與畫線候選的筆記標題 MUST 在書名後以「（PDF 名稱）」標示所用的 PDF，輸出檔名 MUST 含 PDF 名稱。結果 MUST 含 `zotero_attachment_key` 與 `pdf_name`，執行紀錄 MUST 記下 `pdf=名稱(key)`。PDF 名稱 MUST 取附件檔名，無檔名時取附件標題。

#### Scenario: 章節摘要的標題
- **WHEN** 以 `Book 1.pdf` 附件產生簡報摘要筆記
- **THEN** 筆記標題為「簡報摘要：書名（Book 1.pdf）」，輸出檔名含 `Book 1`

### Requirement: 分章節的卡片
`generate_zotero_cards` 的參照為 PDF 附件時 MUST 只轉該 PDF 的標注；參照為書目時 MUST 轉全部 PDF 的標注。卡片編號 MUST 以整本書共用一份紀錄，孤兒判斷 MUST 看全部 PDF 的標注。書目有多個 PDF 時，`act` 格式卡片 MUST 在 frontmatter 加 `pdf`（附件名稱），出處行與主筆記卡片清單 MUST 標示附件名稱。

#### Scenario: 只轉一章
- **WHEN** 先轉第 1 章的畫線，再轉第 2 章
- **THEN** 第 2 章的卡片編號接在第 1 章之後，第 1 章的卡片不列為孤兒；出處行為 `[Book 2.pdf p. N](…)`

### Requirement: 右鍵動作的處理對象
右鍵動作選取 PDF 附件、PDF 畫線，或在 PDF 閱讀器中執行時，MUST 以該 PDF 附件的 key 呼叫 CLI；選取書目時以書目 key 呼叫。對象 MUST 以附件或書目 key 去重；同時選取同一本書的多個章節 PDF 時，摘要與畫線候選 MUST 逐章各執行一次。

#### Scenario: 同時選兩章
- **WHEN** 選取同一本書的第 1、2 章 PDF 執行摘要筆記
- **THEN** CLI 被呼叫兩次，分別帶第 1、2 章附件的 key
