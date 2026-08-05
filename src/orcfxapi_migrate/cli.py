"""Command-line entry point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional

from orcfxapi_migrate import __version__
from orcfxapi_migrate.engine import Change, Detection, migrateFile, walkPaths
from orcfxapi_migrate.migrations import MIGRATIONS


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="orcfxapi-migrate",
        description=(
            "Migrate OrcFxAPI Python scripts to the current API, replacing "
            "deprecated symbols with their current equivalents."
        ),
    )
    parser.add_argument(
        "paths",
        nargs="+",
        type=Path,
        help="Files or directories to migrate. Directories are walked recursively for *.py.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report what would change without modifying any files.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    args = parser.parse_args(argv)

    files = walkPaths(args.paths)
    if not files:
        print("No Python files found.", file=sys.stderr)
        return 1

    allChanges: list[Change] = []
    allDetections: list[Detection] = []
    for f in files:
        changes, detections = migrateFile(f, MIGRATIONS, args.dry_run)
        allChanges.extend(changes)
        allDetections.extend(detections)

    _printSummary(allChanges, allDetections, dryRun=args.dry_run)
    return 0


def _printSummary(
    changes: list[Change],
    detections: list[Detection],
    dryRun: bool,
) -> None:
    verb = "Would change" if dryRun else "Changed"
    print()
    if changes:
        print(f"{verb} {len(changes)} site(s):")
        byKind: dict[str, int] = {}
        for c in changes:
            byKind[c.kind] = byKind.get(c.kind, 0) + 1
            print(f"  {c.file}:{c.line}  [{c.kind}]  {c.before}  ->  {c.after}")
        print()
        print("By kind:")
        for kind, count in sorted(byKind.items()):
            print(f"  {kind:12} {count}")
    else:
        print(f"No autofix changes {'would be' if dryRun else 'were'} made.")

    if detections:
        print()
        print(f"{len(detections)} site(s) need manual review:")
        for d in detections:
            print(f"  {d.file}:{d.line}  [{d.kind}]  {d.message}")
