# Proposal: add-zotero-actions-trigger

## Why

摘要筆記、畫線候選、畫線轉卡片三個指令都已完成，但每次都要開終端機輸入指令，卡片也要手動搬進 vault。
`zotero-lit cards` 的輸出（`{citekey}-index.md` 與卡片同層、frontmatter 為 `lit-index`）和 ProgramVerse 的
ACT 結構（`ACT/0️⃣Annotation/{citekey}/{citekey}.md` + `cards/`，主筆記帶 `concept/anno`、`annotated`、
`conn`、`geared`、`card_count`）不相容，card-review 等 skills 讀不進去。

方案評估（2026-12-12，使用者選定 A 案）：不寫 Zotero 外掛，用 Actions & Tags（已支援 Zotero 10）在右鍵選單
呼叫既有 CLI。Zotero 每 6–10 週發一個大版本，自寫外掛要持續追相容；邏輯留在已測試的 Python 裡。

## What Changes

1. **vault 輸出 profile**：`vault_profiles.yaml`（套件內建，`config/` 可覆蓋）定義主筆記與卡片路徑、模板、
   初始 frontmatter。內建 `default`（現行行為不變）、`act`、`ideaverse`。`zotero-lit cards --profile`、
   MCP `zotero_annotation_cards(profile=)`。
2. **主筆記合併**：重跑時只更新標記區內的卡片清單與 `card_count`、`updated`，人寫的欄位與內文不動。
   主筆記已存在但沒有標記（其他流程匯入的論文）時，不寫入任何檔案並回報錯誤。
3. **卡片格式（act）**：檔名 `{citekey}-NNN.md`，以 frontmatter 的 `zotero_annotation` 對應標注，重跑不重新編號；
   `description` 為逐字引文；區段依序為說明（留空）、連結網絡、來源脈絡、個人筆記、待解問題。不產生任何 LLM 內容。
   依據：ProgramVerse `.claude/rules/annotation-notes.md` 與 116 篇、3,331 張既有卡片（PR #7 本機檢查）。
4. **機器可讀結果**：`zotero-lit cards`、`zotero-lit highlights`、`slides` 加 `--json`：進度改寫 stderr，
   stdout 最後一行為結果 JSON（`ok`、`action`、計數、路徑、`warnings`；失敗時 `error`、`hint`）。
   結束碼 0 成功、1 錯誤、2 參數錯誤。`cards` 接受多個 ITEM。
5. **防重複與紀錄**：同一書目同一動作以鎖檔防重複執行；每次執行寫一行到 `output/logs/zotero-actions.log`。
6. **Actions & Tags 腳本**：`scripts/zotero-actions/` 附四個動作的腳本與安裝說明。

## Impact

- 修改：`api/zotero.py`（`generate_zotero_cards`）、`api/models`（request/result 欄位）、`cli/zotero_lit.py`、
  `cli/slides.py`、`mcp_server/server.py`
- 新增：`resources/config/vault_profiles.yaml`、`resources/templates/markdown/zotero_act_*.jinja2`、
  `scripts/zotero-actions/`
- 相容：未指定 `--profile` 時輸出與現行完全相同；不加 `--json` 時 CLI 輸出不變。
- 不含：薄外掛、候選轉原生畫線、`closeTab` 自動觸發。
- 風險：ProgramVerse 的格式由本機檢查比對確認（`access` 為網址、`type` 為 BibTeX 類型，維護者 2026-12-12 確認）。
