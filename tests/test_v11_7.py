"""Fixture-pair and detection tests for the 11.7 migration step.

Each `tests/fixtures/<case>_before.py` / `<case>_after.py` pair locks in
one rewrite kind: the migrated `_before` content must equal the `_after`
content. Line-ending differences are normalised here because git may
check the fixtures out with either convention; newline preservation has
its own dedicated tests in test_engine.py.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from orcfxapi_migrate.engine import migrateFile
from orcfxapi_migrate.migrations import MIGRATIONS

FIXTURES = Path(__file__).parent / "fixtures"
CASES = sorted(p.name[: -len("_before.py")] for p in FIXTURES.glob("*_before.py"))


def _normalise(text: str) -> str:
    return text.replace("\r\n", "\n")


def _read(path: Path) -> str:
    return _normalise(path.read_bytes().decode("utf-8"))


def _migrateSource(source: str, tmp_path: Path):
    work = tmp_path / "case.py"
    work.write_bytes(source.encode("utf-8"))
    changes, detections = migrateFile(work, MIGRATIONS, dryRun=False)
    return _normalise(work.read_bytes().decode("utf-8")), changes, detections


def test_fixture_cases_are_present():
    assert len(CASES) >= 7
    for case in CASES:
        assert (FIXTURES / f"{case}_after.py").is_file(), f"missing after-file for {case}"


@pytest.mark.parametrize("case", CASES)
def test_fixture_pair(case, tmp_path):
    work = tmp_path / f"{case}.py"
    shutil.copyfile(FIXTURES / f"{case}_before.py", work)
    changes, _ = migrateFile(work, MIGRATIONS, dryRun=False)
    assert _read(work) == _read(FIXTURES / f"{case}_after.py")
    changed = _read(FIXTURES / f"{case}_before.py") != _read(FIXTURES / f"{case}_after.py")
    assert bool(changes) == changed


@pytest.mark.parametrize("case", CASES)
def test_fixture_idempotent(case, tmp_path):
    # Every step must be a no-op on source already in its target spelling.
    after = FIXTURES / f"{case}_after.py"
    work = tmp_path / f"{case}.py"
    shutil.copyfile(after, work)
    changes, _ = migrateFile(work, MIGRATIONS, dryRun=False)
    assert changes == []
    assert _read(work) == _read(after)


def test_import_later_in_file_still_enables_rewrites(tmp_path):
    # An `import OrcFxAPI` anywhere in the file (e.g. inside a function
    # near the end, as in some real-world test harnesses) must enable
    # rewrites of uses that appear earlier in the file.
    source = (
        "def status():\n"
        "    return OrcFxAPI.stOK\n"
        "\n"
        "\n"
        "def load():\n"
        "    import OrcFxAPI\n"
        "\n"
        "\n"
        "load()\n"
        "print(status())\n"
    )
    result, changes, _ = _migrateSource(source, tmp_path)
    assert "OrcFxAPI.StatusCode.OK" in result
    assert len(changes) == 1


def test_canonical_name_without_import_still_rewrites(tmp_path):
    # Engine-hosted scripts (external functions, user-defined results,
    # post-calculation actions) receive OrcFxAPI from their host
    # environment without importing it, so the canonical name is always
    # treated as the module.
    source = "def UserDefinedResults(model):\n    return OrcFxAPI.lrpNodes\n"
    result, changes, _ = _migrateSource(source, tmp_path)
    assert "OrcFxAPI.LineResultPoints.Nodes" in result
    assert len(changes) == 1


def test_other_names_without_import_are_untouched(tmp_path):
    # A non-canonical name only becomes an alias via an import statement.
    source = "status = ofx.stOK\n"
    result, changes, _ = _migrateSource(source, tmp_path)
    assert result == source
    assert changes == []


def test_from_import_of_legacy_name_is_flagged_not_rewritten(tmp_path):
    source = "from OrcFxAPI import stOK, Model\n\nstatus = stOK\nmodel = Model()\n"
    result, changes, detections = _migrateSource(source, tmp_path)
    assert result == source
    assert changes == []
    kinds = [d.kind for d in detections]
    assert kinds == ["from-import"]
    assert "stOK" in detections[0].message
    # Model is a current name, so it must not be flagged.
    assert all("Model" not in d.message for d in detections)


def test_removed_names_are_flagged_not_rewritten(tmp_path):
    source = (
        "import OrcFxAPI\n"
        "\n"
        "params = OrcFxAPI.SolveEquationParameters()\n"
        "x = OrcFxAPI.SolveEquation(f, 0.0, 1.0, params)\n"
    )
    result, changes, detections = _migrateSource(source, tmp_path)
    assert result == source
    assert changes == []
    assert [(d.kind, d.line) for d in detections] == [("removed", 3), ("removed", 4)]
    assert "scipy.optimize" in detections[1].message


def test_from_import_of_removed_name_is_flagged(tmp_path):
    source = "from OrcFxAPI import SolveEquation\n"
    result, changes, detections = _migrateSource(source, tmp_path)
    assert result == source
    assert changes == []
    assert [d.kind for d in detections] == ["removed"]


def test_from_import_star_is_flagged(tmp_path):
    source = "from OrcFxAPI import *\n"
    result, changes, detections = _migrateSource(source, tmp_path)
    assert result == source
    assert changes == []
    assert [d.kind for d in detections] == ["from-import-star"]


def test_vars_call_is_flagged(tmp_path):
    source = "import OrcFxAPI\n\nfields = vars(spec)\n"
    result, changes, detections = _migrateSource(source, tmp_path)
    assert result == source
    assert changes == []
    assert [d.kind for d in detections] == ["vars"]


def test_toleranceintervals_unpacking_is_flagged(tmp_path):
    source = (
        "import OrcFxAPI\n"
        "\n"
        "for lower, upper in stats.ToleranceIntervals():\n"
        "    print(lower, upper)\n"
    )
    result, changes, detections = _migrateSource(source, tmp_path)
    assert result == source
    assert changes == []
    assert [d.kind for d in detections] == ["ToleranceIntervals"]


def test_range_graph_curve_compared_with_undefined_is_flagged(tmp_path):
    source = (
        "import OrcFxAPI as ofx\n"
        "from OrcFxAPI import OrcinaUndefinedReal\n"
        "\n"
        "a = rg.Upper[i] == ofx.OrcinaUndefinedReal()\n"
        "b = OrcinaUndefinedReal() != line.RangeGraph(name).Lower\n"
        "c = rg.StdDev == OrcFxAPI.OrcinaUndefinedReal()\n"
        "self.assertEqual(ofx.OrcinaUndefinedReal(), rg.Min[index])\n"
        "d = numpy.all(rg.Max != OrcinaUndefinedReal())\n"
    )
    result, changes, detections = _migrateSource(source, tmp_path)
    assert result == source
    assert changes == []
    assert [(d.kind, d.line) for d in detections] == [("RangeGraph", line) for line in (4, 5, 6, 7, 8)]


def test_unrelated_comparisons_are_not_flagged(tmp_path):
    # Interval.Lower and friends share the curve names, so a comparison
    # is flagged only when the other side is the undefined value.
    source = (
        "import OrcFxAPI\n"
        "\n"
        "a = interval.Lower == 0.0\n"
        "b = x == OrcFxAPI.OrcinaUndefinedReal()\n"
        "c = rg.Upper is None\n"
        "d = rg.Upper < OrcFxAPI.OrcinaUndefinedReal()\n"
        "self.assertEqual(interval.Lower, 0.0)\n"
        "self.assertEqual(x, OrcFxAPI.OrcinaUndefinedReal())\n"
    )
    _, _, detections = _migrateSource(source, tmp_path)
    assert detections == []


def test_change_records_carry_location_and_kind(tmp_path):
    source = "import OrcFxAPI\n\nstatus = OrcFxAPI.stOK\n"
    _, changes, _ = _migrateSource(source, tmp_path)
    assert len(changes) == 1
    change = changes[0]
    assert change.kind == "enum"
    assert change.line == 3
    assert change.before == "OrcFxAPI.stOK"
    assert change.after == "OrcFxAPI.StatusCode.OK"


def test_shadowed_vars_is_not_flagged(tmp_path):
    # A local binding named vars means the builtin is not being called;
    # the detector must not fire (seen in real code: a local generator
    # named vars wrapping varDetails).
    source = (
        "import OrcFxAPI\n"
        "\n"
        "def f(obj):\n"
        "    def vars(resultType):\n"
        "        return obj.varDetails(resultType)\n"
        "    return list(vars(OrcFxAPI.ResultType.TimeHistory))\n"
    )
    _, _, detections = _migrateSource(source, tmp_path)
    assert detections == []


def test_dunder_dict_is_flagged(tmp_path):
    source = "import OrcFxAPI\n\nfields = spec.__dict__\n"
    result, changes, detections = _migrateSource(source, tmp_path)
    assert result == source
    assert changes == []
    assert [d.kind for d in detections] == ["dict"]
