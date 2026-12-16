# Zotero 右鍵動作（Actions & Tags）

在 Zotero 裡右鍵就能執行 claude-lit，不必開終端機。用 [Actions & Tags](https://github.com/windingwind/zotero-actions-tags) 外掛（v2.6.1 以上，支援 Zotero 10）呼叫本 repo 的 CLI；邏輯都在 Python，Zotero 升版不必改這裡。

五個動作由 `uv run zotero-lit actions` 產生成一個匯入檔，你只需要匯入，不必貼腳本或改路徑。腳本只有一份來源（套件內的 `src/claude_lit/resources/zotero_actions/action.js`），五個動作只差在設定。

| 選單標籤 | 位置 | 做什麼 |
| --- | --- | --- |
| claude-lit：摘要筆記 | 條目右鍵 | 簡報摘要存成書目的 Zotero 子筆記（多選時逐篇處理） |
| claude-lit：畫線候選 | 條目右鍵 | 畫線候選存成子筆記（多選時逐篇處理） |
| claude-lit：轉成卡片 | 條目右鍵（可多選） | 畫線與筆記 → ACT 格式卡片，預設輸出到專案 `output/zotero_cards/{citekey}/`（`staging` profile）；彈窗顯示輸出資料夾與新卡編號 |
| claude-lit：轉成卡片 | PDF 閱讀器右鍵 | 同上，對目前開啟的 PDF |
| claude-lit：筆記轉摘要 | 條目右鍵（選取筆記，可多選） | 只根據選取的 Zotero 筆記寫摘要（每個重點附逐字引文與頁碼，對不上筆記的重點捨棄），存成第一個有書目的筆記所屬書目的子筆記「摘要（由筆記產生）」（標籤 `claude-lit/notes-slides`，不覆寫摘要筆記與來源筆記），Markdown 存到 `output/notes_summary/`；彈窗顯示重點數、捨棄數與檔案位置 |

> **個別 PDF 畫線不能直接執行**：選取範圍含 PDF 畫線（annotation）時，Zotero 10 不會建立外掛的右鍵選單，動作不會執行、也不會留下紀錄。請先選取畫線，用 Zotero 的「從注釋新增筆記」（Add Note from Annotations）做成筆記，再選該筆記執行。
>
> **2026-12-13 起「筆記轉簡報檔」改為「筆記轉摘要」（`zotero-lit notes-summary`），「轉成卡片」預設改輸出到專案 `output/`**：請重新執行 `uv run zotero-lit actions` 並匯入（相同 key 會覆蓋舊版）。
>
> **轉成卡片的編號**：編號記在 `~/.claude_lit/card_numbers/{item_key}.json`，不隨輸出資料夾搬走。把新卡複製進 vault 後可清空 `output/zotero_cards/`；重跑時已交付的卡片不重建（彈窗「已交付 N」），新畫線接續編號。vault 已編修的主筆記只更新卡片清單區，不要整檔覆蓋。vault 裡已有的論文先跑一次 `uv run zotero-lit import-numbers <論文資料夾>` 匯入編號（唯讀）。要直接寫進 vault，產生匯入檔時加 `--profile act`（`--open-obsidian` 只對這類 profile 有效）。
>
> 執行紀錄 `output/logs/zotero-actions.log`：成功時記錄輸出檔、Zotero 筆記 key、批數與警告數。

## 安裝

1. 先在終端機確認 CLI 可用：`uv run zotero-lit cards ITEM --profile staging --json` 會輸出一行 `{"ok": ...}`。右鍵動作以 `uv run --no-sync` 執行，所以更新程式後請先手動 `uv sync` 一次。
2. `.env`（放在本 repo 根目錄）加上：
   ```
   PROGRAMVERSE_DIR=D:/你的/ProgramVerse          # 選填：只有 --profile act 才需要（預設 staging 不需要）
   PROGRAMVERSE_VAULT=ProgramVerse                # 選填：Obsidian vault 名稱，用於完成後開啟主筆記
   ZOTERO_LOCAL_API_KEY=...                       # 摘要與候選要寫 Zotero 筆記時需要（uv run zotero-lit auth）
   ```
3. Zotero → 工具 → 附加元件，安裝 Actions & Tags（v2.6.1 以上）。
4. 在本 repo 資料夾執行：
   ```
   uv run zotero-lit actions
   ```
   產生 `output/zotero-actions/claude-lit-actions.yml`（不進版控），已填好本機的專案位置。
5. Zotero → 設定 → Actions & Tags：**先刪除先前手動建立的 claude-lit 動作**（不同 key，匯入不會覆蓋，選單會重複），再按 Import 選上面的檔案。

之後專案搬家、換電腦或更新本工具，重新執行第 4 步再匯入即可：key 固定，會覆蓋舊版、不會重複。

## 多台電腦

每台電腦都要各自做一次下列設定：

- **`.env` 不要跨電腦同步**（雲端硬碟、同步工具請排除它）：裡面的 local key 與路徑都只對該台有效。
- **`ZOTERO_LOCAL_API_KEY` 每台各自取得**：local key 由該台 Zotero 核發，只能在那台用；把另一台的金鑰複製過來，寫入筆記會得到「Zotero 拒絕寫入金鑰（401）」。在該台執行 `uv run zotero-lit auth`，Zotero 跳出視窗時選「永遠允許」。
- **每次更新程式後執行 `uv sync`**（先關掉使用本專案的 MCP server）：右鍵動作不會自動重建 `.venv`。舊 `.venv` 會出現 `ModuleNotFoundError`（例如 `No module named 'make_slides'`）。
- **右鍵動作也要在該台重新產生與匯入**（上方第 4、5 步），匯入檔裡是該台的專案與 uv 位置。
- 在本機分支（例如沒有對應遠端的 `develop`）上，`git pull` 要指定來源：`git pull origin zotero-obsidian-workflow`。

### 選項

| 選項 | 用途 |
| --- | --- |
| `--uv PATH` | 指定 uv 完整路徑。未指定時，動作執行時依序找使用者資料夾的 `.local/bin`（官方安裝程式的預設位置）與系統 PATH；都找不到會在彈窗說明 |
| `--profile NAME` | 「轉成卡片」用的 vault profile（預設 `act`） |
| `--open-obsidian` | 轉成卡片完成後開啟 Obsidian 主筆記（需設 `PROGRAMVERSE_VAULT`） |
| `--out FILE` | 匯入檔位置 |

## 實測清單

先做 T1，不通過就停下回報，後面都依賴它。結果請留言在 PR。

| # | 測什麼 | 怎麼做 | 通過條件 |
| --- | --- | --- | --- |
| T1 | Zotero 能啟動 uv | 在「執行 JavaScript」貼下方 T1 程式 | `exitCode` 為 0，`out` 為 uv 版本字串 |
| T2 | CLI 在 Zotero 下的環境 | 同一段程式，把 `ARGS` 換成 T2 那行 | `exitCode` 為 0 或 1，`out` 最後一行是含 `"ok"` 的 JSON；表示 `.env` 有讀到 |
| T3 | 轉成卡片 | 一篇 vault 裡還沒有的已畫線論文，條目右鍵 | 專案 `output/zotero_cards/` 出現 `{citekey}/{citekey}.md` 與 `cards/{citekey}-001.md` 起的卡片（以 `--profile act` 匯入時在 ProgramVerse）；彈窗張數與畫線數一致 |
| T3b | 已有的論文不被動到 | 對 vault 已有同名資料夾（舊流程匯入）的論文右鍵 | 彈窗顯示錯誤「主筆記已存在，但不是本工具建立的」；vault 檔案不變 |
| T4 | reader 入口 | 在 PDF reader 右鍵 | 與 T3 同結果 |
| T5 | 重跑保留人的編輯 | 改一張卡、在主筆記填 `conn`，再畫一條線後重跑 | 只多一張卡；改過的卡與 `conn` 不變；`card_count` +1 |
| T6 | 多選 | 選 3 篇，其中 1 篇沒畫線 | 2 篇成功，彈窗說明第 3 篇原因 |
| T7 | 摘要與候選 | 對同一篇跑兩個動作 | 書目下多出兩則筆記；執行中 Zotero 仍可操作 |
| T8 | 錯誤訊息 | 關掉 Local API；另拿一篇沒 PDF 的書目 | 彈窗顯示錯誤與提示，不是空白或卡住 |
| T9 | 重複觸發 | 快速點兩次摘要筆記 | 第二次立即回「正在執行中」 |
| T11 | 筆記轉摘要 | 選取一則「從注釋新增筆記」產生的筆記右鍵；再選一篇書目右鍵同一動作 | 前者彈窗顯示重點數與 `output/notes_summary/` 下的檔案，書目下多出「摘要（由筆記產生）」，每個重點有引文與頁碼；後者彈窗說明請選取筆記、不執行 |
| T12 | 卡片編號穩定 | 轉成卡片後把 `output/zotero_cards/{citekey}` 整個搬走，再畫一條線後重跑 | 只產生一張新卡，編號接續；彈窗顯示「已交付 N」與新卡編號 |
| T13 | 匯入既有編號 | 對 vault 已有的論文資料夾跑 `uv run zotero-lit import-numbers`，再畫一條線並轉成卡片 | vault 檔案不變；新卡編號為 vault 最大編號 + 1 |
| T10 | vault 端可用 | 在 AI_workbench 樞紐對新論文跑 `/annotation-card-review`，並看 ProgramVerse 的 Bases「Annotations」視圖 | skill 讀到全部卡片、`card_count` 檢查正常；論文出現在視圖中 |

T1、T2 的程式（Zotero → 工具 → 開發者 → 執行 JavaScript，勾選「以非同步函式執行」；路徑請用反斜線，JavaScript 字串中寫成 `\\`）：

```javascript
const UV = "C:\\Users\\you\\.local\\bin\\uv.exe";
const ARGS = ["--version"];   // T1
// const ARGS = ["--directory", "D:\\path\\to\\claude_lit_workflow", "run", "--no-sync",
//               "zotero-lit", "cards", "某書目KEY", "--profile", "act", "--json"];   // T2
const { Subprocess } = ChromeUtils.importESModule("resource://gre/modules/Subprocess.sys.mjs");
const proc = await Subprocess.call({ command: UV, arguments: ARGS, stderr: "stdout" });
let out = "", chunk;
while ((chunk = await proc.stdout.readString())) out += chunk;
return { exitCode: (await proc.wait()).exitCode, out };
```

## 刪除卡片

不要的卡片請在 **Zotero 刪除那條畫線**，再重跑「轉成卡片」：卡片會被列為孤兒（不會自動刪檔），由你決定刪除。若只在 vault 刪掉卡片檔案而畫線還在，重跑時會以下一個編號重新建立，留下缺號，樞紐的 `card_count` 稽核會判為「卡片遺失」。

## 疑難排解

- 彈窗「沒有收到結果」：看 `output/logs/zotero-actions.log`；或在終端機用同樣參數執行一次。
- 動作先用 Mozilla Subprocess（可取得結束碼），失敗才改用 `Zotero.Utilities.Internal.subprocess`；兩者在 Windows 都只認反斜線的完整路徑（Zotero 10 以 `PathUtils.isAbsolute` 判斷），產生匯入檔與執行時都會自動轉換。兩條都失敗時，彈窗會列出啟動錯誤。
- 只支援「我的文庫」，群組文庫的書目會被略過（Local API 讀的是 `users/0`）。
- 不開 Zotero 也能測匯入檔：`node scripts/zotero-actions/harness.mjs claude-lit-cards`（讀 `output/zotero-actions/claude-lit-actions.yml`，以假的 Zotero 物件執行，真的呼叫 CLI）。`--fake-ok`／`--fake-error` 用假的結果測彈窗；`--home DIR`、`--no-path` 測 uv 自動偵測。
- 彈窗「找不到 uv」：在終端機執行 `where uv`（macOS／Linux：`which uv`），再 `uv run zotero-lit actions --uv <該路徑>` 並重新匯入。
- 彈窗第一行是書目與簡短原因；路徑、提示另起一行，過長的技術細節會截短，完整訊息在 `output/logs/zotero-actions.log`。
- 彈窗有錯誤或警告（例如圖片標注未轉成卡片）時不會自動關閉。
