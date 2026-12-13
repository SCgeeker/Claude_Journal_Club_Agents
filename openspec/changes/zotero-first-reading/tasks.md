# Tasks

## 1. 摘要與簡報的輸入
- [ ] 1.1 `slides --zotero` 改用 `extract_pdf`；掃描檔報錯；警告併入 `SlideResult.warnings`
- [ ] 1.2 參考文獻只從正文剝除，旁文保留（測試：References 之後仍有圖說）
- [ ] 1.3 上限 120,000；超過時先捨旁文、再截正文並警告
- [ ] 1.4 `render_slides_prompt` 支援 `zotero_item`，與 `generate_slides` 共用同一段取文程式

## 2. 停止開發的提示
- [ ] 2.1 CLI：`zettel` 與非 Zotero 來源的 `slides` 在 stderr 提示一行；stdout、`--json`、結束碼不變
- [ ] 2.2 MCP：工具說明與 `warnings`
- [ ] 2.3 README 雙語、`usage_guide.jinja2`、CLAUDE.md 以 Zotero 流程為主

## 3. 本機驗收（維護者）
- [ ] 3.1 雙欄、單欄、長篇（>50,000 字元）各一篇：比較新舊摘要筆記，確認涵蓋討論與結論
- [ ] 3.2 從 Zotero 書目產生 Markdown 與 PPTX 簡報檔
- [ ] 3.3 右鍵「摘要筆記」：掃描檔與未定稿的彈窗訊息
- [ ] 3.4 archive；從 `openspec/BACKLOG.md` 移除對應項目
