// claude-lit：轉成卡片
// Actions & Tags → 新增動作：Operation = Script，Menu Label = 「claude-lit：轉成卡片」，勾選 Item Menu。
// 安裝與測試步驟見同資料夾 README.md。

// ── 依你的電腦修改 ────────────────────────────────────────────────────────────
const UV = "C:/Users/YOU/.local/bin/uv.exe";          // uv 完整路徑，用斜線
const REPO = "D:/path/to/claude_lit_workflow";         // 本 repo 位置（.env 放這裡）
const TITLE = "claude-lit：轉成卡片";
const ACTION = "cards";
const PROFILE = "act";                                // config/vault_profiles.yaml 的 profile
const OPEN_OBSIDIAN = false;                          // true：完成後開啟 Obsidian 主筆記（需設 PROGRAMVERSE_VAULT）
const buildArgs = (keys) => ["zotero-lit", "cards", ...keys, "--profile", PROFILE, "--json"];

// ── 以下共用，通常不用改 ──────────────────────────────────────────────────────
const Zotero = require("Zotero");

function topLevelKey(it) {
  while (it && it.parentID) it = Zotero.Items.get(it.parentID);
  if (!it || !it.isRegularItem()) return null;
  if (it.libraryID !== Zotero.Libraries.userLibraryID) return null; // Local API 只讀「我的文庫」
  return it.key;
}

// 執行 CLI，回傳 { out, exitCode }。優先用 Mozilla Subprocess（取得結束碼），失敗再退回 Zotero 內建。
async function runCLI(args) {
  // --no-sync：不在執行時重裝套件（常駐的 MCP server 可能鎖住 .venv 內的 exe）
  const full = ["--directory", REPO, "run", "--no-sync", ...args];
  try {
    const CU = typeof ChromeUtils !== "undefined" ? ChromeUtils : Zotero.getMainWindow().ChromeUtils;
    const { Subprocess } = CU.importESModule("resource://gre/modules/Subprocess.sys.mjs");
    const proc = await Subprocess.call({
      command: Zotero.isWin ? UV.replace(/\//g, "\\") : UV,
      arguments: full,
      stderr: "stdout",            // 進度與結果同一管線，避免 stderr 塞滿卡住
      environment: { PYTHONUTF8: "1" },
      environmentAppend: true,
    });
    let out = "", chunk;
    while ((chunk = await proc.stdout.readString())) out += chunk;
    const { exitCode } = await proc.wait();
    return { out, exitCode };
  } catch (e) {
    Zotero.debug("[claude-lit] Subprocess 失敗，改用 Zotero.Utilities.Internal.subprocess：" + e);
    // 此函式以「路徑含 /」判斷完整路徑，所以 UV 要用斜線
    const out = await Zotero.Utilities.Internal.subprocess(UV, full);
    return { out: out || "", exitCode: null };
  }
}

function lastJSON(out) {
  const lines = out.trim().split(/\r?\n/).reverse();
  for (const l of lines) {
    if (l.startsWith("{")) {
      try { return JSON.parse(l); } catch (e) { /* 繼續往上找 */ }
    }
  }
  return null;
}

function popup(headline, lines, ms = 10000) {
  const pw = new Zotero.ProgressWindow({ closeOnClick: true });
  pw.changeHeadline(headline);
  for (const l of lines) pw.addDescription(l);
  pw.show();
  if (ms) pw.startCloseTimer(ms);
  return pw;
}

function describe(r) {
  if (!r.ok) return [`✗ ${r.item}：${r.error}${r.hint ? "（" + r.hint + "）" : ""}`];
  const warns = (r.warnings || []).map(w => `  ⚠ ${w}`);
  return [summary(r).replace(/^✓/, warns.length ? "⚠" : "✓"), ...warns];
}

function summary(r) {
  if (ACTION === "cards") return `✓ ${r.title}：新增 ${r.created}、保留 ${r.skipped}${r.orphans && r.orphans.length ? "、孤兒 " + r.orphans.length : ""}`;
  if (ACTION === "highlights") return `✓ ${r.topic || r.item}：候選 ${r.candidate_count} 段，筆記 ${r.zotero_note_key || "-"}`;
  return `✓ ${r.topic || r.item}：摘要筆記 ${r.zotero_note_key || "-"}`;
}

async function run(keys) {
  if (!keys.length) {
    popup(TITLE, ["沒有可處理的書目（只支援「我的文庫」中的一般書目）"]);
    return;
  }
  const waiting = popup(TITLE, [`處理 ${keys.length} 筆，完成後會再通知…`], 0);
  let res = null, out = "", exitCode = null;
  try {
    ({ out, exitCode } = await runCLI(buildArgs(keys)));
    res = lastJSON(out);
  } catch (e) {
    out = String(e);
  }
  waiting.close();
  if (!res) {
    popup(TITLE, ["✗ 沒有收到結果", (out || "").slice(-300), "詳見 claude_lit_workflow/output/logs/zotero-actions.log"], 0);
    return;
  }
  const results = res.results || [res];
  const hasWarn = results.some(r => (r.warnings || []).length);
  popup(TITLE, results.flatMap(describe), res.ok && !hasWarn ? 10000 : 0);   // 有錯誤或警告時不自動關閉
  if (OPEN_OBSIDIAN && res.ok) {
    const uri = results.map(r => r.open_uri).find(Boolean);
    if (uri) Zotero.launchURL(uri);
  }
}

if (!items || !items.length) return;
await run([...new Set(items.map(topLevelKey).filter(Boolean))]);   // 多選一次處理
