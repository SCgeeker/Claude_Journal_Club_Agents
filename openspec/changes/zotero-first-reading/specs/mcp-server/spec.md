# mcp-server Spec Delta

## ADDED Requirements

### Requirement: MCP 標示停止開發的工具
`generate_zettel` 與 `zettel-prompt` 的說明 MUST 以「停止開發」開頭，並指出改用 `zotero_annotation_cards`。`generate_zettel`，以及以 Zotero 書目以外的來源呼叫 `generate_slides` 時，結果的 `warnings` MUST 含同樣的提示。工具 MUST 仍可被發現與呼叫。

#### Scenario: 呼叫 generate_zettel
- **WHEN** client 呼叫 `generate_zettel`
- **THEN** 照常回傳結果，`warnings` 含停止開發的提示與替代工具名稱

#### Scenario: 以 Zotero 書目呼叫 generate_slides
- **WHEN** client 以 `zotero_item` 呼叫 `generate_slides`
- **THEN** `warnings` 不含停止開發的提示
