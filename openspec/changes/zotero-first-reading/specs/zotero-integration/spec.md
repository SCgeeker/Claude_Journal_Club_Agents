# zotero-integration Spec Delta

## MODIFIED Requirements

### Requirement: 產生右鍵動作匯入檔
`zotero-lit actions` MUST 產生 Actions & Tags 可匯入的 YAML，含摘要筆記、畫線候選、條目轉成卡片、閱讀器轉成卡片、筆記轉簡報檔五個動作，並填好本機的專案位置。每個動作 MUST 有選單標籤與正確的選單位置，且 MUST NOT 設定快捷鍵。動作的 key MUST 固定，使重新匯入時覆蓋舊版而不重複。預設輸出位置 MUST 不進版控。

#### Scenario: 產生匯入檔
- **WHEN** 在專案目錄執行 `zotero-lit actions`
- **THEN** 產生含五個動作的 YAML，內容沒有未替換的預留路徑，並顯示檔案位置與匯入步驟

#### Scenario: 重新產生
- **WHEN** 連續執行兩次
- **THEN** 兩份檔案的動作 key 相同

#### Scenario: 路徑含空白或非 ASCII 字元
- **WHEN** 專案位置或 `uv` 路徑含空白、中文或反斜線
- **THEN** 產生的 YAML 可正確解析，腳本語法正確，且路徑與原值相同

#### Scenario: 選取筆記執行筆記轉簡報檔
- **WHEN** 在 Zotero 選取一則或多則筆記並執行「筆記轉簡報檔」
- **THEN** 以這些筆記產生簡報檔並存成 Zotero 筆記（`--zotero-note`），彈窗顯示輸出檔位置與警告

#### Scenario: 選取範圍含 PDF 畫線
- **WHEN** 腳本收到的選取含 PDF 畫線
- **THEN** 只處理筆記，彈窗說明略過幾個項目，並建議先用「從注釋新增筆記」；只有畫線時不執行

#### Scenario: 執行紀錄
- **WHEN** 右鍵動作成功完成
- **THEN** `output/logs/zotero-actions.log` 記錄輸出檔、Zotero 筆記 key 與警告數

#### Scenario: 選取的不是筆記
- **WHEN** 選取書目而不是筆記時執行「筆記轉簡報檔」
- **THEN** 彈窗說明請選取筆記，不執行
