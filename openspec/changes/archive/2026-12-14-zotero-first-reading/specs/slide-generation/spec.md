# slide-generation Spec Delta

## ADDED Requirements

### Requirement: Zotero 來源使用版面感知抽取
以 `zotero_item` 生成簡報檔或摘要筆記時，系統 MUST 使用與畫線候選相同的版面感知抽取。掃描檔，以及字型無法解碼（大部分文字為 `(cid:N)`）的 PDF MUST 停止處理並回報錯誤；未定稿、封面與版面警告 MUST 列入 `SlideResult.warnings`。

#### Scenario: 雙欄論文
- **WHEN** 以雙欄論文的 Zotero 書目生成摘要
- **THEN** 送進模型的文字先為完整左欄再為右欄，不逐行交錯

#### Scenario: 掃描檔
- **WHEN** 書目的 PDF 是掃描檔
- **THEN** 不呼叫 LLM，回報這是掃描檔並建議改用原生 PDF

#### Scenario: 字型無法解碼
- **WHEN** 書目的 PDF 抽出的文字大部分是 `(cid:N)`
- **THEN** 不呼叫 LLM，回報字型無法解碼並建議改用其他版本的 PDF

#### Scenario: 未定稿
- **WHEN** 書目的 PDF 帶有未定稿標示
- **THEN** 照常生成，`warnings` 建議改用正式出版的 PDF

### Requirement: 剝除參考文獻但保留旁文
送進模型的文字 MUST 剝除參考文獻，但 MUST 保留排在全文之後的圖說與表格註等旁文，以及參考文獻之後以獨立標題行開始的附錄。

#### Scenario: 參考文獻之後的圖說
- **WHEN** 正文以參考文獻結尾，全文之後接有圖說
- **THEN** 參考文獻不送進模型，圖說仍送進模型

#### Scenario: 參考文獻之後的附錄
- **WHEN** 參考文獻之後有獨立的 Appendix 標題行
- **THEN** 參考文獻不送進模型，附錄仍送進模型

### Requirement: 長論文批次處理
以 Zotero 書目為來源，且剝除參考文獻後的文字超過單次上限（預設 120,000 字元，可由 `--max-chars` 或 `SLIDES_MAX_CHARS` 設定）時，系統 MUST 自動分批：在段落或頁的邊界切開，旁文歸入原頁所屬的批次，各批整理重點後合併成一份結果。系統 MUST NOT 截斷或遺漏正文。某批的重點因模型輸出上限而停止時，系統 MUST 把該批切小重做，切小後仍不完整則 MUST 視為該批失敗。合併各批重點時 MUST NOT 截斷；合計超過單次上限時 MUST 在合併前停止並回報。`warnings` MUST 註明批數。任何一批失敗時 MUST 停止並回報錯誤，MUST NOT 輸出缺段的結果。超過 6 批時 MUST 在呼叫 LLM 之前停止，並建議改用 Zotero 筆記產生。

#### Scenario: 一般長度的論文
- **WHEN** 剝除參考文獻後為 80,000 字元，上限為預設值
- **THEN** 全文一次送進模型，不分批

#### Scenario: 超過上限
- **WHEN** 剝除參考文獻後為 200,000 字元
- **THEN** 分成數批處理並合併為一份簡報，各批合起來涵蓋全部正文，`warnings` 註明批數

#### Scenario: 其中一批失敗
- **WHEN** 第二批的 LLM 呼叫失敗
- **THEN** 回報錯誤並指出是哪一批，不產生檔案，也不寫入 Zotero 筆記

#### Scenario: 某批重點達到輸出上限
- **WHEN** 第一批重點的 LLM 回應因輸出上限而停止
- **THEN** 該批切成兩半重做，以重做的結果合併；仍達上限時回報錯誤，不產生檔案，也不寫入 Zotero 筆記

#### Scenario: 各批重點合計超過上限
- **WHEN** 各批重點合計超過單次上限
- **THEN** 不呼叫合併的 LLM，回報錯誤並建議調高上限

#### Scenario: 整本書
- **WHEN** 文字需要超過 6 批
- **THEN** 不呼叫 LLM，說明長度並建議改用 Zotero 筆記產生

### Requirement: 由 Zotero 筆記產生簡報檔
`SlideRequest` MUST 接受一則或多則 Zotero 筆記作為唯一來源（與其他來源互斥），依指定順序合併內容，不讀取 PDF。筆記來自多篇論文時，主題 MUST 列出所有論文，每篇的筆記 MUST 以出處標題（作者、年份、題名）分隔，提示詞 MUST 要求每篇都涵蓋並有比較或整合；同一篇的多則筆記不加出處標題。來源是本工具產生且未經編修的筆記時，`warnings` MUST 建議先編修再使用。由筆記產生簡報時，`warnings` MUST 每次提醒內容可能超出筆記，並建議改用筆記轉摘要確認畫線（右鍵動作改走筆記轉摘要）。

指定 `zotero_note=True` 時，簡報 MUST 也存成第一個有所屬書目的來源筆記所屬書目的子筆記，使用獨立標籤 `claude-lit/notes-slides`，筆記內 MUST 列出來源筆記與論文。系統 MUST NOT 修改來源筆記，MUST NOT 覆寫摘要筆記；只有來源筆記相同且上次產生的筆記未經編修時才覆寫，否則另建新筆記。來源都是獨立筆記時 MUST 只產生簡報檔並在 `warnings` 說明。

#### Scenario: 指定一則自己寫的筆記
- **WHEN** 以 `--from-note NOTEKEY` 執行
- **THEN** 標題取自所屬書目（獨立筆記則取筆記標題），`warnings` 只有「內容可能超出筆記」的提醒

#### Scenario: 指定未編修的摘要筆記
- **WHEN** 指定的筆記由本工具產生且未經編修
- **THEN** 照常產生簡報檔，`warnings` 建議先編修

#### Scenario: 筆記不存在或沒有文字
- **WHEN** 指定的 key 不是筆記，或筆記沒有文字內容
- **THEN** 不呼叫 LLM，回報是哪一則筆記有問題

#### Scenario: 多篇論文的筆記
- **WHEN** 指定兩篇論文各一則筆記
- **THEN** 主題列出兩篇，送進模型的內容以「論文 1：出處」「論文 2：出處」分段，提示詞要求每篇都有投影片並有比較

#### Scenario: 筆記轉簡報也存成 Zotero 筆記
- **WHEN** 以 `--from-note NOTE1 NOTE2 --zotero-note` 執行，NOTE1 屬於書目 A
- **THEN** 產生簡報檔，並在書目 A 下新增帶 `claude-lit/notes-slides` 標籤的筆記，內容列出 NOTE1、NOTE2 與其論文；NOTE1、NOTE2 與 A 的摘要筆記都不變

#### Scenario: 以相同來源重跑
- **WHEN** 以相同的來源筆記再執行一次，上次產生的筆記未經編修
- **THEN** 覆寫上次產生的筆記；來源不同或已編修時另建新筆記

#### Scenario: 來源都是獨立筆記
- **WHEN** 指定的筆記都沒有所屬書目且要求存成筆記
- **THEN** 只產生簡報檔，`warnings` 說明未存成 Zotero 筆記

### Requirement: 簡報不含結尾頁
簡報 MUST 以內容投影片（結論或研究限制）結束。提示詞 MUST 禁止 Q&A、致謝、提問、待討論問題等結尾頁；解析後 MUST 移除標題符合這類結尾頁的最後幾張，MUST NOT 移除「綜合討論」等內容頁。Markdown 輸出 MUST NOT 附加 Thank You 頁。

#### Scenario: 模型加上提問頁
- **WHEN** 模型輸出的最後一張是「Journal Club 綜合討論與提問」
- **THEN** 輸出的簡報不含該頁

#### Scenario: 論文的綜合討論
- **WHEN** 最後一張標題是「綜合討論」
- **THEN** 保留

### Requirement: 預設最詳細
`slides` 的 CLI、API、MCP 與右鍵動作 MUST 預設 `comprehensive` 詳細程度；輸出上限 MUST 足以容納此模式的 15 張投影片與模型的思考 token。

#### Scenario: 未指定 detail
- **WHEN** 執行 `slides --zotero ITEM` 未指定 `--detail`
- **THEN** 以 comprehensive 生成

### Requirement: 不回傳沒有論文內容的提示詞
`render_slides_prompt` 收到 `zotero_item` 或 Zotero 筆記來源時 MUST 報錯並說明改用 `generate_slides`，MUST NOT 回傳缺少來源內容的提示詞。

#### Scenario: 以書目要求提示詞
- **WHEN** 以 `zotero_item` 呼叫 `render_slides_prompt`
- **THEN** 回報錯誤與替代做法
