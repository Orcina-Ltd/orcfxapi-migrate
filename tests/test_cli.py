"""End-to-end tests of the command-line entry point."""

from __future__ import annotations

import pytest

from orcfxapi_migrate import __version__
from orcfxapi_migrate.cli import main


def test_no_python_files_exits_1(tmp_path, capsys):
    (tmp_path / "notes.txt").write_text("", encoding="utf-8")
    assert main([str(tmp_path)]) == 1
    assert "No Python files found" in capsys.readouterr().err


def test_dry_run_reports_without_modifying(tmp_path, capsys):
    work = tmp_path / "script.py"
    original = b"import OrcFxAPI\n\nstatus = OrcFxAPI.stOK\n"
    work.write_bytes(original)
    assert main(["--dry-run", str(work)]) == 0
    assert work.read_bytes() == original
    out = capsys.readouterr().out
    assert "Would change 1 site(s)" in out
    assert "OrcFxAPI.StatusCode.OK" in out


def test_real_run_rewrites_and_summarises(tmp_path, capsys):
    work = tmp_path / "script.py"
    work.write_bytes(
        b"import OrcFxAPI\n"
        b"\n"
        b"status = OrcFxAPI.stOK\n"
        b"fields = vars(spec)\n"
    )
    assert main([str(work)]) == 0
    assert b"OrcFxAPI.StatusCode.OK" in work.read_bytes()
    out = capsys.readouterr().out
    assert "Changed 1 site(s)" in out
    assert "1 site(s) need manual review" in out


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["--version"])
    assert excinfo.value.code == 0
    assert __version__ in capsys.readouterr().out
