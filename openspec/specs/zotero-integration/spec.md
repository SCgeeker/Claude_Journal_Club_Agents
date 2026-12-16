# zotero-integration Specification

## Purpose
定義與 Zotero 的整合行為：解析書目、把生成內容寫入子筆記、產生畫線候選，以及由使用者的標注生成卡片。

## Requirements

### Requirement: Zotero 書目解析
系統 MUST 接受 8 碼 item key、`zotero://select/.../items/KEY` 連結或 citekey 作為書目參照，透過 Zotero Local API 解析出頂層書目；參照為附件或標注時 MUST 往上解析到頂層書目，並 MUST 保留參照所指的附件（標注取其所屬附件）。citekey MUST 依序取自 `citationKey` 欄位、Extra 的 `Citation Key:` 行、Better BibTeX JSON-RPC，皆無時產生 `Author-Year`。

#### Scenario: 以 citekey 找書目
- **WHEN** 以 Extra 含 `Citation Key: barsalou1999perceptual` 的書目之 citekey 解析
- **THEN** 回傳該書目，citekey 為 `barsalou1999perceptual`

#### Scenario: Local API 未啟用
- **WHEN** Zotero 回應 403
- **THEN** 拋出錯誤，hint 指示到 Zotero 設定 → 進階 啟用

#### Scenario: 以章節 PDF 的 key 解析
- **WHEN** 以某書目第 1 章 PDF 附件的 key 解析
- **THEN** 回傳該書目，並保留第 1 章附件

### Requirement: 寫入 Zotero 子筆記
系統 MUST 以 `ZOTERO_LOCAL_API_KEY`（附 `Zotero-Server-ID`）寫入 Local API；無 local key 時 MUST 改用 `ZOTERO_API_KEY` + `ZOTERO_LIBRARY_ID` 寫入 Web API；皆無時 MUST 拋錯並提示 `uv run zotero-lit auth`。

#### Scenario: local key 寫入
- **WHEN** 設有 local key 並建立子筆記
- **THEN** 請求帶 `Zotero-API-Key` 與 `Zotero-Server-ID`，回傳新筆記 key

### Requirement: 畫線候選提示
`generate_highlight_guide` MUST 對 LLM 提出的每段候選以 grounding checker 逐字比對 PDF 全文；verdict 為 erase 類者 MUST 丟棄，保留者 MUST 以原文 span 取代並標 PDF 頁序，依原文順序輸出。全數丟棄時 MUST 拋出 `LLMGenerationError`。`zotero_note=True` 時 MUST 存成書目子筆記並加 `claude-lit/highlight-guide` 標籤。

#### Scenario: 杜撰候選被丟棄
- **WHEN** LLM 輸出三段候選，其中一段不在原文
- **THEN** 結果保留兩段、`erased == 1`，每段標有頁碼

### Requirement: 由 Zotero 標注生成卡片
`generate_zotero_cards` MUST 為每條有文字或筆記、且類型與顏色符合條件的標注產生一張 Markdown 卡片，引文 MUST 逐字等於 `annotationText`，並含頁碼、`zotero://open-pdf` 回跳連結與使用者筆記。檔名 MUST 為 `{citekey}-{annotationKey}.md`。已存在的卡片 MUST 保留不覆寫，除非 `force=True`。輸出目錄中對應不到現存標注的卡片 MUST 回報於 `orphans` 且不刪除。

#### Scenario: 重跑保留人的編輯
- **WHEN** 生成後人改了某張卡片，再以 `force=False` 重跑
- **THEN** 該卡片內容不變，`skipped` 計入

#### Scenario: 圖片標注無文字無筆記
- **WHEN** 標注為 image 類且無 comment
- **THEN** 不產生卡片

### Requirement: 重跑時的生成筆記
寫入生成筆記（簡報摘要、畫線候選）時，若同書目已有本工具上次寫入、同標籤、同一 PDF 附件、且版本號未變（未被編輯）的筆記，系統 MUST 以 `If-Unmodified-Since-Version` 覆寫它；筆記已被編輯、無寫入紀錄、附件不同或 Zotero 回應 412 時 MUST 另建新筆記，不得改動既有筆記。寫入紀錄 MUST 記下所用的附件 key；舊紀錄沒有附件 key 且書目有多個 PDF 時 MUST NOT 覆寫。

#### Scenario: 編輯過的筆記不被覆寫
- **WHEN** 使用者編輯了上次生成的摘要筆記後重跑
- **THEN** 原筆記內容不變，另建一則新筆記

#### Scenario: 各章各一則
- **WHEN** 先做第 1 章的摘要、再做第 2 章、再重做第 1 章
- **THEN** 共兩則摘要筆記；重做第 1 章只覆寫第 1 章那則

### Requirement: 旁文不切斷正文
抽取 PDF 文字時，下列「旁文」MUST 移出正文：比正文主字級小的字（圖內文字、小字圖說、註腳）、圖表標題（獨佔一行的 Figure/Fig./Table 標籤，與其後同字型、同字級、行距一致的說明行）、跨頁重複的頁首頁尾（比對時忽略數字）。全文 MUST 為各頁正文依序相接，旁文接在**全文末**，因此跨頁的正文句子 MUST 保持連續。旁文 MUST 保留以供比對，頁碼對應 MUST 讓旁文回報原頁碼。標籤與說明同行、或以「Figure N」開頭的正文句子 MUST NOT 被當成圖表標題移走。

#### Scenario: 小字圖說插在正文句子中間
- **WHEN** 頁面正文兩行之間插入一行字級較小的圖說
- **THEN** 抽取結果中正文兩行相連，圖說接在全文正文之後

#### Scenario: 全頁字級一致且無圖表標題與頁首時不改變抽取
- **WHEN** 頁面所有文字字級相同，且沒有圖表標題與跨頁重複的頁首頁尾
- **THEN** 抽取結果與直接抽取相同

#### Scenario: 跨頁句被頁首與同字級圖說隔開
- **WHEN** 一句話從第 1 頁底跨到第 2 頁，第 2 頁開頭依序是頁首、獨立一行的「Figure 2」、同字級斜體說明
- **THEN** 該句在全文中連續，以它為候選時 verdict 為 EXACT、頁碼為 1

#### Scenario: Figure N 開頭的正文不被移走
- **WHEN** 正文有一行以「Figure 3 illustrates」開頭
- **THEN** 該行留在正文中

#### Scenario: 旁文頁碼
- **WHEN** 查詢第 2 頁圖說在全文中的位置所屬頁碼
- **THEN** 回傳 2

### Requirement: 候選解析容錯
解析畫線候選時，區塊中第一個欄位標籤之前的無標籤文字，在該區塊沒有「原文」欄時 MUST 視為原文。含「候選」的 `===…===` MUST 視為區塊分隔，不論是否夾在粗體、編號或同一行內容之間；其他文字的 `===任意文字===` 須獨立成行才算分隔（只有等號的行不算）；`===END===` 之後的文字 MUST NOT 視為候選；標籤前 MUST 容許 1–2 個雜字；「原文」標籤後 MUST 容許最多 4 個雜字。同一區塊再次出現已填過的欄位時 MUST 從該處拆成新的一段，不得覆寫前一段。解析出的段數與區塊數不同時，系統 MUST 在結果的 `warnings` 回報區塊數與解析數，不得靜默丟棄或拆分。

#### Scenario: 只有第一段標「原文：」
- **WHEN** 模型輸出三個區塊，只有第一個寫「原文：」，另兩個直接寫引文
- **THEN** 三段都被解析為候選

#### Scenario: 有區塊無法解析
- **WHEN** 四個區塊中有一個只有類型與理由、沒有任何引文
- **THEN** 解析出三段，`warnings` 含「4 個候選區塊，只解析出 3 段」

#### Scenario: 寫錯的分隔線
- **WHEN** 兩段之間的分隔線寫成 `===Locate===`
- **THEN** 解析為兩段，各自的類型與理由不互相覆蓋

#### Scenario: 標籤有雜字
- **WHEN** 引文標籤寫成 `原文D：`
- **THEN** 引文不含 `原文D：`，從原句開頭起算

#### Scenario: 漏了分隔線
- **WHEN** 一個區塊內出現兩次「原文：」
- **THEN** 拆成兩段，`warnings` 註明有區塊被拆分

#### Scenario: 寬鬆的候選分隔線
- **WHEN** 分隔線寫成 `**===候選===**`、`===候選=== 1`、`===候選=== 原文：…`（同一行）或以 CRLF 換行
- **THEN** 解析結果與標準格式相同

#### Scenario: 結尾說明
- **WHEN** 最後一段之後有 `===END===` 與說明文字
- **THEN** 說明文字不被當成候選

### Requirement: 依頁面版面決定閱讀順序
抽取 PDF 文字時，系統 MUST 依每頁文字的幾何位置判定版面，MUST NOT 要求提供期刊名稱或文章類型。橫跨全頁的區塊（標題、摘要、全寬圖表與圖說）MUST 與分欄區域分開抽取，不得被欄間切斷。分欄區域 MUST 支援單欄、雙欄與三欄，並依由左至右、欄內由上至下的順序輸出。左右欄基線未對齊 MUST NOT 使雙欄頁被判為單欄。

#### Scenario: 左右欄基線不對齊
- **WHEN** 雙欄頁的左右欄各行高度互相錯開
- **THEN** 先輸出完整左欄再輸出右欄，兩欄文字不逐行交錯

#### Scenario: 全寬摘要在雙欄正文之上
- **WHEN** 頁面上半為橫跨全頁的摘要，下半為雙欄正文
- **THEN** 摘要的句子保持連續，之後依序為左欄與右欄

#### Scenario: 三欄頁面
- **WHEN** 頁面正文排成三欄
- **THEN** 依左、中、右的順序輸出，各欄句子保持連續

#### Scenario: 單欄頁面
- **WHEN** 頁面為單欄，且含縮排清單或並排圖
- **THEN** 正文不被當成多欄切開

#### Scenario: 單欄頁上的圖內小字
- **WHEN** 單欄頁的圖內小字（座標軸刻度、圖例）排成並排的直行
- **THEN** 該頁仍判為單欄；欄數依正文字級的文字判定

#### Scenario: 右欄全為小字參考文獻
- **WHEN** 雙欄頁的正文字級文字都在左欄，右欄幾乎全是字級較小的參考文獻
- **THEN** 納入小字再判一次，該頁判為雙欄，左右欄不逐行交錯；只有正文字級的文字幾乎都不跨過欄間時才採用此判定

### Requirement: 排除非內文文字
系統 MUST 將出版平台附加的封面頁、下載浮水印、頁面側邊文字與稿件行號排除在正文之外，且 MUST NOT 改變其他頁的頁碼對應。

#### Scenario: 平台封面頁
- **WHEN** PDF 第 1 頁是出版平台封面，論文從第 2 頁開始
- **THEN** 正文不含封面文字，論文首頁的頁碼仍為 2，且 `warnings` 註明被排除的封面頁碼

#### Scenario: 論文首頁只含常見版權字樣
- **WHEN** 論文首頁只出現 `Permissions:`、`Downloaded from`、`Terms and Conditions` 這類論文首頁也常見的字樣
- **THEN** 該頁不判為封面，首頁正文照常輸出

#### Scenario: 兩頁式封面
- **WHEN** 封面之後的第 2 頁是平台的使用條款頁
- **THEN** 該頁同樣排除，論文頁碼不變

#### Scenario: 旋轉大字浮水印與正文行首重疊
- **WHEN** 頁緣的旋轉大字浮水印範圍與正文行首重疊
- **THEN** 只移走旋轉的字，正文的首字母完整保留

#### Scenario: 稿件行號
- **WHEN** 稿件每行左側有連續行號
- **THEN** 正文句子不夾入行號

### Requirement: 欄序異常警告
抽取結果疑似有欄序交錯時，系統 MUST 在結果的 `warnings` 列出受影響的頁碼。

#### Scenario: 無法可靠判定版面
- **WHEN** 某頁的版面無法可靠判定
- **THEN** 仍輸出該頁文字，且 `warnings` 含該頁頁碼

### Requirement: 未定稿警告
PDF 帶有未定稿標示（Accepted Article、Article in Press／校樣、bioRxiv／medRxiv preprint、Author Manuscript、arXiv 側邊章（含 2007 年以前的編號）、Accepted Manuscript、未經同儕審查的 preprint）時，系統 MUST 在 `warnings` 說明種類，並建議改用正式出版的 PDF。系統 MUST NOT 因此停止處理，因為有些 preprint 沒有正式版。比對時 MUST 容許旋轉文字逐字反序，且 MUST NOT 把授權聲明中的「Author Accepted Manuscript (AAM)」當成稿件標示，也 MUST NOT 因參考文獻引用 preprint 或內文討論 preprint 而發警告。

#### Scenario: Accepted Article 稿件
- **WHEN** 兩頁以上帶有旋轉的「Accepted Article」浮水印
- **THEN** 照常輸出正文，`warnings` 建議改用正式出版的 PDF

#### Scenario: 授權聲明提到 AAM
- **WHEN** 首頁只在授權聲明中提到「any Author Accepted Manuscript (AAM) version」
- **THEN** 不發未定稿警告

#### Scenario: 標示未經同儕審查
- **WHEN** 首頁標示 `This paper has not been peer reviewed`，或帶有 PeerJ Preprints、Preprints.org 的頁尾
- **THEN** `warnings` 說明這是未經同儕審查的 preprint，並建議若已正式出版請改用正式版

#### Scenario: 參考文獻引用 preprint
- **WHEN** 正式出版的論文在多頁參考文獻中出現「bioRxiv preprint」「PeerJ Preprints」
- **THEN** 不發未定稿警告

### Requirement: 排除掃描檔
系統只處理可直接複製文字與插圖的 PDF。抽取前 MUST 檢查是否為掃描檔（含加了 OCR 文字層者）；是掃描檔時 MUST 停止處理並回報明確錯誤，MUST NOT 輸出品質不明的結果。判定取第 2 頁、中間頁、倒數第 2 頁，過半符合任一條件即為掃描檔：隱形文字（text render mode 3）占文字物件 ≥80%；或單一圖片覆蓋頁面 ≥80% 且該頁文字少於 200 字元。MUST NOT 只以「整頁大圖」判定。

#### Scenario: 加了 OCR 文字層的掃描檔
- **WHEN** PDF 每頁是整頁影像，文字全為隱形的 OCR 文字層
- **THEN** 抽取停止，錯誤訊息說明本工具只處理可直接複製文字的 PDF

#### Scenario: 有底圖的原生 PDF
- **WHEN** 原生 PDF 每頁有整頁底圖，但正文是可見文字
- **THEN** 照常抽取

### Requirement: vault 輸出 profile
`generate_zotero_cards` MUST 接受 profile 名稱，依 `vault_profiles.yaml` 決定主筆記路徑、卡片資料夾、模板與主筆記初始 frontmatter；設定檔 MUST 先找 cwd 的 `config/`，再用套件內建。路徑中的 `${VAR}` MUST 以環境變數展開，變數未設定時 MUST 拋錯並指名變數。未指定 profile 時 MUST 使用 `default`，輸出 MUST 與未加入 profile 前相同。指定不存在的 profile MUST 拋錯並列出可用名稱。

#### Scenario: act profile 的檔案位置
- **WHEN** 以 `act` profile 為 citekey `Bengio-2025` 生成卡片
- **THEN** 主筆記寫在 `{base}/Bengio-2025/Bengio-2025.md`，卡片寫在 `{base}/Bengio-2025/cards/`，`cards/Bengio-2025-*.md` 不含主筆記

#### Scenario: 環境變數未設定
- **WHEN** profile 的 base 為 `${PROGRAMVERSE_DIR}/ACT` 且未設定 `PROGRAMVERSE_DIR`
- **THEN** 拋出錯誤，訊息含 `PROGRAMVERSE_DIR`

### Requirement: profile 卡片編號
profile 輸出的卡片檔名 MUST 為 `{citekey}-NNN.md`（至少三位數的連續編號），並在 frontmatter 以 `zotero_annotation` 記錄對應的標注 key。新標注 MUST 依閱讀順序接在曾用過的最大編號之後；編號 MUST NOT 重用（卡片或標注刪除後亦同）；既有卡片 MUST NOT 重新編號，未加 `force` 時 MUST NOT 覆寫。結果 MUST 以 `new_cards` 列出本次新編號的卡片。

#### Scenario: 新畫線接在最後
- **WHEN** 已有 `-001`、`-002` 兩張卡，之後在論文開頭新增一條畫線再重跑
- **THEN** 新卡為 `-003`，`-001`、`-002` 的檔名與內容不變

#### Scenario: 刪除過的編號
- **WHEN** 003 的畫線在 Zotero 刪除後又新增一條畫線
- **THEN** 新卡為 `-004`，003 列為孤兒

### Requirement: 主筆記合併
主筆記不存在時 MUST 以模板建立。沒有帶 `<!-- claude-lit:cards -->` 與 `<!-- /claude-lit:cards -->` 標記的 `{citekey}.md`，而論文資料夾內有任何 `.md` 主筆記（不論檔名），或卡片資料夾內有沒有 `zotero_annotation` 的卡片時，MUST NOT 寫入任何檔案（含 `force`），並以錯誤結束、說明原因。已存在且有標記時 MUST 只替換標記之間的卡片清單，並只更新 frontmatter 的 `card_count` 與 `updated`；其他 frontmatter 欄位與標記外的內文 MUST 保持不變。卡片清單與 `card_count` MUST 涵蓋卡片資料夾內全部編號卡片，不受本次類型或顏色篩選影響。改寫既有檔案時 MUST 保留其原本的換行字元；新檔 MUST 使用 LF。

#### Scenario: 重跑保留人寫欄位
- **WHEN** 人在主筆記填了 `conn` 並在清單外寫了段落，之後新增一條畫線再重跑
- **THEN** `conn` 與該段落不變，`card_count` 加 1，清單多一項

#### Scenario: 其他流程匯入的論文
- **WHEN** 主筆記已存在、沒有卡片清單標記，`cards/` 內已有 30 張卡
- **THEN** 結束時為錯誤，vault 內所有檔案與執行前相同

#### Scenario: 主筆記檔名與資料夾不同
- **WHEN** 資料夾 `Horchak-2024a/` 內只有 `Horchak-2024.md` 與 30 張舊卡
- **THEN** 結束時為錯誤，資料夾內所有檔案與執行前相同

#### Scenario: 以顏色篩選重跑
- **WHEN** 先匯入全部顏色的畫線，再只取黃色重跑
- **THEN** 其他顏色的卡片不被列為孤兒，`card_count` 不變

#### Scenario: 保留換行
- **WHEN** 主筆記為 CRLF，新增畫線後重跑
- **THEN** 主筆記仍全為 CRLF

### Requirement: 孤兒卡片
卡片 frontmatter 的 `zotero_annotation` 在該書目的 Zotero 標注中（不論類型與顏色）已不存在時，MUST 回報於 `orphans` 且不刪除；沒有 `zotero_annotation` 的卡片 MUST NOT 列為孤兒。

#### Scenario: 人寫的卡片
- **WHEN** 卡片資料夾內有一張沒有 `zotero_annotation` 的卡
- **THEN** 它不出現在 `orphans`

### Requirement: act 卡片格式
`act` 格式的卡片（`act`、`ideaverse`、`staging` 共用模板）MUST 只含原文、讀者寫的話與機械性的出處連結，MUST NOT 含 LLM 生成的內容。frontmatter MUST 含 `title`、`description`（逐字等於 `annotationText`）、`zotero_annotation`、`zotero_item`、`citekey`、`page` 與 `imported_from: zotero`；顏色有對應類型時 MUST 含 `type`。內文 MUST 依序為畫線原文引用、一行出處（主筆記連結與回跳 Zotero 的頁碼連結）、`## 說明`（置於最後，只含讀者筆記，可空）；除 `## 說明` 外 MUST NOT 有其他標題。被略過的圖片標注 MUST 在 `warnings` 回報數量。

#### Scenario: description 等於引文
- **WHEN** 標注文字為 `The leading AI companies...`
- **THEN** 卡片 frontmatter 的 `description` 為同一字串；內文第一段為該引文、第二段為出處行，唯一的標題是 `## 說明`；筆記只有一行時 `## 說明` 之後沒有任何內容

#### Scenario: 既有卡片不受新模板影響
- **WHEN** 以舊模板產生的卡片已存在，未加 `force` 重跑
- **THEN** 該卡片不變；主筆記只替換卡片清單標記區

### Requirement: 機器可讀結果
`zotero-lit cards`、`zotero-lit highlights` 與 `slides` 加 `--json` 時，進度訊息 MUST 寫到 stderr，stdout MUST 只輸出一行 UTF-8 JSON；成功時 `ok` 為 true，失敗（含未預期例外）時 `ok` 為 false 並含 `error`，已知錯誤另含 `hint`。結束碼 MUST 為 0（成功）、1（執行錯誤）、2（參數錯誤）。`zotero-lit cards` 接受多個 ITEM 時 MUST 逐筆處理，單筆失敗不得中斷其他筆，JSON MUST 以 `results` 陣列逐筆回報，任一筆失敗時結束碼為 1。

#### Scenario: 失敗時仍輸出 JSON
- **WHEN** Zotero Local API 未啟用時以 `--json` 執行 `zotero-lit cards`
- **THEN** stdout 為一行 JSON，`ok` 為 false 且含 `hint`，結束碼為 1

#### Scenario: 多筆中一筆失敗
- **WHEN** 三個 ITEM 中一個沒有畫線
- **THEN** 另兩筆照常產生卡片，`results` 有三項，結束碼為 1

### Requirement: 防止重複執行
同一書目、同一動作 MUST 以鎖檔防止同時執行；鎖已存在時 MUST 立即以錯誤結束，hint 說明正在執行中。持有鎖的程序已不存在時 MUST 視為過期鎖並接手。每次執行 MUST 在 `output/logs/zotero-actions.log` 追加一行，含時間、動作、ITEM 與結果。

#### Scenario: 重複觸發
- **WHEN** 同一書目的摘要筆記正在生成時又觸發一次
- **THEN** 第二次立即結束，`ok` 為 false，hint 含「正在執行」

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

### Requirement: 自動偵測 uv
產生時未指定 `--uv`，腳本 MUST 在執行時依序尋找使用者資料夾下的 `.local/bin` 與系統 PATH。找不到時 MUST 在彈窗說明如何以 `--uv` 指定，MUST NOT 嘗試執行不存在的路徑。指定 `--uv` 時 MUST 使用該路徑。

#### Scenario: uv 在預設位置
- **WHEN** `uv` 由官方安裝程式裝在預設位置，且未指定 `--uv`
- **THEN** 右鍵動作可直接執行，不需修改腳本

#### Scenario: 找不到 uv
- **WHEN** 預設位置與 PATH 都沒有 `uv`
- **THEN** 彈窗說明找不到 `uv` 與指定方式

### Requirement: 彈窗訊息可讀
右鍵動作的彈窗 MUST 先顯示簡短結果或原因，提示與檔案路徑 MUST 分行顯示，過長的單行 MUST 換行或縮短，使訊息開頭不超出螢幕。完整訊息 MUST 保留在 `output/logs/zotero-actions.log`。

#### Scenario: 已有論文被擋下
- **WHEN** 對主筆記不是本工具建立的論文執行「轉成卡片」
- **THEN** 彈窗第一行即可看到書目與「主筆記已存在」，路徑與處理方式另起一行

### Requirement: 公開檔案不含個人路徑
版控中的右鍵動作檔案 MUST NOT 含任何使用者的本機路徑；腳本 MUST 只有一份來源，四個動作由參數區分。

#### Scenario: 檢查版控內容
- **WHEN** 掃描套件內的腳本模板
- **THEN** 專案位置與 `uv` 路徑都是待填參數，沒有實際路徑

### Requirement: act 主筆記格式
主筆記 MUST 依序含書目 frontmatter、Zotero 連結、卡片清單標記區（每張卡列出畫線原文，有註解時加一行註解），以及之後內容留空的 `# 🗺️ 概念網絡圖` 與 `# Connection Gear⚙️` 兩個一級標題（vault 端審閱腳本以它們定位）。工具 MUST NOT 產生這兩節的內容；重跑時 MUST 只更新標記區。frontmatter 的 `type` MUST 為 BibTeX entry type（無對應者為 `misc`），`access` MUST 為書目網址，無網址時為 DOI 連結，`authors` MUST 為 `Last, F., & Last, F.` 格式。

#### Scenario: 新建主筆記
- **WHEN** 第一次為一篇論文轉成卡片
- **THEN** 一級標題依序為 `# 📚 卡片清單`、`# 🗺️ 概念網絡圖`、`# Connection Gear⚙️`，後兩節沒有內容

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

### Requirement: 卡片標題與說明取自 Zotero 筆記
`act` 格式卡片的 `title` MUST 為 Zotero 筆記的第一個非空行；`## 說明` 下 MUST 為筆記第一行以外的部分（原樣保留換行，沒有就留空）。沒有筆記時 `title` MUST 取畫線開頭幾字，並在 `tags` 加 `card/untitled`。主筆記卡片清單的註解 MUST 只列筆記第一行以外的部分。

#### Scenario: 標題取自筆記第一行
- **WHEN** 黃色畫線的筆記為兩行：`知覺符號可實作概念系統` 與 `與 amodal 理論相對`
- **THEN** `title` 為第一行、`type` 為 `claim`；`## 說明` 下為第二行

#### Scenario: 沒寫筆記
- **WHEN** 紅色畫線沒有筆記
- **THEN** `title` 為畫線開頭幾字，`tags` 含 `card/untitled`，`type` 為 `finding`，`## 說明` 下為空

### Requirement: 畫線顏色規則
vault profile MAY 設定 `card_colors`（成卡的顏色）、`comment_colors`（有 Zotero 筆記才成卡的顏色）與 `color_types`（顏色 → 卡片 `type`）。內建 `act`、`ideaverse`、`staging` MUST 使用：黃 claim、紅 finding、洋紅 contrast、紫 hypothesis 成卡；藍 definition 有筆記才成卡；綠 method、橘 limitation 與灰不成卡。未設定 `card_colors` 的 profile（含 `default`）MUST 全部成卡。

指定 `colors` 時 MUST 以它為準、不套用 profile 的顏色規則。依規則不成卡的標注 MUST 按顏色在 `warnings` 回報數量，且 MUST NOT 列為孤兒。

#### Scenario: 綠色畫線留在 Zotero
- **WHEN** 書目有一條綠色畫線，以 `act` 轉成卡片
- **THEN** 不產生卡片，`warnings` 含「留在 Zotero」與 `green 1`，`orphans` 不含它

#### Scenario: 藍色畫線有筆記
- **WHEN** 兩條藍色畫線，只有一條寫了筆記
- **THEN** 只有寫了筆記的那條成卡，`type` 為 `definition`

#### Scenario: 明確指定顏色
- **WHEN** 以 `--colors green` 轉成卡片
- **THEN** 綠色畫線成卡，`type` 為 `method`

### Requirement: 指定 PDF 附件
簡報摘要與畫線候選的參照為 PDF 附件（或其標注）時，系統 MUST 只處理該 PDF；該附件不是 PDF、檔案不在本機或不屬於任何書目時 MUST 報錯，MUST NOT 改用其他附件。參照為書目且只有一個 PDF 時 MUST 使用它；有多個 PDF 時 MUST 在呼叫 LLM 之前報錯並列出附件名稱，hint 提示改選 PDF 附件。

#### Scenario: 第一個附件不是指定的章節
- **WHEN** 書目的第一個 PDF 是第 12 章，以第 1 章附件的 key 產生畫線候選
- **THEN** 處理第 1 章，候選連結指向第 1 章附件

#### Scenario: 書目有多個 PDF
- **WHEN** 選取掛有全書與各章 PDF 的書目產生摘要
- **THEN** 報錯並列出附件名稱，LLM 未被呼叫

### Requirement: 標示所用的 PDF
書目有多個 PDF 時，簡報摘要與畫線候選的筆記標題 MUST 在書名後以「（PDF 名稱）」標示所用的 PDF，輸出檔名 MUST 含 PDF 名稱。結果 MUST 含 `zotero_attachment_key` 與 `pdf_name`，執行紀錄 MUST 記下 `pdf=名稱(key)`。PDF 名稱 MUST 取附件檔名，無檔名時取附件標題。

#### Scenario: 章節摘要的標題
- **WHEN** 以 `Book 1.pdf` 附件產生簡報摘要筆記
- **THEN** 筆記標題為「簡報摘要：書名（Book 1.pdf）」，輸出檔名含 `Book 1`

### Requirement: 分章節的卡片
`generate_zotero_cards` 的參照為 PDF 附件時 MUST 只轉該 PDF 的標注；參照為書目時 MUST 轉全部 PDF 的標注。卡片編號 MUST 以整本書共用一份紀錄，孤兒判斷 MUST 看全部 PDF 的標注。書目有多個 PDF 時，`act` 格式卡片 MUST 在 frontmatter 加 `pdf`（附件名稱），出處行與主筆記卡片清單 MUST 標示附件名稱。

#### Scenario: 只轉一章
- **WHEN** 先轉第 1 章的畫線，再轉第 2 章
- **THEN** 第 2 章的卡片編號接在第 1 章之後，第 1 章的卡片不列為孤兒；出處行為 `[Book 2.pdf p. N](…)`

### Requirement: 右鍵動作的處理對象
右鍵動作選取 PDF 附件、PDF 畫線，或在 PDF 閱讀器中執行時，MUST 以該 PDF 附件的 key 呼叫 CLI；選取書目時以書目 key 呼叫。對象 MUST 以附件或書目 key 去重；同時選取同一本書的多個章節 PDF 時，摘要與畫線候選 MUST 逐章各執行一次。

#### Scenario: 同時選兩章
- **WHEN** 選取同一本書的第 1、2 章 PDF 執行摘要筆記
- **THEN** CLI 被呼叫兩次，分別帶第 1、2 章附件的 key
