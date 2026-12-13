# Tasks

## 1. 摘要與簡報的輸入
- [x] 1.1 `slides --zotero` 改用 `extract_pdf`；掃描檔報錯；警告併入 `SlideResult.warnings`
- [x] 1.2 參考文獻只從正文剝除，旁文保留（測試：References 之後仍有圖說）

## 2. 長論文批次處理
- [x] 2.1 上限與切批：`--max-chars`／`SLIDES_MAX_CHARS`；段落或頁邊界；旁文跟隨原頁
- [x] 2.2 每批整理、合併；進度、批數警告；任一批失敗即停止；超過 6 批停止
- [x] 2.3 測試：未超過上限只呼叫一次 LLM；各批合起來涵蓋全部正文，沒有遺漏或重複

## 3. 用 Zotero 筆記產生簡報檔
- [x] 3.1 讀取筆記（HTML → 文字，保留標題層級、條列與數學式）；`slides --from-note`；MCP `zotero_notes`；來源互斥檢查
- [x] 3.2 本工具產生且未編修的筆記發警告；筆記內的圖片無法讀取時發警告
- [x] 3.3 右鍵動作「筆記轉簡報檔」；`harness.mjs` 測試

## 4. 停止開發
- [x] 4.1 CLI：`zettel` 與非 Zotero 來源的 `slides` 在 stderr 提示一行；stdout、`--json`、結束碼不變
- [x] 4.2 MCP：工具說明與 `warnings`；`slides-prompt` 指定 `zotero_item` 時報錯
- [x] 4.3 README 雙語、`usage_guide.jinja2`、CLAUDE.md 以 Zotero 流程為主

## 4b. 本機驗收第一輪的修正（PR #9 留言）
- [x] 4b.1 每批重點的輸出上限提高到 16,000；供應商回報停止原因（`SlideMaker.last_truncated`），達上限時切半重做，仍不完整就停止
- [x] 4b.2 合併內容不截斷；合計超過上限時在合併前停止
- [x] 4b.3 參考文獻之後的 Appendix 標題行起保留附錄
- [x] 4b.4 `extract_pdf` 計算 `(cid:N)` 佔比：≥20% 停止、≥2% 警告（畫線候選一併受惠）
- [x] 4b.5 生成筆記的寫入紀錄加存正規化文字雜湊；版本號不同但文字相同（編輯器重存）仍視為未編修

## 5. 本機驗收（維護者）
- [ ] 5.1 雙欄、單欄論文各一篇：比較新舊摘要筆記，確認涵蓋討論與結論
- [ ] 5.2 一篇超過 120,000 字元的論文：批次處理的摘要涵蓋前、中、後段
- [ ] 5.3 從 Zotero 書目與筆記各產生 Markdown、PPTX 簡報檔
- [ ] 5.4 重新匯入右鍵動作；在 Zotero 選取筆記執行「筆記轉簡報檔」；掃描檔與未定稿的彈窗訊息
- [ ] 5.5 archive
