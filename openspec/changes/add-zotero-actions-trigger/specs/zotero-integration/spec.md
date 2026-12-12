# zotero-integration Spec Delta

## ADDED Requirements

### Requirement: vault 輸出 profile
`generate_zotero_cards` MUST 接受 profile 名稱，依 `vault_profiles.yaml` 決定主筆記路徑、卡片路徑、模板與主筆記初始 frontmatter；設定檔 MUST 先找 cwd 的 `config/`，再用套件內建。路徑中的 `${VAR}` MUST 以環境變數展開，變數未設定時 MUST 拋錯並指名變數。未指定 profile 時 MUST 使用 `default`，輸出 MUST 與未加入 profile 前相同。指定不存在的 profile MUST 拋錯並列出可用名稱。

#### Scenario: act profile 的檔案位置
- **WHEN** 以 `act` profile 為 citekey `Bengio-2025` 生成卡片
- **THEN** 主筆記寫在 `{base}/Bengio-2025/Bengio-2025.md`，卡片寫在 `{base}/Bengio-2025/cards/`，`cards/Bengio-2025-*.md` 不含主筆記

#### Scenario: 環境變數未設定
- **WHEN** profile 的 base 為 `${PROGRAMVERSE_DIR}/ACT` 且未設定 `PROGRAMVERSE_DIR`
- **THEN** 拋出錯誤，訊息含 `PROGRAMVERSE_DIR`

### Requirement: 主筆記合併
主筆記不存在時 MUST 以模板建立。已存在時 MUST 只替換 `<!-- claude-lit:cards -->` 與 `<!-- /claude-lit:cards -->` 之間的卡片清單，並只更新 frontmatter 的 `card_count` 與 `updated`；其他 frontmatter 欄位與標記區外的內文 MUST 保持不變。找不到標記時 MUST NOT 改動主筆記，並在 `warnings` 回報。

#### Scenario: 重跑保留人寫欄位
- **WHEN** 人在主筆記填了 `conn` 並在清單外寫了段落，之後新增一條畫線再重跑
- **THEN** `conn` 與該段落不變，`card_count` 加 1，清單多一項

#### Scenario: 標記被刪除
- **WHEN** 主筆記沒有卡片清單標記
- **THEN** 主筆記內容不變，`warnings` 含主筆記路徑

### Requirement: act 卡片格式
`act` profile 的卡片 frontmatter MUST 含 `summary`，其值逐字等於 `annotationText`；卡片 MUST NOT 含任何 LLM 生成內容。

#### Scenario: summary 等於引文
- **WHEN** 標注文字為 `The leading AI companies...`
- **THEN** 卡片 frontmatter 的 `summary` 為同一字串

### Requirement: 機器可讀結果
`zotero-lit cards`、`zotero-lit highlights` 與 `slides` 加 `--json` 時，進度訊息 MUST 寫到 stderr，stdout MUST 只輸出一行 UTF-8 JSON；成功時 `ok` 為 true，失敗（含未預期例外）時 `ok` 為 false 並含 `error`，已知錯誤另含 `hint`。結束碼 MUST 為 0（成功）、1（執行錯誤）、2（參數錯誤）。`zotero-lit cards` 接受多個 ITEM 時 MUST 逐筆處理，單筆失敗不得中斷其他筆，JSON MUST 以 `results` 陣列逐筆回報，任一筆失敗時結束碼為 1。

#### Scenario: 失敗時仍輸出 JSON
- **WHEN** Zotero Local API 未啟用時以 `--json` 執行 `zotero-lit cards`
- **THEN** stdout 為一行 JSON，`ok` 為 false 且含 `hint`，結束碼為 1

#### Scenario: 多筆中一筆失敗
- **WHEN** 三個 ITEM 中一個沒有畫線
- **THEN** 另兩筆照常產生卡片，`results` 有三項，結束碼為 1

### Requirement: 防止重複執行
同一書目、同一動作 MUST 以鎖檔防止同時執行；鎖已存在時 MUST 立即以錯誤結束，hint 說明正在執行中。持有鎖的程序已不存在時 MUST 視為過期鎖並接手。每次執行 MUST 在 `output/logs/zotero-actions.log` 追加一行，含時間、動作、ITEM 與結果。

#### Scenario: 重複觸發
- **WHEN** 同一書目的摘要筆記正在生成時又觸發一次
- **THEN** 第二次立即結束，`ok` 為 false，hint 含「正在執行」
