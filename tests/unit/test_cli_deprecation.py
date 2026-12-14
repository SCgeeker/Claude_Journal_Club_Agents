# -*- coding: utf-8 -*-
"""zotero-first-reading：CLI 的 --from-note 與停止開發提示（spec: cli）"""

import json

import pytest

from claude_lit.api import deprecation
from claude_lit.api.models import SlideResult, ZettelResult
from claude_lit.cli import slides, zettel


@pytest.fixture(autouse=True)
def _cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(slides, "load_env_file", lambda: None)
    monkeypatch.setattr(zettel, "load_env_file", lambda: None)


def _result(**kw):
    base = dict(output_files=["/o/s.md"], topic="T", slide_count=3, style="s", detail="d",
                language="chinese", output_format="markdown", provider_used="google")
    base.update(kw)
    return SlideResult(**base)


@pytest.fixture
def fake_slides(monkeypatch):
    captured = {}

    def fake(req, progress=None, api_key=None, ollama_url=None):
        captured["req"] = req
        return _result(zotero_source_notes=req.zotero_notes or [])
    monkeypatch.setattr(slides, "generate_slides", fake)
    return captured


def test_pdf_source_prints_notice_on_stderr(fake_slides, capsys):
    code = slides.main(["--pdf", "x.pdf", "--no-custom"])
    out, err = capsys.readouterr()
    assert code == 0
    assert deprecation.CLI_SLIDES in err and deprecation.CLI_SLIDES not in out


@pytest.mark.parametrize("argv", [["--zotero", "AAAA1111"], ["--from-note", "NOTE0001"]])
def test_zotero_sources_no_notice(fake_slides, capsys, argv):
    code = slides.main(argv + ["--no-custom"])
    assert code == 0 and "停止開發" not in capsys.readouterr().err


def test_from_note_json(fake_slides, capsys):
    code = slides.main(["--from-note", "NOTE0001", "NOTE0002", "--json", "--no-custom"])
    out, err = capsys.readouterr()
    lines = [l for l in out.splitlines() if l.strip()]
    data = json.loads(lines[-1])
    assert code == 0 and len(lines) == 1 and data["ok"] is True
    assert data["zotero_source_notes"] == ["NOTE0001", "NOTE0002"]
    assert fake_slides["req"].zotero_notes == ["NOTE0001", "NOTE0002"]
    assert "停止開發" not in err


@pytest.mark.parametrize("argv", [
    ["--from-note", "NOTE0001", "--zotero", "AAAA1111"],
    ["--from-note", "NOTE0001", "--pdf", "x.pdf"],
])
def test_from_note_conflicts(fake_slides, capsys, argv):
    code = slides.main(argv + ["--json"])
    assert code == 2
    assert json.loads(capsys.readouterr().out.strip())["ok"] is False


def test_from_note_zotero_note_allowed(fake_slides):
    """PR #9 補充需求 B3：筆記轉簡報也可存成 Zotero 筆記"""
    assert slides.main(["--from-note", "NOTE0001", "--zotero-note", "--no-custom"]) == 0
    assert fake_slides["req"].zotero_note is True


def test_default_detail_comprehensive(fake_slides):
    assert slides.main(["--zotero", "AAAA1111", "--no-custom"]) == 0
    assert fake_slides["req"].detail.value == "comprehensive"


def test_max_chars_passthrough(fake_slides):
    assert slides.main(["--zotero", "AAAA1111", "--max-chars", "60000", "--no-custom"]) == 0
    assert fake_slides["req"].max_chars == 60000


def test_zettel_notice_on_stderr(monkeypatch, capsys, tmp_path):
    def fake(req, progress=None, **kw):
        return ZettelResult(output_dir=str(tmp_path), index_file="i.md", card_files=[], card_count=0,
                            cite_key="x", provider_used="google")
    monkeypatch.setattr(zettel, "generate_zettel", fake)
    monkeypatch.setattr("sys.argv", ["zettel", "--pdf", "x.pdf", "--no-custom"])
    code = zettel.main()
    out, err = capsys.readouterr()
    assert deprecation.CLI_ZETTEL in err and deprecation.CLI_ZETTEL not in out
    assert code in (0, None)
