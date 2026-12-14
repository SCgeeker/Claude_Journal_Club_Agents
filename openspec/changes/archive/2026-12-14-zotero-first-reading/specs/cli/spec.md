# cli Spec Delta

## ADDED Requirements

### Requirement: 停止開發的用法顯示提示
執行 `zettel`，或以 Zotero 書目與筆記以外的來源（PDF、URL、知識庫、只給主題）執行 `slides` 時，CLI MUST 在 stderr 顯示一行提示，說明該用法已停止開發，並指出對應的 Zotero 指令。提示 MUST NOT 改變 stdout、結束碼與輸出檔案。以 `--zotero` 或 `--from-note` 執行 `slides` 時 MUST NOT 顯示提示。

#### Scenario: 執行 zettel
- **WHEN** 執行 `zettel --pdf paper.pdf`
- **THEN** stderr 有一行停止開發的提示，卡片照常產生，結束碼不變

#### Scenario: 從 Zotero 書目產生簡報檔
- **WHEN** 執行 `slides --zotero ITEM`
- **THEN** 不顯示停止開發的提示

### Requirement: 文件以 Zotero 流程為主
README（雙語）與 `guide` 的說明 MUST 先介紹 Zotero 閱讀流程（畫線候選、摘要筆記、轉成卡片、筆記轉摘要、從書目或筆記產生簡報檔），並把停止開發的用法集中在單獨一節，註明功能仍可使用。

#### Scenario: guide 建議指令
- **WHEN** 執行 `guide`
- **THEN** 說明先列 Zotero 流程，`zettel` 標示為停止開發

### Requirement: Zotero 筆記與卡片編號指令
`zotero-lit` MUST 提供 `notes-summary NOTE... [--note] [--output] [--language] [--json]`（筆記轉摘要）與 `import-numbers DIR [--item KEY]`（從既有卡片資料夾匯入編號，唯讀）。`notes-summary --json` 的結果 MUST 以逗號串接的筆記 key 為識別。`zotero-lit actions --profile` 的預設 MUST 為 `staging`。

#### Scenario: 右鍵動作呼叫筆記轉摘要
- **WHEN** 執行 `zotero-lit notes-summary NOTE1 NOTE2 --note --json`
- **THEN** stdout 只有一行 JSON，`action` 為 `notes-summary`，`item` 為 `NOTE1,NOTE2`

#### Scenario: 匯入不存在的資料夾
- **WHEN** 執行 `zotero-lit import-numbers` 指向不存在的資料夾
- **THEN** 結束碼為 1，說明原因
