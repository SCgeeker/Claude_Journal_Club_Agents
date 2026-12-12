# Tasks

## 1. vault 輸出 profile
- [x] 1.1 `vault_profiles.yaml` 與載入（cwd `config/` 覆蓋 > 套件內建；`${VAR}` 展開；未知 profile 報錯並列出可用值）
- [x] 1.2 `act`／`ideaverse` 路徑配置：主筆記與 `cards/` 子資料夾
- [x] 1.3 act 模板：主筆記（卡片清單標記區）與卡片（`summary`、ACT 區段）
- [x] 1.4 主筆記合併：只更新標記區、`card_count`、`updated`；缺標記時不覆寫並警告
- [x] 1.5 主筆記 frontmatter 補 `doi`、`authors`、`year`
- [x] 1.6 CLI `--profile`、MCP `profile` 參數；結果的 `index_file` 即主筆記路徑
- [x] 1.7 單元測試（路徑、glob 不含主筆記、重跑保留人寫欄位、缺標記、`summary` 逐字、default 不變、emoji 路徑）
- [x] 1.8 PR #7 本機檢查修正：`-NNN` 檔名與 `zotero_annotation` 對應、無標記主筆記不寫入、主筆記欄位與區段、`description`、孤兒判定、顏色篩選、保留換行、圖片標注警告
- [x] 1.9 第二輪檢查：資料夾防護涵蓋改名主筆記與無標注卡片；`access`、BibTeX `type`、`authors` 格式

## 2. 給腳本呼叫的 CLI 介面
- [x] 2.1 `--json`：進度走 stderr，stdout 最後一行為結果 JSON；未預期例外也輸出 `ok:false`
- [x] 2.2 結束碼 0／1／2
- [x] 2.3 `cards` 多 ITEM，`results` 陣列；單筆失敗不中斷其他
- [x] 2.4 鎖檔防重複、`output/logs/zotero-actions.log`
- [x] 2.5 `open_uri`（profile 設有 `vault` 名稱時）
- [x] 2.6 測試（JSON 格式、錯誤 hint、非 UTF-8 stdout、多 ITEM、鎖檔）

## 3. Actions & Tags
- [x] 3.1 四個動作的腳本（摘要筆記、畫線候選、轉成卡片、reader 轉成卡片）
- [x] 3.2 安裝與設定說明（README 指令總覽、`scripts/zotero-actions/README.md`）
- [x] 3.3 彈窗顯示 warnings、`uv run --no-sync`、可攜的 `harness.mjs`
- [x] 3.4 Windows 兩條啟動流程共用反斜線路徑；啟動失敗時彈窗列出錯誤；T1／T2 改用 Subprocess

## 4. 筆電實測（使用者）
- [x] 4.1 實測（2026-12-12，Zotero 10.0.10、Actions & Tags 2.6.3、Windows 11）：T1–T5、T7 在 Zotero 內通過（T3／T3b 逐檔比對 vault）；T6、T8、T9 以 CLI 通過；T10 以樞紐審卡計畫程式確認 8／8 張，未實際執行審卡，也未看 Bases 視圖

## 5. archive
- [x] 5.1 archive
