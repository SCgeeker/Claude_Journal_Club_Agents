# cli Specification

## Purpose
TBD - created by archiving change package-cli. Update Purpose after archive.
## Requirements
### Requirement: 可安裝套件
系統 MUST 能以 `uv build` 產出 wheel，並在無原始碼樹的乾淨虛擬環境中安裝後正常執行 console scripts（`slides`、`zettel`、`setup`、`mcp-server`）。原始碼 MUST NOT 依賴 `sys.path` 操作或原始碼樹相對路徑。

#### Scenario: wheel 冒煙
- **WHEN** 以 wheel 安裝到乾淨 venv 後執行 `slides --list-options` 與 `mcp-server --help`
- **THEN** 兩者 exit code 0，無 ImportError，選項清單正常顯示

#### Scenario: 無 sys.path hack 殘留
- **WHEN** 掃描 `src/claude_lit/` 原始碼
- **THEN** 不存在任何 `sys.path.insert` 呼叫

### Requirement: 資源解析順序
套件內建模板與設定 MUST 以 `importlib.resources` 載入；當 cwd 存在同名使用者檔（`templates/...`、`config/...`）時 MUST 優先使用 cwd 版本；明確傳入的路徑參數優先於一切。

#### Scenario: 套件內建可載入
- **WHEN** 在無 cwd 覆蓋檔的目錄初始化 SlideMaker（不給 template_path）
- **THEN** 從套件內資源成功載入 journal_club 模板與 academic_styles.yaml

#### Scenario: cwd 使用者檔覆蓋
- **WHEN** cwd 存在 `templates/prompts/journal_club_template.jinja2`
- **THEN** 資源解析回傳 cwd 版本而非套件內建

### Requirement: CLI 入口與編碼防護
console scripts MUST 由 `claude_lit.cli.*` 提供；CLI 入口 MUST 在非 UTF-8 stdout 時重設為 UTF-8（errors=replace），確保 Windows cp950 環境下含 emoji 與中文的輸出不會崩潰。

#### Scenario: 全模組可 import
- **WHEN** 逐一 import `claude_lit` 的所有子模組
- **THEN** 無 ImportError（重相依模組允許以 optional-dependency 缺席訊息失敗除外）

### Requirement: zettel CLI grounding 開關
`uv run zettel` MUST 預設啟用 grounding gate（對應 `ZettelRequest.ground=True`），並 MUST 提供 `--no-ground` 旗標關閉它（供批量重跑、除錯等情境）。旗標僅切換 `request.ground`，不改變其他行為。

#### Scenario: 預設啟用 grounding
- **WHEN** 執行 `uv run zettel --pdf paper.pdf`（未帶 `--no-ground`）
- **THEN** 傳入核心 API 的 `ZettelRequest.ground` 為 True

#### Scenario: --no-ground 關閉 grounding
- **WHEN** 執行 `uv run zettel --pdf paper.pdf --no-ground`
- **THEN** 傳入核心 API 的 `ZettelRequest.ground` 為 False，gate 不抹除任何卡片

### Requirement: Zotero 指令
`uv run slides` MUST 提供 `--zotero ITEM` 與 `--zotero-note`。系統 MUST 提供 `uv run zotero-lit`，子指令 `auth`（申請 Zotero 10+ local API 寫入金鑰）、`highlights`（畫線候選提示，`--note` 存成 Zotero 筆記）、`cards`（由標注生成卡片，`--out`、`--colors`、`--color-label`、`--force`）。CLI 僅組 request 並呈現結果。

#### Scenario: --zotero-note 缺 --zotero
- **WHEN** 執行 `uv run slides --zotero-note`
- **THEN** 參數錯誤結束

### Requirement: 停止開發的用法顯示提示
執行 `zettel`，或以 Zotero 書目與筆記以外的來源（PDF、URL、知識庫、只給主題）執行 `slides` 時，CLI MUST 在 stderr 顯示一行提示，說明該用法已停止開發，並指出對應的 Zotero 指令。提示 MUST NOT 改變 stdout、結束碼與輸出檔案。以 `--zotero` 或 `--from-note` 執行 `slides` 時 MUST NOT 顯示提示。

#### Scenario: 執行 zettel
- **WHEN** 執行 `zettel --pdf paper.pdf`
- **THEN** stderr 有一行停止開發的提示，卡片照常產生，結束碼不變

#### Scenario: 從 Zotero 書目產生簡報檔
- **WHEN** 執行 `slides --zotero ITEM`
- **THEN** 不顯示停止開發的提示

### Requirement: 文件以 Zotero 流程為主
README（雙語）與 `guide` 的說明 MUST 先介紹 Zotero 閱讀流程（畫線候選、摘要筆記、轉成卡片、筆記轉摘要、從書目或筆記產生簡報檔），並把停止開發的用法集中在單獨一節，註明功能仍可使用。

#### Scenario: guide 建議指令
- **WHEN** 執行 `guide`
- **THEN** 說明先列 Zotero 流程，`zettel` 標示為停止開發

### Requirement: Zotero 筆記與卡片編號指令
`zotero-lit` MUST 提供 `notes-summary NOTE... [--note] [--output] [--language] [--json]`（筆記轉摘要）與 `import-numbers DIR [--item KEY]`（從既有卡片資料夾匯入編號，唯讀）。`notes-summary --json` 的結果 MUST 以逗號串接的筆記 key 為識別。`zotero-lit actions --profile` 的預設 MUST 為 `staging`。

#### Scenario: 右鍵動作呼叫筆記轉摘要
- **WHEN** 執行 `zotero-lit notes-summary NOTE1 NOTE2 --note --json`
- **THEN** stdout 只有一行 JSON，`action` 為 `notes-summary`，`item` 為 `NOTE1,NOTE2`

#### Scenario: 匯入不存在的資料夾
- **WHEN** 執行 `zotero-lit import-numbers` 指向不存在的資料夾
- **THEN** 結束碼為 1，說明原因

