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
- [x] 4b.4 `extract_pdf` 計算無法解碼字形的佔比（一個 `(cid:N)` 算一個字形，分母為去掉代碼與空白後的字元數＋代碼數）：≥20% 停止、≥2% 警告（畫線候選一併受惠）
- [x] 4b.5 生成筆記的寫入紀錄加存正規化文字雜湊；版本號不同但文字相同（編輯器重存）仍視為未編修

## 4c. Zotero 實測後的修正與補充需求（PR #9 留言）
- [x] 4c.1 多篇論文的筆記：主題列出所有論文、出處標題分段、提示詞要求每篇涵蓋並比較
- [x] 4c.2 選取含 PDF 畫線：README 說明「從注釋新增筆記」；腳本收到時彈窗說明略過幾項
- [x] 4c.3 執行紀錄加記輸出檔、筆記 key、批數與警告數
- [x] 4c.4 去除 Q&A／致謝／提問結尾頁（提示詞、解析後、Markdown 模板）
- [x] 4c.5 slides 預設 comprehensive；輸出上限 32,000；條列範例與樣式說明一致
- [x] 4c.6 筆記轉簡報存成 Zotero 筆記（`claude-lit/notes-slides`，CLI `--zotero-note` 可選、右鍵動作預設）
- [ ] 4c.7 重新匯入右鍵動作（動作參數已變）

## 4d. Zotero 第二輪實測（PR #9 留言）
- [x] 4d.1 筆記轉摘要：`api/notes_summary.py`（摘錄解析、專用提示詞 `notes_summary_template.jinja2`、引文逐字比對、捨棄與全數捨棄報錯、我的註解由程式附上、比較依據、尚未畫線只收短詞）
- [x] 4d.2 CLI `zotero-lit notes-summary`、MCP `zotero_notes_summary`；Markdown 存到 `output/notes_summary/`，`--note` 存成 Zotero 筆記「摘要（由筆記產生）」
- [x] 4d.3 右鍵動作改名「筆記轉摘要」並改走新流程（key、標籤不變）；`slides --from-note` 每次提醒內容可能超出筆記
- [x] 4d.4 卡片編號紀錄（`api/card_numbers.py`）：不隨資料夾搬走、只增不減、已交付不重建、`--force` 以原編號重出；主筆記清單由紀錄產生
- [x] 4d.5 `staging` profile 與 `zotero-lit actions` 預設；彈窗顯示輸出資料夾、新卡編號、複製提醒；`--open-obsidian` 對 staging 忽略並說明
- [x] 4d.6 `zotero-lit import-numbers DIR`：從既有資料夾匯入編號（唯讀）
- [x] 4d.7 測試：錯誤或不存在的引文被捨棄；少量畫線不產生未畫線段落；搬走輸出資料夾後重跑只產生新卡；匯入後新畫線接續編號

## 4e. Zotero 第三輪複測（PR #9 留言）
- [x] 4e.1 註解另成一段（Zotero 10）：以 annotationKey 取 annotationComment 對應，查不到退回相鄰段落；同段註解照舊
- [x] 4e.2 模型沒採用的畫線與註解由程式列在「其他畫線與註解」
- [x] 4e.3 比較的依據須涵蓋兩篇論文；沒有時寫明「沒有可比較的重點」
- [x] 4e.4 依主題歸納（每個重點多段引文、各附註解；重點數上限約摘錄數三分之一）
- [x] 4e.5 本工具產生的來源筆記標為「AI 摘要」；分段後引文只標頁碼，比較依據標「作者 (年份)」
- [x] 4e.6 act 卡片與主筆記模板只留讀者內容（去除空段落與標題）；既有卡片不動，`--force` 才以新模板重出

## 4f. Zotero 第四輪複測（PR #9 留言）
- [x] 4f.1 主筆記保留內容留空的「概念網絡圖」「Connection Gear」標題（vault 審閱腳本依賴），重跑只更新標記區
- [x] 4f.2 Local API 預設位址改為 127.0.0.1；筆記轉摘要以 `itemKey=` 批次查詢標注
- [x] 4f.3 轉述核對：`verify_items`／`verify_paraphrase`（可單獨呼叫）、`notes_summary_verify_template.jinja2`；不符重寫一次（`notes_summary_rewrite_template.jinja2`）再核對，仍不符略去轉述；比較於重點核對後核對；核對失敗標為未經核對；JSON 回報 checked／rewritten／omitted／unchecked；右鍵訊息顯示略去與未核對
- [x] 4f.4 摘要提示詞：研究結果與名詞定義分成不同重點
- [x] 4f.5 摘要與重寫提示詞：保留原文動作的主詞與意義（第五輪複測：represent 被譯為「呈現」致轉述常被略去）

## 5. 本機驗收（維護者）
- [ ] 5.1 雙欄、單欄論文各一篇：比較新舊摘要筆記，確認涵蓋討論與結論
- [ ] 5.2 一篇超過 120,000 字元的論文：批次處理的摘要涵蓋前、中、後段
- [ ] 5.3 從 Zotero 書目與筆記各產生 Markdown、PPTX 簡報檔
- [ ] 5.4 重新匯入右鍵動作；在 Zotero 選取筆記執行「筆記轉摘要」（Bocanegra-2022 的條件與結果對應正確）；掃描檔與未定稿的彈窗訊息
- [ ] 5.6 轉成卡片（staging）：複製新卡到 vault、清空 output 後新增畫線重跑，只產生新卡且編號接續；以 `import-numbers` 匯入 vault 既有論文（如 Guest-2025a）後再轉成卡片
- [ ] 5.7 以同一則部分畫線筆記確認 16 條註解全數出現（重點或「其他畫線與註解」）；兩篇合併時比較涵蓋兩篇
- [ ] 5.8 轉述核對：同一則筆記至少跑 10 次；把已存的 2 份寫反、5 份正確的轉述直接送進 `verify_paraphrase`，記錄漏抓與誤判次數（雲端無模型金鑰，固定案例只以假模型測過）
- [ ] 5.5 archive
