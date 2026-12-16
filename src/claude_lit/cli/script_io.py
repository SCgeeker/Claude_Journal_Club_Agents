# -*- coding: utf-8 -*-
"""給外部腳本（Zotero Actions & Tags）呼叫用的共用介面：`--json` 結果、結束碼、鎖檔、執行紀錄。

- 進度與一般訊息改寫 stderr；stdout 只輸出最後一行 UTF-8 JSON
- 結束碼：0 成功、1 執行錯誤、2 參數錯誤
- 同一書目同一動作以鎖檔防止同時執行；持有者已結束的鎖視為過期並接手
- 每次執行在 output/logs/zotero-actions.log 追加一行
"""

import contextlib
import json
import os
import re
import sys
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

from claude_lit.api.errors import LitWorkflowError

EXIT_OK, EXIT_ERROR, EXIT_USAGE = 0, 1, 2

LOG_FILE = Path("output") / "logs" / "zotero-actions.log"
LOCK_DIR = Path("output") / "locks"


class AlreadyRunning(LitWorkflowError):
    pass


def emit_json(payload: Dict[str, Any], stream=None) -> None:
    """一行 UTF-8 JSON；不受 console 編碼（如 Windows cp950 管線）影響。"""
    line = json.dumps(payload, ensure_ascii=False, default=str) + "\n"
    stream = stream or sys.stdout
    buf = getattr(stream, "buffer", None)
    if buf is not None:
        stream.flush()
        buf.write(line.encode("utf-8"))
        buf.flush()
    else:
        stream.write(line)
        stream.flush()


def log_line(action: str, item: str, outcome: str) -> None:
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().isoformat(timespec="seconds")
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(f"{stamp}\t{action}\t{item}\t{outcome}\n")
    except OSError:
        pass


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        # 不可用 os.kill(pid, 0)：Windows 上會直接終止該程序
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            return code.value == 259  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


@contextlib.contextmanager
def item_lock(action: str, item: str):
    LOCK_DIR.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", item)[:80] or "item"
    path = LOCK_DIR / f"{action}-{safe}.lock"
    for _ in range(2):
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            try:
                pid = int(path.read_text(encoding="utf-8").strip() or 0)
            except (OSError, ValueError):
                pid = 0
            if _pid_alive(pid):
                raise AlreadyRunning(
                    f"{item} 的 {action} 正在執行中",
                    hint="等上一次完成後再試；若確定沒有在執行，刪除 " + str(path),
                )
            with contextlib.suppress(OSError):
                path.unlink()
    else:
        raise AlreadyRunning(f"無法取得 {item} 的鎖", hint="刪除 " + str(path) + " 後重試")
    try:
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        yield
    finally:
        with contextlib.suppress(OSError):
            path.unlink()


def _error_payload(e: BaseException) -> Dict[str, Any]:
    if isinstance(e, LitWorkflowError):
        out = {"ok": False, "error": str(e)}
        if e.hint:
            out["hint"] = e.hint
        return out
    return {
        "ok": False,
        "error": f"未預期的錯誤：{e}",
        "hint": f"詳見 {LOG_FILE}",
    }


def ok_detail(data: Dict[str, Any]) -> str:
    """成功時的日誌內容：輸出檔、Zotero 筆記 key、批數與警告數。"""
    parts = ["ok"]
    files = list(data.get("output_files") or [])
    for k in ("output_file", "index_file"):
        if data.get(k):
            files.append(data[k])
    if files:
        parts.append("files=" + ";".join(str(f) for f in files))
    if data.get("zotero_note_key"):
        parts.append(f"note={data['zotero_note_key']}" + ("(覆寫)" if data.get("zotero_note_updated") else ""))
    if data.get("zotero_item_key"):
        parts.append(f"parent={data['zotero_item_key']}")
    if data.get("zotero_attachment_key"):
        parts.append(f"pdf={data.get('pdf_name') or ''}({data['zotero_attachment_key']})")
    if (data.get("batches") or 1) > 1:
        parts.append(f"batches={data['batches']}")
    if "created" in data:
        parts.append(f"created={data.get('created', 0)} skipped={data.get('skipped', 0)}")
    parts.append(f"warnings={len(data.get('warnings') or [])}")
    return " | ".join(parts)


def run_one(action: str, item: str, fn: Callable[[], Dict[str, Any]]) -> Dict[str, Any]:
    """在鎖內執行一筆；回傳 JSON 結果（失敗不拋出）。"""
    try:
        with item_lock(action, item):
            data = fn()
        out = {"ok": True, "item": item, **data}
        log_line(action, item, ok_detail(data))
    except Exception as e:  # noqa: BLE001 — 任何例外都要轉成 JSON
        out = {"item": item, **_error_payload(e)}
        detail = out["error"]
        if not isinstance(e, LitWorkflowError):
            detail += " | " + traceback.format_exc().replace("\n", " ⏎ ")
        log_line(action, item, "error: " + detail)
    return out


def run_json(action: str, items: Iterable[str], fn: Callable[[str], Dict[str, Any]],
             *, many: bool = False) -> int:
    """依序執行各筆並輸出 JSON。期間的 print 全改寫到 stderr。

    many=True 時輸出 `{"ok", "action", "results": [...]}`；否則輸出單筆結果（加上 action）。
    """
    real_stdout = sys.stdout
    results: List[Dict[str, Any]] = []
    with contextlib.redirect_stdout(sys.stderr):
        for item in items:
            results.append(run_one(action, item, lambda item=item: fn(item)))
    ok = all(r["ok"] for r in results) and bool(results)
    if many:
        emit_json({"ok": ok, "action": action, "results": results}, real_stdout)
    else:
        emit_json({"action": action, **results[0]}, real_stdout)
    return EXIT_OK if ok else EXIT_ERROR


def usage_error(action: str, message: str) -> int:
    emit_json({"ok": False, "action": action, "error": message, "hint": "參數錯誤，執行 --help 查看用法"})
    return EXIT_USAGE


def wants_json(argv: Optional[List[str]]) -> bool:
    return "--json" in (sys.argv[1:] if argv is None else argv)


def parse_or_json(parser, argv, action: str):
    """argparse 的參數錯誤在 --json 模式下也輸出 JSON（結束碼 2）。回傳 (args, exit_code)。"""
    if not wants_json(argv):
        return parser.parse_args(argv), None
    err = sys.stderr
    try:
        with contextlib.redirect_stdout(err):
            return parser.parse_args(argv), None
    except SystemExit as e:
        if e.code in (0, None):
            raise
        return None, usage_error(action, "參數錯誤（詳見 stderr）")
