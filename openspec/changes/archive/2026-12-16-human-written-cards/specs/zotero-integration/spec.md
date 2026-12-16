## MODIFIED Requirements

### Requirement: act 卡片格式
`act` 格式的卡片（`act`、`ideaverse`、`staging` 共用模板）MUST 只含原文、讀者寫的話與機械性的出處連結，MUST NOT 含 LLM 生成的內容。frontmatter MUST 含 `title`、`description`（逐字等於 `annotationText`）、`zotero_annotation`、`zotero_item`、`citekey`、`page` 與 `imported_from: zotero`；顏色有對應類型時 MUST 含 `type`。內文 MUST 依序為畫線原文引用、一行出處（主筆記連結與回跳 Zotero 的頁碼連結）、`## 說明`（置於最後，只含讀者筆記，可空）；除 `## 說明` 外 MUST NOT 有其他標題。被略過的圖片標注 MUST 在 `warnings` 回報數量。

#### Scenario: description 等於引文
- **WHEN** 標注文字為 `The leading AI companies...`
- **THEN** 卡片 frontmatter 的 `description` 為同一字串；內文第一段為該引文、第二段為出處行，唯一的標題是 `## 說明`；筆記只有一行時 `## 說明` 之後沒有任何內容

#### Scenario: 既有卡片不受新模板影響
- **WHEN** 以舊模板產生的卡片已存在，未加 `force` 重跑
- **THEN** 該卡片不變；主筆記只替換卡片清單標記區

## ADDED Requirements

### Requirement: 卡片標題與說明取自 Zotero 筆記
`act` 格式卡片的 `title` MUST 為 Zotero 筆記的第一個非空行；`## 說明` 下 MUST 為筆記第一行以外的部分（原樣保留換行，沒有就留空）。沒有筆記時 `title` MUST 取畫線開頭幾字，並在 `tags` 加 `card/untitled`。主筆記卡片清單的註解 MUST 只列筆記第一行以外的部分。

#### Scenario: 標題取自筆記第一行
- **WHEN** 黃色畫線的筆記為兩行：`知覺符號可實作概念系統` 與 `與 amodal 理論相對`
- **THEN** `title` 為第一行、`type` 為 `claim`；`## 說明` 下為第二行

#### Scenario: 沒寫筆記
- **WHEN** 紅色畫線沒有筆記
- **THEN** `title` 為畫線開頭幾字，`tags` 含 `card/untitled`，`type` 為 `finding`，`## 說明` 下為空

### Requirement: 畫線顏色規則
vault profile MAY 設定 `card_colors`（成卡的顏色）、`comment_colors`（有 Zotero 筆記才成卡的顏色）與 `color_types`（顏色 → 卡片 `type`）。內建 `act`、`ideaverse`、`staging` MUST 使用：黃 claim、紅 finding、洋紅 contrast、紫 hypothesis 成卡；藍 definition 有筆記才成卡；綠 method、橘 limitation 與灰不成卡。未設定 `card_colors` 的 profile（含 `default`）MUST 全部成卡。

指定 `colors` 時 MUST 以它為準、不套用 profile 的顏色規則。依規則不成卡的標注 MUST 按顏色在 `warnings` 回報數量，且 MUST NOT 列為孤兒。

#### Scenario: 綠色畫線留在 Zotero
- **WHEN** 書目有一條綠色畫線，以 `act` 轉成卡片
- **THEN** 不產生卡片，`warnings` 含「留在 Zotero」與 `green 1`，`orphans` 不含它

#### Scenario: 藍色畫線有筆記
- **WHEN** 兩條藍色畫線，只有一條寫了筆記
- **THEN** 只有寫了筆記的那條成卡，`type` 為 `definition`

#### Scenario: 明確指定顏色
- **WHEN** 以 `--colors green` 轉成卡片
- **THEN** 綠色畫線成卡，`type` 為 `method`
