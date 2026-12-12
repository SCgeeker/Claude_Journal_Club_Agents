# zotero-integration Specification

## Purpose
定義與 Zotero 的整合行為：解析書目、把生成內容寫入子筆記、產生畫線候選，以及由使用者的標注生成卡片。
## Requirements
### Requirement: Zotero 書目解析
系統 MUST 接受 8 碼 item key、`zotero://select/.../items/KEY` 連結或 citekey 作為書目參照，透過 Zotero Local API 解析出頂層書目；參照為附件或標注時 MUST 往上解析到頂層書目。citekey MUST 依序取自 `citationKey` 欄位、Extra 的 `Citation Key:` 行、Better BibTeX JSON-RPC，皆無時產生 `Author-Year`。

#### Scenario: 以 citekey 找書目
- **WHEN** 以 Extra 含 `Citation Key: barsalou1999perceptual` 的書目之 citekey 解析
- **THEN** 回傳該書目，citekey 為 `barsalou1999perceptual`

#### Scenario: Local API 未啟用
- **WHEN** Zotero 回應 403
- **THEN** 拋出錯誤，hint 指示到 Zotero 設定 → 進階 啟用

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
寫入生成筆記（簡報摘要、畫線候選）時，若同書目已有本工具上次寫入、同標籤、且版本號未變（未被編輯）的筆記，系統 MUST 以 `If-Unmodified-Since-Version` 覆寫它；筆記已被編輯、無寫入紀錄或 Zotero 回應 412 時 MUST 另建新筆記，不得改動既有筆記。

#### Scenario: 編輯過的筆記不被覆寫
- **WHEN** 使用者編輯了上次生成的摘要筆記後重跑
- **THEN** 原筆記內容不變，另建一則新筆記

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
profile 輸出的卡片檔名 MUST 為 `{citekey}-NNN.md`（至少三位數的連續編號），並在 frontmatter 以 `zotero_annotation` 記錄對應的標注 key。重跑時 MUST 以 `zotero_annotation` 辨認既有卡片；新標注 MUST 依閱讀順序接在資料夾內最大編號之後；既有卡片 MUST NOT 重新編號，未加 `force` 時 MUST NOT 覆寫。

#### Scenario: 新畫線接在最後
- **WHEN** 已有 `-001`、`-002` 兩張卡，之後在論文開頭新增一條畫線再重跑
- **THEN** 新卡為 `-003`，`-001`、`-002` 的檔名與內容不變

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
`act` profile 的卡片 frontmatter MUST 含 `description`，其值逐字等於 `annotationText`；卡片 MUST 依序含「說明」「連結網絡」「來源脈絡」「個人筆記」「待解問題」區段，且 MUST NOT 含任何 LLM 生成內容。主筆記 MUST 依序含卡片清單、含「概念網絡圖」的標題與 `# Connection Gear`；frontmatter 的 `type` MUST 為 BibTeX entry type（無對應者為 `misc`），`access` MUST 為書目網址，無網址時為 DOI 連結，`authors` MUST 為 `Last, F., & Last, F.` 格式。被略過的圖片標注 MUST 在 `warnings` 回報數量。

#### Scenario: description 等於引文
- **WHEN** 標注文字為 `The leading AI companies...`
- **THEN** 卡片 frontmatter 的 `description` 為同一字串，「說明」區段為空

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
`zotero-lit actions` MUST 產生 Actions & Tags 可匯入的 YAML，含摘要筆記、畫線候選、條目轉成卡片、閱讀器轉成卡片四個動作，並填好本機的專案位置。每個動作 MUST 有選單標籤與正確的選單位置，且 MUST NOT 設定快捷鍵。動作的 key MUST 固定，使重新匯入時覆蓋舊版而不重複。預設輸出位置 MUST 不進版控。

#### Scenario: 產生匯入檔
- **WHEN** 在專案目錄執行 `zotero-lit actions`
- **THEN** 產生含四個動作的 YAML，內容沒有未替換的預留路徑，並顯示檔案位置與匯入步驟

#### Scenario: 重新產生
- **WHEN** 連續執行兩次
- **THEN** 兩份檔案的動作 key 相同

#### Scenario: 路徑含空白或非 ASCII 字元
- **WHEN** 專案位置或 `uv` 路徑含空白、中文或反斜線
- **THEN** 產生的 YAML 可正確解析，腳本語法正確，且路徑與原值相同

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

