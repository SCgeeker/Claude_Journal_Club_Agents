# zettel-generation Spec Delta

## ADDED Requirements

### Requirement: zettel 生成停止開發
由模型直接從 PDF 或 URL 產生卡片的功能 MUST 維持可用，但停止新增功能與改善品質；卡片產生以 Zotero 標注為主（見 zotero-integration）。移除此功能 MUST 另案提出，並 MUST NOT 影響既有卡片檔與知識庫資料。

#### Scenario: 停止開發期間仍可使用
- **WHEN** 使用者以原有參數執行 `zettel`
- **THEN** 輸出格式與 grounding gate 的行為與先前相同
