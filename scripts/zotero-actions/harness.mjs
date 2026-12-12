// 在 Node 中以假的 Zotero 物件執行動作腳本（不需 Zotero）：node harness.mjs cards.js [reader]
// 會真的呼叫本機 uv 與 CLI；Zotero 未開啟時應看到「無法連線 Zotero」的彈窗內容。
import fs from "fs"; import { execFileSync } from "child_process";
const [file, mode] = process.argv.slice(2);
let src = fs.readFileSync(file, "utf8")
  .replace(/const UV = .*/, `const UV = "${execFileSync("which",["uv"]).toString().trim()}";`)
  .replace(/const REPO = .*/, `const REPO = "/home/user/claude_lit_workflow";`);
const popups = [];
const Zotero = {
  isWin: false, debug: () => {}, Libraries: { userLibraryID: 1 },
  Items: { get: (id) => ({ key: "ABCD1234", parentID: null, libraryID: 1, isRegularItem: () => true }) },
  getMainWindow: () => ({ ChromeUtils: { importESModule: () => { throw new Error("no ChromeUtils in harness"); } } }),
  Utilities: { Internal: { subprocess: async (cmd, args) => {
    try { return execFileSync(cmd, args, { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }); }
    catch (e) { return e.stdout; } } } },
  ProgressWindow: class { constructor(){this.l=[];} changeHeadline(h){this.h=h;} addDescription(d){this.l.push(d);} show(){popups.push(this);} startCloseTimer(){} close(){this.closed=true;} },
  launchURL: (u) => popups.push({ h: "launch", l: [u] }),
};
const att = { key: "PDF00001", parentID: 7, libraryID: 1, isRegularItem: () => false };
const items = mode === "reader" ? null : [{ key: "ABCD1234", parentID: null, libraryID: 1, isRegularItem: () => true }, att];
const item = mode === "reader" ? att : undefined;
const fn = new Function("items", "item", "require", "ChromeUtils", `return (async () => {\n${src}\n})();`);
await fn(items, item, () => Zotero, undefined);
for (const p of popups.filter(p => !p.closed)) console.log(p.h, "|", p.l.join(" / ").slice(0, 400));
