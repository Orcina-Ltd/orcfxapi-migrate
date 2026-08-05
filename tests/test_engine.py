"""Tests for the step-independent machinery: path walking and the
newline-preserving read/rewrite cycle."""

from __future__ import annotations

from orcfxapi_migrate.engine import migrateFile, walkPaths
from orcfxapi_migrate.migrations import MIGRATIONS


def test_walkpaths_expands_directories_recursively(tmp_path):
    (tmp_path / "sub").mkdir()
    a = tmp_path / "a.py"
    b = tmp_path / "sub" / "b.py"
    other = tmp_path / "notes.txt"
    for f in (a, b, other):
        f.write_text("", encoding="utf-8")
    assert walkPaths([tmp_path]) == [a, b]
    assert walkPaths([a]) == [a]
    assert walkPaths([other]) == []


def test_crlf_source_stays_crlf(tmp_path):
    work = tmp_path / "crlf.py"
    work.write_bytes(b"import OrcFxAPI\r\n\r\nstatus = OrcFxAPI.stOK\r\n")
    changes, _ = migrateFile(work, MIGRATIONS, dryRun=False)
    assert len(changes) == 1
    result = work.read_bytes()
    assert result == b"import OrcFxAPI\r\n\r\nstatus = OrcFxAPI.StatusCode.OK\r\n"


def test_lf_source_stays_lf(tmp_path):
    work = tmp_path / "lf.py"
    work.write_bytes(b"import OrcFxAPI\n\nstatus = OrcFxAPI.stOK\n")
    changes, _ = migrateFile(work, MIGRATIONS, dryRun=False)
    assert len(changes) == 1
    assert work.read_bytes() == b"import OrcFxAPI\n\nstatus = OrcFxAPI.StatusCode.OK\n"


def test_utf8_bom_is_preserved(tmp_path):
    # LibCST swallows a leading BOM rather than round-tripping it, so
    # the engine strips and restores it explicitly.
    work = tmp_path / "bom.py"
    work.write_bytes(b"\xef\xbb\xbfimport OrcFxAPI\r\n\r\nstatus = OrcFxAPI.stOK\r\n")
    changes, _ = migrateFile(work, MIGRATIONS, dryRun=False)
    assert len(changes) == 1
    assert work.read_bytes() == (
        b"\xef\xbb\xbfimport OrcFxAPI\r\n\r\nstatus = OrcFxAPI.StatusCode.OK\r\n"
    )


def test_dry_run_reports_but_does_not_write(tmp_path):
    original = b"import OrcFxAPI\n\nstatus = OrcFxAPI.stOK\n"
    work = tmp_path / "dry.py"
    work.write_bytes(original)
    changes, _ = migrateFile(work, MIGRATIONS, dryRun=True)
    assert len(changes) == 1
    assert work.read_bytes() == original


def test_unchanged_file_is_not_rewritten(tmp_path):
    # mtime must not churn on files that need no changes.
    work = tmp_path / "clean.py"
    work.write_bytes(b"import OrcFxAPI\n\nmodel = OrcFxAPI.Model()\n")
    before = work.stat().st_mtime_ns
    changes, _ = migrateFile(work, MIGRATIONS, dryRun=False)
    assert changes == []
    assert work.stat().st_mtime_ns == before


def test_non_utf8_file_is_skipped(tmp_path):
    work = tmp_path / "latin1.py"
    original = b"# caf\xe9\nimport OrcFxAPI\nstatus = OrcFxAPI.stOK\n"
    work.write_bytes(original)
    changes, detections = migrateFile(work, MIGRATIONS, dryRun=False)
    assert changes == []
    assert detections == []
    assert work.read_bytes() == original


def test_unparseable_file_is_skipped(tmp_path):
    work = tmp_path / "broken.py"
    original = b"def broken(:\n"
    work.write_bytes(original)
    changes, detections = migrateFile(work, MIGRATIONS, dryRun=False)
    assert changes == []
    assert detections == []
    assert work.read_bytes() == original
