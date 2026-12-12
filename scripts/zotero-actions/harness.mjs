// 在 Node 中以假的 Zotero 物件執行動作腳本（不需開 Zotero），Windows／macOS／Linux 皆可：
//   node scripts/zotero-actions/harness.mjs cards.js            # 條目選單，真的呼叫本機 uv 與 CLI
//   node scripts/zotero-actions/harness.mjs cards-reader.js reader
//   node scripts/zotero-actions/harness.mjs cards.js --fake-ok  # 不呼叫 CLI，用假的成功結果測彈窗
// uv 路徑預設取 PATH 中的 uv，可用環境變數 CLAUDE_LIT_UV 指定；ITEM 預設 ABCD1234，可用 CLAUDE_LIT_ITEM 指定。
import fs from "fs";
import path from "path";
import { execFileSync } from "child_process";
import { fileURLToPath } from "url";

const here = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const file = path.resolve(here, args.find(a => a.endsWith(".js")) || "cards.js");
const reader = args.includes("reader");
const fakeOk = args.includes("--fake-ok");
const itemKey = process.env.CLAUDE_LIT_ITEM || "ABCD1234";

function findUv() {
  if (process.env.CLAUDE_LIT_UV) return process.env.CLAUDE_LIT_UV;
  const finder = process.platform === "win32" ? "where" : "which";
  return execFileSync(finder, ["uv"]).toString().split(/\r?\n/)[0].trim();
}
const toSlash = (p) => p.replace(/\\/g, "/");
const repo = toSlash(path.resolve(here, "..", ".."));

let src = fs.readFileSync(file, "utf8")
  .replace(/const UV = .*/, `const UV = ${JSON.stringify(fakeOk ? "uv" : toSlash(findUv()))};`)
  .replace(/const REPO = .*/, `const REPO = ${JSON.stringify(repo)};`);

const fakeResult = JSON.stringify({
  ok: true, action: "cards",
  results: [{ ok: true, item: itemKey, title: "Fake paper", created: 2, skipped: 0, orphans: [],
              warnings: ["1 個圖片標注（框選的圖）未轉成卡片"], open_uri: "obsidian://open?vault=PV&file=x.md" }],
});

const popups = [];
const Zotero = {
  isWin: process.platform === "win32",
  debug: () => {},
  Libraries: { userLibraryID: 1 },
  Items: { get: () => ({ key: itemKey, parentID: null, libraryID: 1, isRegularItem: () => true }) },
  getMainWindow: () => ({ ChromeUtils: { importESModule: () => { throw new Error("harness：沒有 ChromeUtils"); } } }),
  Utilities: { Internal: { subprocess: async (cmd, argv) => {
    if (fakeOk) return "⏳ 進度\n" + fakeResult + "\n";
    try {
      return execFileSync(cmd, argv, { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] });
    } catch (e) {
      return e.stdout;  // 結束碼非 0 時仍取 stdout 的 JSON
    }
  } } },
  ProgressWindow: class {
    constructor() { this.lines = []; }
    changeHeadline(h) { this.h = h; }
    addDescription(d) { this.lines.push(d); }
    show() { popups.push(this); }
    startCloseTimer(ms) { this.autoClose = ms; }
    close() { this.closed = true; }
  },
  launchURL: (u) => popups.push({ h: "（開啟）", lines: [u] }),
};

const attachment = { key: "PDF00001", parentID: 7, libraryID: 1, isRegularItem: () => false };
const regular = { key: itemKey, parentID: null, libraryID: 1, isRegularItem: () => true };
const items = reader ? null : [regular, attachment];
const item = reader ? attachment : undefined;

const fn = new Function("items", "item", "require", "ChromeUtils", `return (async () => {\n${src}\n})();`);
await fn(items, item, () => Zotero, undefined);
for (const p of popups.filter(p => !p.closed)) {
  console.log(`[${p.h}]${p.autoClose ? "" : "（不自動關閉）"}`);
  for (const l of p.lines) console.log("  " + l);
}
