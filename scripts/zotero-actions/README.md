# Zotero 右鍵動作（Actions & Tags）

在 Zotero 裡右鍵就能執行 claude-lit，不必開終端機。用 [Actions & Tags](https://github.com/windingwind/zotero-actions-tags) 外掛（v2.6.1 以上，支援 Zotero 10）呼叫本 repo 的 CLI；邏輯都在 Python，Zotero 升版不必改這裡。

| 檔案 | 選單 | 做什麼 |
| --- | --- | --- |
| `slides-note.js` | Item Menu | 簡報摘要存成書目的 Zotero 子筆記 |
| `highlights-note.js` | Item Menu | 畫線候選存成子筆記 |
| `cards.js` | Item Menu（可多選） | 畫線與筆記 → vault 卡片（預設 `act` profile） |
| `cards-reader.js` | Reader Menu | 同上，對目前開啟的 PDF |

## 安裝

1. 先在終端機確認 CLI 可用：`uv run zotero-lit cards ITEM --profile act --json` 會輸出一行 `{"ok": ...}`。腳本以 `uv run --no-sync` 執行，所以更新程式後請先手動 `uv sync` 一次。
2. `.env`（放在本 repo 根目錄）加上：
   ```
   PROGRAMVERSE_DIR=D:/你的/ProgramVerse          # act profile 的 vault 根目錄
   PROGRAMVERSE_VAULT=ProgramVerse                # 選填：Obsidian vault 名稱，用於完成後開啟主筆記
   ZOTERO_LOCAL_API_KEY=...                       # 摘要與候選要寫 Zotero 筆記時需要（uv run zotero-lit auth）
   ```
3. Zotero → 工具 → 附加元件，安裝 Actions & Tags。
4. Actions & Tags 設定 → 新增動作，每個腳本一個：
   - Event：留空；Operation：Script；Data：貼上整個 `.js` 內容
   - Menu Label：`claude-lit：摘要筆記` 等（見表格）
   - 勾選表格中的選單位置
5. 把每個腳本開頭的 `UV` 與 `REPO` 改成你的路徑，例如 `C:/Users/you/.local/bin/uv.exe`（在終端機執行 `where uv` 可查）。寫斜線即可，腳本在 Windows 上會轉成反斜線。

## 實測清單

先做 T1，不通過就停下回報，後面都依賴它。結果請留言在 PR。

| # | 測什麼 | 怎麼做 | 通過條件 |
| --- | --- | --- | --- |
| T1 | Zotero 能啟動 uv | 在「執行 JavaScript」貼下方 T1 程式 | `exitCode` 為 0，`out` 為 uv 版本字串 |
| T2 | CLI 在 Zotero 下的環境 | 同一段程式，把 `ARGS` 換成 T2 那行 | `exitCode` 為 0 或 1，`out` 最後一行是含 `"ok"` 的 JSON；表示 `.env` 有讀到 |
| T3 | 轉成卡片 | 一篇 vault 裡還沒有的已畫線論文，條目右鍵 | ProgramVerse 出現 `{citekey}/{citekey}.md` 與 `cards/{citekey}-001.md` 起的卡片；彈窗張數與畫線數一致 |
| T3b | 已有的論文不被動到 | 對 vault 已有同名資料夾（舊流程匯入）的論文右鍵 | 彈窗顯示錯誤「主筆記已存在，但不是本工具建立的」；vault 檔案不變 |
| T4 | reader 入口 | 在 PDF reader 右鍵 | 與 T3 同結果 |
| T5 | 重跑保留人的編輯 | 改一張卡、在主筆記填 `conn`，再畫一條線後重跑 | 只多一張卡；改過的卡與 `conn` 不變；`card_count` +1 |
| T6 | 多選 | 選 3 篇，其中 1 篇沒畫線 | 2 篇成功，彈窗說明第 3 篇原因 |
| T7 | 摘要與候選 | 對同一篇跑兩個動作 | 書目下多出兩則筆記；執行中 Zotero 仍可操作 |
| T8 | 錯誤訊息 | 關掉 Local API；另拿一篇沒 PDF 的書目 | 彈窗顯示錯誤與提示，不是空白或卡住 |
| T9 | 重複觸發 | 快速點兩次摘要筆記 | 第二次立即回「正在執行中」 |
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
- 腳本先用 Mozilla Subprocess（可取得結束碼），失敗才改用 `Zotero.Utilities.Internal.subprocess`；兩者在 Windows 都只認反斜線的完整路徑（Zotero 10 以 `PathUtils.isAbsolute` 判斷），腳本會自動轉換。兩條都失敗時，彈窗會列出啟動錯誤。
- 只支援「我的文庫」，群組文庫的書目會被略過（Local API 讀的是 `users/0`）。
- 不開 Zotero 也能測腳本流程：`node scripts/zotero-actions/harness.mjs cards.js`（以假的 Zotero 物件執行，真的呼叫 CLI；`--fake-ok` 用假的成功結果測彈窗）。uv 取自 PATH，或以環境變數 `CLAUDE_LIT_UV` 指定。
- 彈窗有錯誤或警告（例如圖片標注未轉成卡片）時不會自動關閉。
