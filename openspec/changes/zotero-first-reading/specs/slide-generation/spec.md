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

### Requirement: 長論文的輸入取捨
送進模型的文字 MUST 剝除參考文獻，但 MUST 保留排在全文之後的圖說與表格註等旁文。總長超過 120,000 字元時，MUST 先捨棄旁文，仍超過才截去正文尾端；有捨棄或截斷時 MUST 在 `warnings` 說明。

#### Scenario: 參考文獻之後的圖說
- **WHEN** 正文以參考文獻結尾，全文之後接有圖說
- **THEN** 參考文獻不送進模型，圖說仍送進模型

#### Scenario: 一般長度的論文
- **WHEN** 剝除參考文獻後的全文為 80,000 字元
- **THEN** 全文都送進模型，不發截斷警告

#### Scenario: 超長論文
- **WHEN** 正文加旁文超過 120,000 字元，而正文未超過
- **THEN** 正文完整送進模型，旁文捨棄，並發警告

### Requirement: 提示詞渲染支援 Zotero 書目
`render_slides_prompt` MUST 支援 `zotero_item`，取得的標題與論文內容 MUST 與 `generate_slides` 相同。

#### Scenario: 以書目取得提示詞
- **WHEN** 以 `zotero_item` 呼叫 `render_slides_prompt`
- **THEN** 提示詞含該書目的標題與 PDF 內容
