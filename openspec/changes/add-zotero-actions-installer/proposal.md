# Proposal: add-zotero-actions-installer

## Why

右鍵動作已可使用（`add-zotero-actions-trigger`），但安裝要貼四次腳本、改八處路徑。2026-12-12 實測遇到四種狀況：

1. 只填 Name 沒填 Menu Label，選單不出現。
2. 編輯時快捷鍵誤記為單獨的 `Alt`，切換視窗就觸發動作。
3. 貼到路徑未填的範本。
4. 手改路徑打錯。

改用程式產生的 Actions & Tags 匯入檔後，四個動作一次匯入成功（Zotero 10.0.10、Actions & Tags 2.6.3）。
另外，四個 JS 檔約有 100 行幾乎相同，修改一處要改四次。

維護者決定（2026-12-13）：使用者只接觸 YAML；`uv` 用建議路徑，公開檔案不含任何人的路徑。

## What Changes

1. **新指令 `zotero-lit actions`**：產生 `output/zotero-actions/claude-lit-actions.yml`，已填好本機的專案位置；使用者在外掛設定按 Import 即可。重新產生再匯入會覆蓋舊版。
2. **單一腳本來源**：四個 JS 合併為套件內的一份模板，以參數區分動作。移除 `scripts/zotero-actions/*.js`；`harness.mjs` 改為測試產生的 YAML。
3. **`uv` 自動偵測**：未指定時，依序找官方安裝程式的預設位置（使用者資料夾下的 `.local/bin`）、系統 PATH；都找不到才報錯。`--uv` 可指定路徑。
4. **彈窗**：長訊息先顯示簡短原因，路徑與提示分行，不超出螢幕。
5. **文件**：README 改為「執行指令 → 匯入」兩步。

## Impact

- 修改：`cli/zotero_lit.py`、`scripts/zotero-actions/`、README（雙語）
- 新增：`resources/` 內的腳本模板、產生匯入檔的模組與測試
- 相容：已匯入的動作照常運作。先前手動建立的動作不會被覆蓋，需先刪除，否則選單會重複。
- 不含：自動安裝外掛，或直接寫入 Zotero 設定檔。

## 已知事實（由外掛 2.6.3 與 Zotero 10.0.10 原始碼確認）

- 匯入檔為 YAML，需有 `type: ActionsTagsBackup` 與非空的 `actions`；相同 key 會覆蓋，不同 key 會新增。匯入前會顯示新增與覆蓋的數量。
- 動作欄位：`event: 0`（無）、`operation: 4`（Script）、`data`、`shortcut`、`enabled`、`menu`、`name`、`showInMenu`（`item`、`collection`、`tools`、`reader`、`readerAnnotation`）。`menu` 為空時不會出現在選單。
- `Subprocess.pathSearch(bin)` 會搜尋 PATH；完整路徑在 Windows 必須用反斜線。
- **未驗證**：在 Zotero 內取得使用者資料夾並自動偵測 `uv`，需本機實測。
