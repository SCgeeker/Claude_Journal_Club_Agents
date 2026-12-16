# 待辦：Zotero–Obsidian 工作流

尚未成案的項目。成案時另開 `openspec/changes/<name>/`，並從這裡移除。

- [ ] **期刊首頁的版面判定**：文章資訊與摘要並排的首頁，部分無法可靠判定，目前只發警告。
- [ ] **未定稿警告仍漏的寫法**：`This preprint has been peer reviewed, but not copyedited by the journal`（全庫 1 份，Gehlbach-2021）。
- [ ] **畫線候選的長論文**：超過 120,000 字元時只就前段挑選（有警告）。摘要已有批次處理，評估套用同一做法。
- [ ] **Zotero 卡片與 vault 既有卡片檔名衝突**：新卡從 001 編號，與 vault 既有 `{citekey}-NNN.md`（多為 AI 卡片，沒有 `zotero_annotation`，`import-numbers` 無法匯入）同名，複製會覆蓋卡片與主筆記。ProgramVerse 有 115 個論文資料夾含編號卡片。2026-12-16 維護者決定：由各 vault 的主責 session 依管理政策處理，本專案只輸出到 `output/`、不先開發；vault 端提出需求（例如指定起始編號）時再評估。
- [ ] **圖片標注的註解未進卡片**：框選圖片不轉成卡片，連同讀者寫的註解一併略過（Bocanegra-2022 有 6 條），目前只警告圖片數。
- [ ] **筆記轉摘要的細節**：重寫後的轉述偶有殘字（10 次中 1 次）；AI 摘要筆記的「claude-lit 生成」說明行被當成摘錄；跨篇比較通過核對的比例偏低。
- [ ] **簡報摘要筆記沒有逐條核對原文**：Poldrack-2026 第 1 章約百條中有 3 條轉述超出原文（如把 on par with human coders 寫成「達到甚至超越」、把一個案例寫成「往往是主因」、把只提到預先註冊寫成「提供重要基礎設施」）。可評估沿用筆記轉摘要的轉述核對（另一次模型呼叫比對該段原文），或只標示未核對。2026-12-16 本機驗收發現，待維護者決定。
- [ ] **移除停止開發的工具**：`zettel` 與非 Zotero 來源的 `slides`。使用一學期後再評估（自 2026-12-14 起），移除前確認沒有人依賴。

已完成：全人工卡片與顏色規則（human-written-cards）、分章節 PDF（chapter-pdf-attachments）、Zotero 優先的閱讀流程（zotero-first-reading）、PDF 版面抽取 → `changes/archive/`（layout-aware-extraction）、Zotero 右鍵動作（add-zotero-actions-trigger）、右鍵動作匯入檔（add-zotero-actions-installer）、既有問題修正（fix-zotero-backlog）
