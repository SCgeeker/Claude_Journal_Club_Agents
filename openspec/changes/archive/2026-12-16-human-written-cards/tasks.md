# Tasks

## 1. 顏色規則
- [x] 1.1 `VaultProfile` 加 `card_colors`、`comment_colors`、`color_types`；三個 ACT 格式 profile 共用（YAML anchor）
- [x] 1.2 篩選：`--colors` 優先；不成卡的數量按顏色列入 `warnings`；不影響孤兒判斷
- [x] 1.3 測試：七色＋有／無筆記的藍色；`--colors` 覆蓋規則

## 2. 全人工卡片
- [x] 2.1 `title` 取筆記第一行，無筆記時取畫線開頭並加 `card/untitled`；`type`、`imported_from`
- [x] 2.2 模板：引文 → 出處行 → `## 說明`（可空、置於最後）；主筆記清單的註解去掉第一行
- [x] 2.3 測試：只有筆記的標注、沒有筆記的畫線、多行筆記
- [x] 2.4 README 雙語

## 3. 本機驗收
- [x] 3.1 用一篇新論文跑右鍵「轉成卡片」，檢查標題、`type`、`## 說明` 與出處連結（2026-12-16，Poldrack-2026 第 1 章：黃有／無註解、藍有／無註解、綠；重跑新增 0、保留 3）。未實測：多行註解（第二行起進 `## 說明`），只有單元測試
- [x] 3.2 確認 ProgramVerse `annotation-notes.md` 與審卡流程接受空的 `## 說明`（讀規則、匯入工具與每週檢查程式確認；尚未實際複製卡片到 vault）
- [x] 3.3 archive
