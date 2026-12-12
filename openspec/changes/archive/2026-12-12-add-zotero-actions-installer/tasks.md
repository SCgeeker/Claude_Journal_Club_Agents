# Tasks

- [x] 1. 四個 JS 合併為套件內的單一模板；路徑以安全的字串跳脫填入
- [x] 2. `zotero-lit actions [--uv PATH] [--out FILE]`：產生匯入檔並印出匯入步驟；固定 key
- [x] 3. 執行時偵測 `uv`（預設位置 → PATH → 報錯），Windows 路徑用反斜線
- [x] 4. 彈窗：簡短原因優先，提示與路徑分行，長行換行
- [x] 5. 測試：YAML 可解析、沒有預留路徑、key 固定、路徑含空白／中文／反斜線、四段腳本語法正確；`harness.mjs` 改讀產生的 YAML
- [x] 6. 移除 `scripts/zotero-actions/*.js`；README 雙語與安裝說明改為匯入步驟，並註明先刪除手動建立的動作、專案搬家後需重新產生
- [x] 7. 本機實測（2026-12-13，Zotero 10.0.10、Actions & Tags 2.6.3、Windows 11）：匯入成功；未指定 `--uv` 可執行；條目與閱讀器的轉成卡片正常；Beller-2025 的彈窗開頭可見。未在 Zotero 內以新版測試：摘要筆記、畫線候選（共用同一份腳本）、重複匯入（依外掛原始碼，相同 key 會覆蓋）
- [x] 8. archive
