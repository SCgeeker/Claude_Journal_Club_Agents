# zotero-integration Spec Delta

## ADDED Requirements

### Requirement: 產生右鍵動作匯入檔
`zotero-lit actions` MUST 產生 Actions & Tags 可匯入的 YAML，含摘要筆記、畫線候選、條目轉成卡片、閱讀器轉成卡片四個動作，並填好本機的專案位置。每個動作 MUST 有選單標籤與正確的選單位置，且 MUST NOT 設定快捷鍵。動作的 key MUST 固定，使重新匯入時覆蓋舊版而不重複。預設輸出位置 MUST 不進版控。

#### Scenario: 產生匯入檔
- **WHEN** 在專案目錄執行 `zotero-lit actions`
- **THEN** 產生含四個動作的 YAML，內容沒有未替換的預留路徑，並顯示檔案位置與匯入步驟

#### Scenario: 重新產生
- **WHEN** 連續執行兩次
- **THEN** 兩份檔案的動作 key 相同

#### Scenario: 路徑含空白或非 ASCII 字元
- **WHEN** 專案位置或 `uv` 路徑含空白、中文或反斜線
- **THEN** 產生的 YAML 可正確解析，腳本語法正確，且路徑與原值相同

### Requirement: 自動偵測 uv
產生時未指定 `--uv`，腳本 MUST 在執行時依序尋找使用者資料夾下的 `.local/bin` 與系統 PATH。找不到時 MUST 在彈窗說明如何以 `--uv` 指定，MUST NOT 嘗試執行不存在的路徑。指定 `--uv` 時 MUST 使用該路徑。

#### Scenario: uv 在預設位置
- **WHEN** `uv` 由官方安裝程式裝在預設位置，且未指定 `--uv`
- **THEN** 右鍵動作可直接執行，不需修改腳本

#### Scenario: 找不到 uv
- **WHEN** 預設位置與 PATH 都沒有 `uv`
- **THEN** 彈窗說明找不到 `uv` 與指定方式

### Requirement: 彈窗訊息可讀
右鍵動作的彈窗 MUST 先顯示簡短結果或原因，提示與檔案路徑 MUST 分行顯示，過長的單行 MUST 換行或縮短，使訊息開頭不超出螢幕。完整訊息 MUST 保留在 `output/logs/zotero-actions.log`。

#### Scenario: 已有論文被擋下
- **WHEN** 對主筆記不是本工具建立的論文執行「轉成卡片」
- **THEN** 彈窗第一行即可看到書目與「主筆記已存在」，路徑與處理方式另起一行

### Requirement: 公開檔案不含個人路徑
版控中的右鍵動作檔案 MUST NOT 含任何使用者的本機路徑；腳本 MUST 只有一份來源，四個動作由參數區分。

#### Scenario: 檢查版控內容
- **WHEN** 掃描套件內的腳本模板
- **THEN** 專案位置與 `uv` 路徑都是待填參數，沒有實際路徑
