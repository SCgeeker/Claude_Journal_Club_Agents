# 待辦：Zotero–Obsidian 工作流

尚未成案的項目。成案時另開 `openspec/changes/<name>/`，並從這裡移除。

- [ ] **供應商錯誤被最後備援蓋掉**：多個 LLM 供應商依序失敗時，只顯示最後一個的錯誤，看不到真正原因（例：主要供應商額度用盡，畫面卻顯示備援模型已停用）。應列出每個供應商各自的錯誤。
- [ ] **NVIDIA 預設模型已停用**：`meta/llama-3.1-8b-instruct` 自 2026-08-26 起回傳 410。需更換預設模型，並同步更新文件。
- [ ] **Zotero 筆記的 LaTeX 不會自動轉成數學式**：簡報寫回 Zotero 子筆記後，算式仍是 LaTeX 原始碼，須手動轉換。
- [ ] **未定稿警告的缺口**（2026-12-12 以可讀 PDF 2,286 份核對：判定 118 份，其中 116 份正確）：
  - 誤報 2 份：參考文獻提到 bioRxiv／medRxiv preprint。改為比對浮水印完整字樣（`biorxivpreprintdoi`、`medrxivpreprintdoi`、`notcertifiedbypeerreview`）。
  - 漏掉 20 份「未經同儕審查」標示（如 `This paper has not been peer reviewed`、PeerJ Preprints、Preprints.org）；PR #6 的規則表未列此類。
  - 漏掉舊式 arXiv 編號（如 `arXiv:cmp-lg/9805006v1`）2 份，以及第 2 頁起才出現「Accepted Manuscript」的 2 份。
- [ ] **版面判定的已知退步**：右欄多為小字參考文獻的雙欄頁會被判為單欄，且沒有警告；部分期刊首頁（文章資訊與摘要並排）無法可靠判定，目前只發警告。
- [ ] **右鍵動作的彈窗太寬**：錯誤訊息過長時超出螢幕左側，看不到開頭。應先顯示簡短原因，並把路徑與提示分行。
- [ ] **右鍵動作的安裝容易出錯**：實測遇到四種狀況：只填 Name 沒填 Menu Label（選單不出現）、快捷鍵誤記為單獨的 `Alt`、貼到路徑未填的範本、手改路徑打錯。應提供指令產生已填好路徑的 Actions & Tags 匯入檔（`type: ActionsTagsBackup` 的 `.yml`），README 改為匯入步驟。

已完成：PDF 版面抽取 → `changes/archive/`（layout-aware-extraction）、Zotero 右鍵動作（add-zotero-actions-trigger）
