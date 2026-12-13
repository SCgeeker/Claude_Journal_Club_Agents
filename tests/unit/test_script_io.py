# -*- coding: utf-8 -*-
"""給 Zotero 腳本呼叫的 CLI 介面（spec: zotero-integration — 機器可讀結果、防止重複執行）"""

import io
import json
import os

import pytest

from claude_lit.api.errors import ZoteroError
from claude_lit.api.models import HighlightGuideResult, SlideResult, ZoteroCardsResult
from claude_lit.cli import script_io, slides, zotero_lit


@pytest.fixture(autouse=True)
def _cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # 鎖檔與 log 寫在暫存目錄
    monkeypatch.setattr(zotero_lit, "load_env_file", lambda: None)
    monkeypatch.setattr(slides, "load_env_file", lambda: None)
    return tmp_path


def _cards_result(item):
    return ZoteroCardsResult(
        output_dir="/v", index_file=f"/v/{item}.md", card_files=["/v/a.md"], created=1,
        cite_key=f"ck-{item}", zotero_item_key=item, title="T", profile="act",
        open_uri="obsidian://open?vault=PV&file=x.md",
    )


def _one_json_line(out: str) -> dict:
    lines = [l for l in out.splitlines() if l.strip()]
    assert len(lines) == 1, out
    return json.loads(lines[0])


class TestCardsJson:
    def test_success(self, monkeypatch, capsys):
        def fake(req, progress=None):
            progress and progress(type("E", (), {"message": "進度"})())
            return _cards_result(req.zotero_item)
        monkeypatch.setattr(zotero_lit, "generate_zotero_cards", fake)
        code = zotero_lit.main(["cards", "AAAA1111", "--profile", "act", "--json"])
        cap = capsys.readouterr()
        data = _one_json_line(cap.out)
        assert code == 0 and data["ok"] is True and data["action"] == "cards"
        r = data["results"][0]
        assert r["item"] == "AAAA1111" and r["created"] == 1 and r["open_uri"].startswith("obsidian://")
        assert "card_files" not in r
        assert "進度" in cap.err  # 進度走 stderr

    def test_known_error_has_hint(self, monkeypatch, capsys):
        def fake(req, progress=None):
            raise ZoteroError("Zotero Local API 未啟用", hint="到 設定 → 進階 啟用")
        monkeypatch.setattr(zotero_lit, "generate_zotero_cards", fake)
        code = zotero_lit.main(["cards", "AAAA1111", "--json"])
        r = _one_json_line(capsys.readouterr().out)["results"][0]
        assert code == 1 and r["ok"] is False and "進階" in r["hint"]

    def test_one_of_many_fails(self, monkeypatch, capsys):
        def fake(req, progress=None):
            if req.zotero_item == "BBBB2222":
                raise ZoteroError("沒有畫線", hint="先畫線")
            return _cards_result(req.zotero_item)
        monkeypatch.setattr(zotero_lit, "generate_zotero_cards", fake)
        code = zotero_lit.main(["cards", "AAAA1111", "BBBB2222", "CCCC3333", "--json"])
        data = _one_json_line(capsys.readouterr().out)
        assert code == 1 and data["ok"] is False
        assert [r["ok"] for r in data["results"]] == [True, False, True]

    def test_unexpected_exception_logged(self, monkeypatch, capsys, tmp_path):
        def fake(req, progress=None):
            raise KeyError("boom")
        monkeypatch.setattr(zotero_lit, "generate_zotero_cards", fake)
        code = zotero_lit.main(["cards", "AAAA1111", "--json"])
        r = _one_json_line(capsys.readouterr().out)["results"][0]
        assert code == 1 and r["ok"] is False and "未預期" in r["error"]
        log = (tmp_path / "output" / "logs" / "zotero-actions.log").read_text(encoding="utf-8")
        assert "cards\tAAAA1111\terror" in log and "KeyError" in log

    def test_success_logged(self, monkeypatch, tmp_path):
        monkeypatch.setattr(zotero_lit, "generate_zotero_cards", lambda req, progress=None: _cards_result("A"))
        zotero_lit.main(["cards", "AAAA1111", "--json"])
        log = (tmp_path / "output" / "logs" / "zotero-actions.log").read_text(encoding="utf-8")
        last = log.strip().splitlines()[-1]
        assert "cards\tAAAA1111\tok | " in last
        # PR #9 Zotero 實測 A3：成功時也記輸出檔與警告數
        assert "files=/v/A.md" in last and "parent=A" in last and "created=1 skipped=0" in last and "warnings=0" in last

    def test_ok_detail_slides(self):
        d = script_io.ok_detail({"output_files": ["/o/s.md"], "zotero_note_key": "N1", "zotero_note_updated": True,
                                 "zotero_item_key": "ABCD1234", "batches": 2, "warnings": ["a", "b"]})
        assert d == "ok | files=/o/s.md | note=N1(覆寫) | parent=ABCD1234 | batches=2 | warnings=2"

    def test_usage_error_is_json(self, capsys):
        code = zotero_lit.main(["cards", "--json"])  # 缺 ITEM
        data = _one_json_line(capsys.readouterr().out)
        assert code == 2 and data["ok"] is False

    def test_citekey_with_many_items(self, capsys):
        code = zotero_lit.main(["cards", "A", "B", "--citekey", "x", "--json"])
        assert code == 2 and _one_json_line(capsys.readouterr().out)["ok"] is False


class TestHighlightsAndSlidesJson:
    def test_highlights(self, monkeypatch, capsys):
        res = HighlightGuideResult(topic="T", candidates=[], erased=2, provider_used="google",
                                   zotero_note_key="NOTE0001")
        monkeypatch.setattr(zotero_lit, "generate_highlight_guide", lambda req, progress=None: res)
        code = zotero_lit.main(["highlights", "AAAA1111", "--note", "--json"])
        data = _one_json_line(capsys.readouterr().out)
        assert code == 0 and data["action"] == "highlights" and data["zotero_note_key"] == "NOTE0001"
        assert data["candidate_count"] == 0 and "candidates" not in data

    def test_slides_requires_zotero(self, capsys):
        code = slides.main(["--pdf", "x.pdf", "--json"])
        assert code == 2 and _one_json_line(capsys.readouterr().out)["ok"] is False

    def test_slides_zotero_note(self, monkeypatch, capsys):
        captured = {}

        def fake(req, progress=None, api_key=None, ollama_url=None):
            captured["req"] = req
            print("橫幅訊息不應出現在 stdout")
            return SlideResult(output_files=["/o/s.md"], topic="T", slide_count=10, style="s", detail="d",
                               language="chinese", output_format="markdown", provider_used="google",
                               preview="很長的預覽", zotero_note_key="NOTE0002")
        monkeypatch.setattr(slides, "generate_slides", fake)
        code = slides.main(["--zotero", "AAAA1111", "--zotero-note", "--json", "--no-custom"])
        data = _one_json_line(capsys.readouterr().out)
        assert code == 0 and data["ok"] is True and data["zotero_note_key"] == "NOTE0002"
        assert "preview" not in data
        assert captured["req"].zotero_item == "AAAA1111" and captured["req"].zotero_note is True


class TestEncodingAndLock:
    def test_json_is_utf8_even_on_cp950_stream(self):
        raw = io.BytesIO()
        stream = io.TextIOWrapper(raw, encoding="cp950")
        script_io.emit_json({"ok": True, "title": "知覺符號 🧠"}, stream)
        assert json.loads(raw.getvalue().decode("utf-8"))["title"] == "知覺符號 🧠"

    def test_running_lock_blocks(self, tmp_path):
        lock = tmp_path / "output" / "locks" / "slides-AAAA1111.lock"
        lock.parent.mkdir(parents=True)
        lock.write_text(str(os.getpid()), encoding="utf-8")  # 本程序仍在執行
        out = script_io.run_one("slides", "AAAA1111", lambda: {})
        assert out["ok"] is False and "正在執行" in out["error"]
        assert lock.exists()

    def test_stale_lock_taken_over(self, tmp_path):
        lock = tmp_path / "output" / "locks" / "slides-AAAA1111.lock"
        lock.parent.mkdir(parents=True)
        lock.write_text("999999999", encoding="utf-8")  # 不存在的程序
        out = script_io.run_one("slides", "AAAA1111", lambda: {"x": 1})
        assert out["ok"] is True and out["x"] == 1
        assert not lock.exists()  # 結束後清除

    def test_lock_released_after_error(self, tmp_path):
        def boom():
            raise ZoteroError("x")
        script_io.run_one("cards", "AAAA1111", boom)
        assert not list((tmp_path / "output" / "locks").glob("*.lock"))
