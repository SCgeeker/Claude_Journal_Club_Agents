# zotero-integration Spec Delta

## ADDED Requirements

### Requirement: vault 輸出 profile
`generate_zotero_cards` MUST 接受 profile 名稱，依 `vault_profiles.yaml` 決定主筆記路徑、卡片資料夾、模板與主筆記初始 frontmatter；設定檔 MUST 先找 cwd 的 `config/`，再用套件內建。路徑中的 `${VAR}` MUST 以環境變數展開，變數未設定時 MUST 拋錯並指名變數。未指定 profile 時 MUST 使用 `default`，輸出 MUST 與未加入 profile 前相同。指定不存在的 profile MUST 拋錯並列出可用名稱。

#### Scenario: act profile 的檔案位置
- **WHEN** 以 `act` profile 為 citekey `Bengio-2025` 生成卡片
- **THEN** 主筆記寫在 `{base}/Bengio-2025/Bengio-2025.md`，卡片寫在 `{base}/Bengio-2025/cards/`，`cards/Bengio-2025-*.md` 不含主筆記

#### Scenario: 環境變數未設定
- **WHEN** profile 的 base 為 `${PROGRAMVERSE_DIR}/ACT` 且未設定 `PROGRAMVERSE_DIR`
- **THEN** 拋出錯誤，訊息含 `PROGRAMVERSE_DIR`

### Requirement: profile 卡片編號
profile 輸出的卡片檔名 MUST 為 `{citekey}-NNN.md`（至少三位數的連續編號），並在 frontmatter 以 `zotero_annotation` 記錄對應的標注 key。重跑時 MUST 以 `zotero_annotation` 辨認既有卡片；新標注 MUST 依閱讀順序接在資料夾內最大編號之後；既有卡片 MUST NOT 重新編號，未加 `force` 時 MUST NOT 覆寫。

#### Scenario: 新畫線接在最後
- **WHEN** 已有 `-001`、`-002` 兩張卡，之後在論文開頭新增一條畫線再重跑
- **THEN** 新卡為 `-003`，`-001`、`-002` 的檔名與內容不變

### Requirement: 主筆記合併
主筆記不存在時 MUST 以模板建立。沒有帶 `<!-- claude-lit:cards -->` 與 `<!-- /claude-lit:cards -->` 標記的 `{citekey}.md`，而論文資料夾內有任何 `.md` 主筆記（不論檔名），或卡片資料夾內有沒有 `zotero_annotation` 的卡片時，MUST NOT 寫入任何檔案（含 `force`），並以錯誤結束、說明原因。已存在且有標記時 MUST 只替換標記之間的卡片清單，並只更新 frontmatter 的 `card_count` 與 `updated`；其他 frontmatter 欄位與標記外的內文 MUST 保持不變。卡片清單與 `card_count` MUST 涵蓋卡片資料夾內全部編號卡片，不受本次類型或顏色篩選影響。改寫既有檔案時 MUST 保留其原本的換行字元；新檔 MUST 使用 LF。

#### Scenario: 重跑保留人寫欄位
- **WHEN** 人在主筆記填了 `conn` 並在清單外寫了段落，之後新增一條畫線再重跑
- **THEN** `conn` 與該段落不變，`card_count` 加 1，清單多一項

#### Scenario: 其他流程匯入的論文
- **WHEN** 主筆記已存在、沒有卡片清單標記，`cards/` 內已有 30 張卡
- **THEN** 結束時為錯誤，vault 內所有檔案與執行前相同

#### Scenario: 主筆記檔名與資料夾不同
- **WHEN** 資料夾 `Horchak-2024a/` 內只有 `Horchak-2024.md` 與 30 張舊卡
- **THEN** 結束時為錯誤，資料夾內所有檔案與執行前相同

#### Scenario: 以顏色篩選重跑
- **WHEN** 先匯入全部顏色的畫線，再只取黃色重跑
- **THEN** 其他顏色的卡片不被列為孤兒，`card_count` 不變

#### Scenario: 保留換行
- **WHEN** 主筆記為 CRLF，新增畫線後重跑
- **THEN** 主筆記仍全為 CRLF

### Requirement: 孤兒卡片
卡片 frontmatter 的 `zotero_annotation` 在該書目的 Zotero 標注中（不論類型與顏色）已不存在時，MUST 回報於 `orphans` 且不刪除；沒有 `zotero_annotation` 的卡片 MUST NOT 列為孤兒。

#### Scenario: 人寫的卡片
- **WHEN** 卡片資料夾內有一張沒有 `zotero_annotation` 的卡
- **THEN** 它不出現在 `orphans`

### Requirement: act 卡片格式
`act` profile 的卡片 frontmatter MUST 含 `description`，其值逐字等於 `annotationText`；卡片 MUST 依序含「說明」「連結網絡」「來源脈絡」「個人筆記」「待解問題」區段，且 MUST NOT 含任何 LLM 生成內容。主筆記 MUST 依序含卡片清單、含「概念網絡圖」的標題與 `# Connection Gear`；frontmatter 的 `type` MUST 為 BibTeX entry type（無對應者為 `misc`），`access` MUST 為書目網址，無網址時為 DOI 連結，`authors` MUST 為 `Last, F., & Last, F.` 格式。被略過的圖片標注 MUST 在 `warnings` 回報數量。

#### Scenario: description 等於引文
- **WHEN** 標注文字為 `The leading AI companies...`
- **THEN** 卡片 frontmatter 的 `description` 為同一字串，「說明」區段為空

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
