# Proposal: human-written-cards

## Why

維護者決定（2026-12-15）：從 Zotero 轉出的新卡片全由人寫。ProgramVerse 舊卡的標題與 `## 說明` 由 LLM 生成，新卡要對齊 vault 的結構（`## 說明`、標題即主張），但內容只能是原文、讀者寫的話與機械性的出處連結。

另外，卡片數目前沒有篩選：每條畫線都成卡。依 2026-12-14 定案的顏色語意，顏色本身就是「這條是什麼、要不要成卡」的閱讀判斷。

依據：Vault 端調整建議 P1、P2（2026-12-14／15 定案）。

## What Changes

### 1. 顏色決定類型與是否成卡（P1）
- 黃 claim、紅 finding、洋紅 contrast、紫 hypothesis：成卡。
- 藍 definition：有寫 Zotero 筆記才成卡（「只在你的研究會沿用時成卡」，以是否寫了筆記為訊號）。
- 綠 method、橘 limitation：留在 Zotero；灰保留、不成卡。
- 規則寫在 `vault_profiles.yaml`（`card_colors`、`comment_colors`、`color_types`），`staging`、`act`、`ideaverse` 共用；`--colors` 指定時以它為準。不成卡的數量按顏色列入 `warnings`。
- `default` profile 不受影響。

### 2. 全人工卡片格式（P2）
- `title`：Zotero 筆記第一行；沒寫筆記時取畫線開頭幾字，並加 `card/untitled` 標籤。
- `description`：畫線原文（逐字）。
- `type`：由顏色決定。
- `imported_from: zotero`：與舊卡區分。
- 內文：畫線原文引用 → 一行出處（主筆記連結＋開到該畫線的頁碼連結）→ `## 說明`（筆記第一行以外的部分，可空）。出處行放在 `## 說明` 之前，空的說明才是真正空白，vault 的 kb_manager 也不會把出處行讀成 description（AI_workbench issue #1）。
- 不含「連結網絡」「個人筆記」「待解問題」「來源脈絡」等段落，也沒有任何 LLM 生成的文字。
- 主筆記卡片清單的「註解」只列筆記第一行以外的部分（第一行已是標題）。

### 不在本次範圍
- vault 端規則（`annotation-notes.md` 是否要求 `## 說明` 非空）由本機 session 確認。
- 匯入新卡的 commit 標 `Committed-By`：屬 vault 端匯入流程。
- `ideaverse` 改為只輸出文獻筆記（P5）未定案。

## Impact

- 程式：`api/vault_profiles.py`、`api/zotero.py`
- 設定與模板：`config/vault_profiles.yaml`、`templates/markdown/zotero_act_card.jinja2`（與套件內建副本）
- 規格：`zotero-integration`（修改「act 卡片格式」、新增「畫線顏色規則」）
- 既有卡片不受影響；`--force` 才以新格式重新輸出
