# zotero-integration Spec Delta

## MODIFIED Requirements

### Requirement: 產生右鍵動作匯入檔
`zotero-lit actions` MUST 產生 Actions & Tags 可匯入的 YAML，含摘要筆記、畫線候選、條目轉成卡片、閱讀器轉成卡片、筆記轉摘要五個動作，並填好本機的專案位置。每個動作 MUST 有選單標籤與正確的選單位置，且 MUST NOT 設定快捷鍵。動作的 key MUST 固定，使重新匯入時覆蓋舊版而不重複（筆記轉摘要沿用舊「筆記轉簡報檔」的 key `claude-lit-notes-slides`）。預設輸出位置 MUST 不進版控。「轉成卡片」MUST 預設使用 `staging` profile（輸出到專案 `output/`，不需設定 vault 路徑）；`--profile` 可改用 `act` 等直接寫進 vault 的 profile。`--open-obsidian` 搭配輸出在暫存區的 profile 時 MUST 忽略並在結果中說明。

#### Scenario: 產生匯入檔
- **WHEN** 在專案目錄執行 `zotero-lit actions`
- **THEN** 產生含五個動作的 YAML，內容沒有未替換的預留路徑，並顯示檔案位置與匯入步驟

#### Scenario: 重新產生
- **WHEN** 連續執行兩次
- **THEN** 兩份檔案的動作 key 相同

#### Scenario: 路徑含空白或非 ASCII 字元
- **WHEN** 專案位置或 `uv` 路徑含空白、中文或反斜線
- **THEN** 產生的 YAML 可正確解析，腳本語法正確，且路徑與原值相同

#### Scenario: 選取筆記執行筆記轉摘要
- **WHEN** 在 Zotero 選取一則或多則筆記並執行「claude-lit：筆記轉摘要」
- **THEN** 執行 `zotero-lit notes-summary NOTE... --note --json`，彈窗顯示重點數、捨棄數、Markdown 檔位置與警告

#### Scenario: 轉成卡片的彈窗
- **WHEN** 以 `staging` profile 轉成卡片，新增 012–014 三張卡
- **THEN** 彈窗顯示輸出資料夾、新卡編號 012–014，並提醒只把新卡複製到 vault、已編修的主筆記只更新卡片清單區

#### Scenario: 暫存區搭配開啟 Obsidian
- **WHEN** 執行 `zotero-lit actions --open-obsidian` 而未改 profile
- **THEN** 產生的動作不開啟 Obsidian，結果的警告說明原因與改用 `--profile act` 的方式

#### Scenario: 選取範圍含 PDF 畫線
- **WHEN** 腳本收到的選取含 PDF 畫線
- **THEN** 只處理筆記，彈窗說明略過幾個項目，並建議先用「從注釋新增筆記」；只有畫線時不執行

#### Scenario: 執行紀錄
- **WHEN** 右鍵動作成功完成
- **THEN** `output/logs/zotero-actions.log` 記錄輸出檔、Zotero 筆記 key 與警告數

#### Scenario: 選取的不是筆記
- **WHEN** 選取書目而不是筆記時執行「筆記轉摘要」
- **THEN** 彈窗說明請選取筆記，不執行

### Requirement: profile 卡片編號
profile 輸出的卡片檔名 MUST 為 `{citekey}-NNN.md`（至少三位數的連續編號），並在 frontmatter 以 `zotero_annotation` 記錄對應的標注 key。新標注 MUST 依閱讀順序接在曾用過的最大編號之後；編號 MUST NOT 重用（卡片或標注刪除後亦同）；既有卡片 MUST NOT 重新編號，未加 `force` 時 MUST NOT 覆寫。結果 MUST 以 `new_cards` 列出本次新編號的卡片。

#### Scenario: 新畫線接在最後
- **WHEN** 已有 `-001`、`-002` 兩張卡，之後在論文開頭新增一條畫線再重跑
- **THEN** 新卡為 `-003`，`-001`、`-002` 的檔名與內容不變

#### Scenario: 刪除過的編號
- **WHEN** 003 的畫線在 Zotero 刪除後又新增一條畫線
- **THEN** 新卡為 `-004`，003 列為孤兒

### Requirement: act 卡片格式
`act` 格式的卡片（`act`、`ideaverse`、`staging` 共用模板）MUST 只含讀者的內容：frontmatter（含 `description`，其值逐字等於 `annotationText`；以及 `zotero_annotation`、`zotero_item`、`citekey`、`page`），之後依序為畫線原文引用、讀者註解（原樣、保留換行、不加標題；沒有註解就不輸出）、一行出處（主筆記連結與回跳 Zotero 的頁碼連結）。卡片 MUST NOT 含任何標題、預留空段落或 LLM 生成內容；只有註解的標注以註解為內文。被略過的圖片標注 MUST 在 `warnings` 回報數量。

#### Scenario: description 等於引文
- **WHEN** 標注文字為 `The leading AI companies...`，註解為兩行文字
- **THEN** 卡片 frontmatter 的 `description` 為同一字串；內文為該引文、兩行註解與出處行，沒有任何 `#` 標題

#### Scenario: 既有卡片不受新模板影響
- **WHEN** 以舊模板產生的卡片已存在，未加 `force` 重跑
- **THEN** 該卡片不變；主筆記只替換卡片清單標記區

## ADDED Requirements

### Requirement: act 主筆記格式
主筆記 MUST 依序含書目 frontmatter、Zotero 連結、卡片清單標記區（每張卡列出畫線原文，有註解時加一行註解），以及之後內容留空的 `# 概念網絡圖` 與 `# Connection Gear` 兩個一級標題（vault 端審閱腳本以它們定位）。工具 MUST NOT 產生這兩節的內容；重跑時 MUST 只更新標記區。frontmatter 的 `type` MUST 為 BibTeX entry type（無對應者為 `misc`），`access` MUST 為書目網址，無網址時為 DOI 連結，`authors` MUST 為 `Last, F., & Last, F.` 格式。

#### Scenario: 新建主筆記
- **WHEN** 第一次為一篇論文轉成卡片
- **THEN** 一級標題依序為 `# 📚 卡片清單`、`# 概念網絡圖`、`# Connection Gear`，後兩節沒有內容

#### Scenario: 重跑保留人寫的內容
- **WHEN** 人在「概念網絡圖」下寫了段落，之後新增畫線再重跑
- **THEN** 該段落不變，只有卡片清單更新

### Requirement: Local API 預設位址與批次查詢
Zotero Local API 的預設位址 MUST 為 `http://127.0.0.1:23119`（`ZOTERO_LOCAL_URL` 可覆寫）。筆記轉摘要 MUST 以 `itemKey=` 批次查詢畫線的標注（每批最多 50 筆），批次查不到的才逐筆查詢。

#### Scenario: 二十條畫線的筆記
- **WHEN** 一則筆記含 20 條畫線
- **THEN** 查詢註解只發出一次批次請求

### Requirement: 卡片編號紀錄
標注 key 與編號的對應 MUST 記在不隨卡片資料夾搬走的編號紀錄（每篇書目一檔，以 item key 命名，位於 `CLAUDE_LIT_STATE_DIR` 或使用者資料夾的 `.claude_lit/card_numbers/`），含每張卡的編號、標題、引文與頁碼。重跑時輸出資料夾中帶 `zotero_annotation` 的卡片 MUST 先併入紀錄，紀錄已有的標注以紀錄為準。主筆記的卡片清單與 `card_count` MUST 涵蓋紀錄中的全部卡片。

#### Scenario: 先前直接寫進 vault 的卡片
- **WHEN** 卡片資料夾已有本工具先前產生的 001–002，紀錄檔不存在
- **THEN** 兩張卡併入紀錄，新畫線為 `-003`

### Requirement: 已交付的卡片不重建
已編號、但卡片不在輸出資料夾者 MUST NOT 重建，計入 `delivered`；`force` 時 MUST 以原編號重新輸出。

#### Scenario: 輸出資料夾搬走後重跑
- **WHEN** 卡片已輸出 001–002，人把整個輸出資料夾搬進 vault，之後新增一條畫線再重跑
- **THEN** 只產生 `-003`；001–002 不重建（`delivered` 為 2）；主筆記清單仍列出 001–003

#### Scenario: 強制重新輸出
- **WHEN** 輸出資料夾已清空，以 `force` 重跑
- **THEN** 以原編號重新輸出全部卡片，`new_cards` 為空

### Requirement: 暫存輸出 profile
套件 MUST 內建 `staging` profile：輸出到相對於專案的 `output/zotero_cards/{citekey}/`，主筆記與卡片格式同 `act`，不需任何環境變數；結果的 `staging` MUST 為真，`open_uri` MUST 為空。

#### Scenario: 不設 vault 路徑
- **WHEN** 未設定 `PROGRAMVERSE_DIR`，以 `staging` 轉成卡片
- **THEN** 主筆記寫在 `output/zotero_cards/{citekey}/{citekey}.md`，卡片在其 `cards/`

### Requirement: 匯入既有卡片編號
`zotero-lit import-numbers DIR [--item KEY]` MUST 讀取論文資料夾（與其 `cards/`）中檔名為 `{citekey}-NNN.md`、frontmatter 帶 `zotero_annotation` 的卡片，把標注與編號併入編號紀錄；MUST NOT 修改該資料夾內任何檔案。未指定 `--item` 時 MUST 取卡片的 `zotero_item`，不唯一時 MUST 報錯。與紀錄衝突的卡片 MUST 不併入並列出。

#### Scenario: 從 vault 匯入後接續編號
- **WHEN** vault 的論文資料夾有 005、007 兩張卡，匯入後新增一條畫線再以 `staging` 轉成卡片
- **THEN** 資料夾內檔案不變；新卡為 `-008`，主筆記清單列出 005、007、008

### Requirement: 筆記轉摘要的來源與格式
`zotero-lit notes-summary NOTE... [--note]`（MCP `zotero_notes_summary`）MUST 只根據選取的 Zotero 筆記寫摘要，不讀 PDF。摘錄為畫線引文（頁碼取自 `pageLabel` 或引用）與不能對應到畫線的段落（讀者筆記；來源帶本工具生成標籤時標為「AI 摘要」）；標題不算摘錄。重點 MUST 依主題歸納（相關摘錄放在同一重點，數量隨摘錄多寡），每段引文 MUST 附頁碼與各自的「我的註解」（由程式原樣附上，不經模型）。

#### Scenario: 只有兩條畫線
- **WHEN** 筆記只有兩條畫線
- **THEN** 摘要只有根據這兩條的重點，研究方法等未畫線的部分只以短詞列在「尚未畫線」，沒有比較區塊

### Requirement: 讀者註解不遺失
畫線的註解 MUST 正確對應：與畫線同段，或（Zotero 10）緊接的段落。MUST 以 `data-annotation` 的 annotationKey 向 Zotero 取 `annotationComment` 判斷後續段落是否為註解（行數同註解，文字以筆記內為準）；查不到標注時 MUST 退回把緊接的段落視為註解並在 `warnings` 說明。模型沒有採用的摘錄（含其註解）MUST 由程式原樣列在「其他畫線與註解」。

#### Scenario: 註解另成一段
- **WHEN** 筆記為 `<p>畫線</p><p>註解</p><p>畫線</p>`，第一條畫線在 Zotero 的註解與該段相同
- **THEN** 第一條畫線帶該註解，該段不另成摘錄

#### Scenario: 模型沒採用帶註解的畫線
- **WHEN** 模型的重點沒有引用某條帶註解的畫線
- **THEN** 輸出最後的「其他畫線與註解」列出該畫線與註解

### Requirement: 摘要引文逐字比對
每段引文 MUST 以 grounding checker 比對來源摘錄，容許空白、換行連字與引號差異，並以來源原文取代模型版本。沒有任何引文對得上的重點 MUST 捨棄並在 `dropped` 與 `warnings` 註明數量；全數捨棄或輸出達模型上限時 MUST 報錯，不寫檔也不寫筆記。提示詞 MUST 要求保留條件與結果的對應、引文緊鄰轉述。

#### Scenario: 引文對不上
- **WHEN** 模型的某個重點引文不在任何來源筆記中（含把條件與結果對調後改寫的引文）
- **THEN** 該重點不出現在摘要，`dropped` 為 1，`warnings` 註明

#### Scenario: 引文只差 PDF 空白
- **WHEN** 模型的引文與摘錄只差換行連字與多餘空白
- **THEN** 保留該重點，引文換成摘錄中的原文

### Requirement: 摘要的比較與輸出
多篇論文時 MUST 依論文分段（分段內引文只標頁碼）並有「比較」，每項比較 MUST 註明依據的重點（以「作者 (年份)」標示），依據被捨棄或只涵蓋一篇論文時 MUST 捨棄；沒有合格的比較時 MUST 寫明「沒有可比較的重點」。MUST 寫出 Markdown 檔（預設 `output/notes_summary/`）；`--note` 時 MUST 存成第一個有書目的來源筆記所屬書目的子筆記，標題「摘要（由筆記產生）」，標籤沿用 `claude-lit/notes-slides`，MUST NOT 修改來源筆記。

#### Scenario: 比較的依據被捨棄
- **WHEN** 兩篇論文的摘要中，一項比較依據的重點因引文對不上而捨棄
- **THEN** 該比較不出現，`warnings` 註明

#### Scenario: 比較只依據一篇
- **WHEN** 一項比較的依據都是同一篇論文的重點，且沒有其他合格比較
- **THEN** 該比較被捨棄，「比較」一節寫明沒有可比較的重點

### Requirement: 轉述核對
筆記轉摘要產生重點後 MUST 另外呼叫一次模型，逐點核對轉述與該重點的引文；核對提示詞 MUST 只含轉述與該項引文，並要求先分別列出引文與轉述的「條件 → 結果」再判定（核對條件與結果的對應、比較方向、否定詞、限定條件、數字與年份、引文沒有的內容）。不符的重點 MUST 附原因重寫一次並再核對；仍不符（或重寫失敗）時 MUST 略去轉述，只列引文與註解，並標明「轉述與原文不符，已略去，請直接看原文」。引文與註解在任何情況下 MUST NOT 遺失。產生摘要的提示詞 MUST 要求研究結果與名詞定義分成不同重點。

#### Scenario: 轉述把條件與結果對調
- **WHEN** 引文為「simultaneously → disjunctive；sequentially → conjunctive」，轉述寫成「同時 → conjunctive；依序 → disjunctive」，重寫後一致
- **THEN** 輸出重寫後的轉述，`rewritten` 為 1

#### Scenario: 重寫後仍不符
- **WHEN** 重寫後的轉述仍判為不符
- **THEN** 該重點不輸出轉述，引文與註解照常列出，`omitted` 為 1

### Requirement: 比較核對與核對失敗
比較 MUST 在重點核對完成後核對，依據為所引重點的引文；依據的重點已略去轉述或核對不符的比較 MUST 捨棄並計入 `comparisons_dropped`。核對呼叫錯誤、輸出截斷、無法解析或漏掉某些項目時 MUST 照常輸出，但這些項目 MUST 標為未經核對，在筆記開頭與 `warnings` 註明，MUST NOT 當成已通過。結果 MUST 回報 `checked`、`rewritten`、`omitted`、`unchecked`；右鍵完成訊息在有略去或未核對時 MUST 顯示數量。筆記開頭 MUST 註明轉述經模型核對、仍可能有錯，請對照引文。核對 MUST 可單獨呼叫（輸入轉述與引文，回傳判定與原因）。

#### Scenario: 核對呼叫失敗
- **WHEN** 核對呼叫回傳錯誤
- **THEN** 摘要照常輸出，所有重點標為未經核對，筆記開頭列出未經核對的重點

#### Scenario: 比較的依據已略去轉述
- **WHEN** 一項比較依據的重點因核對不符而略去轉述
- **THEN** 該比較被捨棄
