# 待辦：Zotero–Obsidian 工作流

尚未成案的項目。成案時另開 `openspec/changes/<name>/`，並從這裡移除。

- [ ] **`slides --pdf` 與 `zettel` 仍用舊的抽字程式**：版面感知抽取只用在 Zotero 流程。雙欄論文的左右欄會交錯，卡片引文因此對不回原文而被抹除（2026-12-13 以 Rastle-2023 實測：11 張抹除 10 張；單欄的 Beller-2025 抹除 4 張）。應改用同一套抽取。
- [ ] **期刊首頁的版面判定**：文章資訊與摘要並排的首頁，部分無法可靠判定，目前只發警告。
- [ ] **未定稿警告仍漏的寫法**：`This preprint has been peer reviewed, but not copyedited by the journal`（全庫 1 份，Gehlbach-2021）。

已完成：PDF 版面抽取 → `changes/archive/`（layout-aware-extraction）、Zotero 右鍵動作（add-zotero-actions-trigger）、右鍵動作匯入檔（add-zotero-actions-installer）、既有問題修正（fix-zotero-backlog）
