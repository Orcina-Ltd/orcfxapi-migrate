# orcfxapi-migrate

Command-line tool that migrates OrcFxAPI Python scripts to the current API,
replacing deprecated symbols with their current equivalents.

OrcFxAPI 11.7 modernised the Python interface: module-level integer
constants became enums, free factory functions became classmethods, and a
handful of other spellings changed. Existing scripts keep working, but emit
`OrcFxAPIDeprecationWarning`. This tool mechanically rewrites a codebase to
the new spelling, clearing the bulk of that warning noise in one pass, and
flags the few patterns that need a human.

Rewrites are syntax-tree based (via [LibCST](https://github.com/Instagram/LibCST)),
so comments, formatting and line endings are preserved. Only files that
need changes are touched.

## Usage

With [uv](https://docs.astral.sh/uv/):

```
uvx orcfxapi-migrate <path> [<path> ...]
```

Or with pip:

```
pip install orcfxapi-migrate
orcfxapi-migrate <path> [<path> ...]
```

`<path>` may be a `.py` file or a directory, which is walked recursively.
Pass `--dry-run` first to see what would change without modifying anything:

```
orcfxapi-migrate --dry-run C:\my\scripts
```

The tool prints every rewrite it makes (file, line, before → after) and
ends with a list of any sites that need manual review. **Run it on code
that is under version control** (or otherwise backed up) so you can review
the diff.

**Migrated scripts require OrcFxAPI 11.7 or later.** The deprecated
spellings still work in 11.7 (with warnings); the current spellings do
not exist in earlier versions. Delay migrating any script that must
still run against older OrcFxAPI installations.

## What is rewritten

| Pattern in your code | Rewritten to |
|---|---|
| `OrcFxAPI.stOK`, `OrcFxAPI.otLine`, ... (legacy int constants) | `OrcFxAPI.StatusCode.OK`, `OrcFxAPI.ObjectType.Line`, ... |
| `OrcFxAPI.oeVessel(...)` and the other `oe*` factories | `OrcFxAPI.ObjectExtra.Vessel(...)` etc. |
| `OrcFxAPI.arEntireLine(...)` and the other `ar*` factories | `OrcFxAPI.ArclengthRange.EntireLine(...)` etc. |
| `OrcFxAPI.SpecifiedPeriod(a, b)` | `OrcFxAPI.Period.Specified(a, b)` |
| `OrcFxAPI.RayleighStatistics*(...)` / `LikelihoodStatistics*(...)` | `OrcFxAPI.ExtremeStatistics*.Rayleigh(...)` / `.Likelihood(...)` |
| `OrcFxAPI.MoveObject*Specification(...)` | `OrcFxAPI.MoveObjectSpecification.From*(...)` |
| `OrcFxAPI.oeEndA` / `oeEndB` / `oeTouchdown` | `OrcFxAPI.ObjectExtra.LineEndA()` etc. (call form) |
| `<expr>.asObject()` | `<expr>` |
| `obj.ObjectHandle = other.handle` (and the other `*Handle` fields) | `obj.Object = other` |

`import OrcFxAPI` and `import OrcFxAPI as <alias>` are both handled; the
alias is preserved in the rewritten output. The canonical name
`OrcFxAPI` is rewritten even in files with no import at all, so that
engine-hosted scripts (external functions, user-defined results,
post-calculation actions), which receive the module from OrcaFlex
without importing it, are migrated too.

## What is flagged for manual review

These sites get a per-line warning at the end of the run, but no rewrite is
attempted:

- `vars(<expr>)` — no longer enumerates the fields of OrcFxAPI dataclass
  instances; if `<expr>` is one, switch to `dataclasses.fields(...)`.
- `for lower, upper in <expr>.ToleranceIntervals():` — the method now
  yields `Interval` objects rather than 2-tuples; use `.Lower` / `.Upper`.
- `<expr>.Upper == OrcFxAPI.OrcinaUndefinedReal()`, and the same for the
  other range graph curves (`Min`, `Max`, `Mean`, `StdDev`, `Lower`),
  with `!=`, with an index, or as the arguments of a call such as
  `assertEqual` or `numpy.isclose` — a curve that does not apply to the variable is
  now `None` rather than an array of `OrcinaUndefinedReal()`, so the
  comparison silently changes its answer; test the curve with `is None`.
- `from OrcFxAPI import <legacyName>` — once a legacy name is imported
  bare, it cannot be safely distinguished from an unrelated local without
  scope analysis. Rewrite those call sites by hand, or switch the file to
  `import OrcFxAPI` and rerun.
- `SolveEquation` and `SolveEquationParameters` — removed in 11.7, with no
  replacement in OrcFxAPI; use a standard solver such as
  `scipy.optimize.newton` or `scipy.optimize.brentq`.

## Development

Repository layout:

- `src/orcfxapi_migrate/engine.py` — file walking and the
  newline-preserving rewrite cycle, shared by all migration steps.
- `src/orcfxapi_migrate/migrations/v11_7/` — the 11.7 migration step:
  `transformer.py` (the rewrite rules) and `tables.py` (the frozen rename
  tables — generated, do not edit).
- `scripts/generate_tables.py` — regenerates `tables.py` from the
  deprecation metadata in `OrcFxAPI.py`. Run it against an OrcaFlex
  working copy or installed OrcFxAPI package and commit the result
  whenever that metadata changes.
- `tests/` — pytest suite; the fixture pairs under `tests/fixtures/`
  (`*_before.py` / `*_after.py`) lock in each rewrite kind.

Migrations are structured as sequential per-version steps
(`migrations/__init__.py` holds the ordered registry), so a codebase
written against any past OrcFxAPI version is brought fully up to date in
one run. If a future OrcFxAPI version needs its own migration, it is added
as a sibling step; each step must be idempotent (a no-op on code already
in its target spelling).

To run the tests:

```
pip install -e .[dev]
pytest
```

## Releasing

Tag a release (`vX.Y.Z`, matching `__version__` in
`src/orcfxapi_migrate/__init__.py`) and push the tag; GitHub Actions
builds the distribution and publishes it to PyPI via trusted publishing.
The tool is versioned independently of OrcFxAPI.

## Licence

[MIT](LICENSE).
