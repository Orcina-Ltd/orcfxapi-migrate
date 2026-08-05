"""Machinery shared by every migration step: file walking, the
newline-preserving read/rewrite cycle, and the result records."""

from __future__ import annotations

import codecs
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

import libcst as cst
from libcst import metadata


@dataclass
class Change:
    """One autofix rewrite applied (or, in a dry run, proposed)."""

    file: Path
    line: int
    kind: str
    before: str
    after: str


@dataclass
class Detection:
    """One site that needs manual review; no rewrite is attempted."""

    file: Path
    line: int
    kind: str
    message: str


@dataclass(frozen=True)
class MigrationStep:
    """A single per-version migration.

    `version` is the OrcFxAPI version whose spelling the step rewrites
    *to*. `buildTransformer` constructs a fresh LibCST transformer for
    one file; the transformer must expose `changes` and `detections`
    list attributes, and must be idempotent (a no-op on source that is
    already in the step's target spelling).
    """

    version: str
    buildTransformer: Callable[[Path], cst.CSTTransformer]


def walkPaths(paths: Sequence[Path]) -> list[Path]:
    """Expands the command-line path arguments to the list of .py files."""
    files: list[Path] = []
    for p in paths:
        if p.is_file() and p.suffix == ".py":
            files.append(p)
        elif p.is_dir():
            files.extend(sorted(p.rglob("*.py")))
    return files


def migrateFile(
    path: Path,
    steps: Sequence[MigrationStep],
    dryRun: bool,
) -> tuple[list[Change], list[Detection]]:
    """Runs every migration step over one file, oldest step first.

    Returns the combined (changes, detections). The file is rewritten
    only if at least one step changed it and dryRun is false.
    """
    # Binary I/O so newlines are not normalised on read; LibCST's
    # parse_module infers Module.default_newline from the source string
    # and re-renders with whatever was originally there. Going through
    # read_text would silently translate CRLF -> LF, and we would then
    # emit LF on write even when the input was CRLF. A UTF-8 BOM must
    # also be handled here: LibCST swallows a leading BOM rather than
    # round-tripping it, so it is stripped before parsing and restored
    # on write.
    raw = path.read_bytes()
    bom = raw.startswith(codecs.BOM_UTF8)
    try:
        source = raw.decode("utf-8-sig" if bom else "utf-8")
    except UnicodeDecodeError:
        print(f"{path}: not UTF-8, skipping", file=sys.stderr)
        return [], []

    changes: list[Change] = []
    detections: list[Detection] = []
    for step in steps:
        try:
            tree = cst.parse_module(source)
        except cst.ParserSyntaxError as exc:
            print(f"{path}: parse error, skipping ({exc})", file=sys.stderr)
            return changes, detections
        wrapper = metadata.MetadataWrapper(tree)
        transformer = step.buildTransformer(path)
        newTree = wrapper.visit(transformer)
        changes.extend(transformer.changes)  # type: ignore[attr-defined]
        detections.extend(transformer.detections)  # type: ignore[attr-defined]
        if transformer.changes:  # type: ignore[attr-defined]
            source = newTree.code

    if changes and not dryRun:
        data = source.encode("utf-8")
        if bom:
            data = codecs.BOM_UTF8 + data
        path.write_bytes(data)
    return changes, detections
