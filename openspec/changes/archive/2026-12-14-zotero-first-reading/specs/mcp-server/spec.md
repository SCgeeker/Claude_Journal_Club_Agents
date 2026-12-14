# mcp-server Spec Delta

## ADDED Requirements

### Requirement: MCP 標示停止開發的工具
`generate_zettel`、`zettel-prompt` 與 `slides-prompt` 的說明 MUST 以「停止開發」開頭，並指出替代工具（卡片為 `zotero_annotation_cards`，簡報為 `generate_slides` 的 Zotero 來源）。`generate_zettel`，以及以 Zotero 書目與筆記以外的來源呼叫 `generate_slides` 時，結果的 `warnings` MUST 含同樣的提示。工具 MUST 仍可被發現與呼叫。

#### Scenario: 呼叫 generate_zettel
- **WHEN** client 呼叫 `generate_zettel`
- **THEN** 照常回傳結果，`warnings` 含停止開發的提示與替代工具名稱

#### Scenario: 以 Zotero 書目呼叫 generate_slides
- **WHEN** client 以 `zotero_item` 呼叫 `generate_slides`
- **THEN** `warnings` 不含停止開發的提示

### Requirement: MCP 筆記轉摘要
MCP MUST 提供 `zotero_notes_summary` 工具，參數與 `zotero-lit notes-summary` 對應（`zotero_notes`、`zotero_note`、`language`、`output_path` 等），回傳重點、捨棄數、比較、尚未畫線與 Zotero 筆記 key。以 `zotero_notes` 呼叫 `generate_slides` 時，`warnings` MUST 提醒內容可能超出筆記。

#### Scenario: 工具可被發現
- **WHEN** client 列出工具
- **THEN** 清單含 `zotero_notes_summary`
