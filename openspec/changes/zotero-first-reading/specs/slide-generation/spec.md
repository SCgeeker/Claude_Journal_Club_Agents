# slide-generation Spec Delta

## ADDED Requirements

### Requirement: Zotero 來源使用版面感知抽取
以 `zotero_item` 生成簡報檔或摘要筆記時，系統 MUST 使用與畫線候選相同的版面感知抽取。掃描檔 MUST 停止處理並回報錯誤；未定稿、封面與版面警告 MUST 列入 `SlideResult.warnings`。

#### Scenario: 雙欄論文
- **WHEN** 以雙欄論文的 Zotero 書目生成摘要
- **THEN** 送進模型的文字先為完整左欄再為右欄，不逐行交錯

#### Scenario: 掃描檔
- **WHEN** 書目的 PDF 是掃描檔
- **THEN** 不呼叫 LLM，回報這是掃描檔並建議改用原生 PDF

#### Scenario: 未定稿
- **WHEN** 書目的 PDF 帶有未定稿標示
- **THEN** 照常生成，`warnings` 建議改用正式出版的 PDF

### Requirement: 剝除參考文獻但保留旁文
送進模型的文字 MUST 剝除參考文獻，但 MUST 保留排在全文之後的圖說與表格註等旁文。

#### Scenario: 參考文獻之後的圖說
- **WHEN** 正文以參考文獻結尾，全文之後接有圖說
- **THEN** 參考文獻不送進模型，圖說仍送進模型

### Requirement: 長論文批次處理
以 Zotero 書目為來源，且剝除參考文獻後的文字超過單次上限（預設 120,000 字元，可由 `--max-chars` 或 `SLIDES_MAX_CHARS` 設定）時，系統 MUST 自動分批：在段落或頁的邊界切開，旁文歸入原頁所屬的批次，各批整理重點後合併成一份結果。系統 MUST NOT 截斷或遺漏正文。`warnings` MUST 註明批數。任何一批失敗時 MUST 停止並回報錯誤，MUST NOT 輸出缺段的結果。超過 6 批時 MUST 在呼叫 LLM 之前停止，並建議改用 Zotero 筆記產生。

#### Scenario: 一般長度的論文
- **WHEN** 剝除參考文獻後為 80,000 字元，上限為預設值
- **THEN** 全文一次送進模型，不分批

#### Scenario: 超過上限
- **WHEN** 剝除參考文獻後為 200,000 字元
- **THEN** 分成數批處理並合併為一份簡報，各批合起來涵蓋全部正文，`warnings` 註明批數

#### Scenario: 其中一批失敗
- **WHEN** 第二批的 LLM 呼叫失敗
- **THEN** 回報錯誤並指出是哪一批，不產生檔案，也不寫入 Zotero 筆記

#### Scenario: 整本書
- **WHEN** 文字需要超過 6 批
- **THEN** 不呼叫 LLM，說明長度並建議改用 Zotero 筆記產生

### Requirement: 由 Zotero 筆記產生簡報檔
`SlideRequest` MUST 接受一則或多則 Zotero 筆記作為唯一來源（與其他來源互斥），依指定順序合併內容，不讀取 PDF。此來源 MUST 只輸出簡報檔，MUST NOT 寫回 Zotero。來源是本工具產生且未經編修的筆記時，`warnings` MUST 建議先編修再使用。

#### Scenario: 指定一則自己寫的筆記
- **WHEN** 以 `--from-note NOTEKEY` 執行
- **THEN** 簡報內容只根據該筆記，標題取自所屬書目（獨立筆記則取筆記標題），不發來源警告

#### Scenario: 指定未編修的摘要筆記
- **WHEN** 指定的筆記由本工具產生且未經編修
- **THEN** 照常產生簡報檔，`warnings` 建議先編修

#### Scenario: 筆記不存在或沒有文字
- **WHEN** 指定的 key 不是筆記，或筆記沒有文字內容
- **THEN** 不呼叫 LLM，回報是哪一則筆記有問題

#### Scenario: 同時要求寫回 Zotero
- **WHEN** 同時指定筆記來源與 `zotero_note=True`
- **THEN** request 驗證失敗

### Requirement: 不回傳沒有論文內容的提示詞
`render_slides_prompt` 收到 `zotero_item` 或 Zotero 筆記來源時 MUST 報錯並說明改用 `generate_slides`，MUST NOT 回傳缺少來源內容的提示詞。

#### Scenario: 以書目要求提示詞
- **WHEN** 以 `zotero_item` 呼叫 `render_slides_prompt`
- **THEN** 回報錯誤與替代做法
