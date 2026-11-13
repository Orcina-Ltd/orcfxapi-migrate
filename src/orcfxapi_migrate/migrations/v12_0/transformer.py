"""Rewrites pre-12.0 OrcFxAPI call sites to the 12.0 spelling.

What is rewritten (autofix):
    OrcFxAPI.<legacyConst>           -> OrcFxAPI.<EnumClass>.<Member>
    OrcFxAPI.oe<Xxx>(args)           -> OrcFxAPI.ObjectExtra.<Xxx>(args)
    OrcFxAPI.ar<Xxx>(args)           -> OrcFxAPI.ArclengthRange.<Xxx>(args)
    OrcFxAPI.SpecifiedPeriod(a, b)   -> OrcFxAPI.Period.Specified(a, b)
    OrcFxAPI.Rayleigh*(args)         -> OrcFxAPI.ExtremeStatistics*.Rayleigh(args)
    OrcFxAPI.MoveObject*(args)       -> OrcFxAPI.MoveObjectSpecification.From*(args)
    OrcFxAPI.oeEndA / oeEndB / oeTouchdown
                                     -> OrcFxAPI.ObjectExtra.LineEndX() (call form)
    <expr>.asObject()                -> <expr>
    obj.<X>Handle = other.handle     -> obj.<X> = other     (ViewParameters / MoveObjectPoint)

What is detected only (manual fix):
    vars(<expr>) and <expr>.__dict__   on dataclass instances
    for lower, upper in <expr>.ToleranceIntervals(): ...
    <expr>.<RangeGraphCurve> == OrcinaUndefinedReal()   (or !=, indexed, or as call arguments)
    `from OrcFxAPI import <legacyName>` style imports of any deprecated name
    OrcFxAPI.<removedName>, and imports of it (SolveEquation and its parameters)

`import OrcFxAPI` and `import OrcFxAPI as <alias>` are both handled,
wherever in the file they appear (aliases are collected in a pre-pass, so
a use earlier in the file than the import -- e.g. an import inside a
function -- is still rewritten). The canonical name OrcFxAPI is rewritten
even in files with no import at all, because engine-hosted scripts
(external functions, user-defined results, post-calculation actions)
receive the module from their host environment without importing it.
`from OrcFxAPI import <name>` is flagged but not rewritten -- easier to
hand-edit those because the call sites use the bare name (which we cannot
disambiguate from unrelated locals without scope analysis).
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

import libcst as cst
from libcst import metadata

from orcfxapi_migrate.engine import Change, Detection
from orcfxapi_migrate.migrations.v12_0.tables import ENUM_CONSTS, FUNCTIONS, SINGLETONS

# Handle-field renames on ViewParameters and MoveObjectPoint:
# `obj.<key> = other.handle` rewrites to `obj.<value> = other`. These are
# field renames on specific classes, not module-level deprecations, so
# they are maintained here rather than generated from the module's
# deprecation metadata.
HANDLE_FIELDS: dict[str, str] = {
    "RelativeToObjectHandle": "RelativeToObject",
    "DisturbanceVesselHandle": "DisturbanceVessel",
    "FilterHandle": "Filter",
    "ObjectHandle": "Object",
}

# Names removed outright, with no 12.0 spelling to rewrite to. The module
# no longer carries them, so they cannot be generated from its metadata.
REMOVED: dict[str, str] = {
    "SolveEquation": "use a standard solver such as scipy.optimize.newton or scipy.optimize.brentq",
    "SolveEquationParameters": "pass the equivalent options to the replacement solver",
}

# RangeGraphResult curves, which are None from 12.0 where they do not apply
# to the variable, rather than arrays filled with OrcinaUndefinedReal().
RANGE_GRAPH_CURVES = {"Min", "Max", "Mean", "StdDev", "Upper", "Lower"}


class _ImportCollector(cst.CSTVisitor):
    """Collects every name the OrcFxAPI module is imported as."""

    def __init__(self) -> None:
        super().__init__()
        self.aliases: set[str] = set()

    def visit_Import(self, node: cst.Import) -> Optional[bool]:
        for alias in node.names:
            if isinstance(alias.name, cst.Name) and alias.name.value == "OrcFxAPI":
                if alias.asname is None:
                    self.aliases.add("OrcFxAPI")
                elif isinstance(alias.asname.name, cst.Name):
                    self.aliases.add(alias.asname.name.value)
        return None


class Migrator(cst.CSTTransformer):
    METADATA_DEPENDENCIES = (metadata.PositionProvider, metadata.ScopeProvider)

    def __init__(self, path: Path) -> None:
        super().__init__()
        self.path = path
        self.aliases: set[str] = set()
        self.changes: list[Change] = []
        self.detections: list[Detection] = []

    def _line(self, node: cst.CSTNode) -> int:
        try:
            pos = self.get_metadata(metadata.PositionProvider, node)
            return pos.start.line
        except KeyError:
            return 0

    def _removed(self, node: cst.CSTNode, name: str) -> Detection:
        return Detection(
            file=self.path,
            line=self._line(node),
            kind="removed",
            message=f"`{name}` was removed in 12.0; {REMOVED[name]}",
        )

    def _refersToBuiltin(self, node: cst.Name) -> bool:
        """True when a name resolves to the builtin, not a local binding."""
        try:
            scope = self.get_metadata(metadata.ScopeProvider, node)
        except KeyError:
            return True
        if scope is None:
            return True
        try:
            assignments = scope[node.value]
        except KeyError:
            return True
        return all(
            isinstance(a, metadata.BuiltinAssignment) for a in assignments
        )

    def visit_Module(self, node: cst.Module) -> Optional[bool]:
        # Aliases are collected in a pre-pass so that a use of the
        # module earlier in the file than its import (imports inside
        # functions, say) is still rewritten.
        collector = _ImportCollector()
        node.visit(collector)
        # The canonical name is always treated as the module, import or
        # no import: engine-hosted scripts (external functions,
        # user-defined results, post-calculation actions) receive
        # OrcFxAPI from their host environment without importing it.
        self.aliases = collector.aliases | {"OrcFxAPI"}
        return True

    def visit_ImportFrom(self, node: cst.ImportFrom) -> Optional[bool]:
        if not (isinstance(node.module, cst.Name) and node.module.value == "OrcFxAPI"):
            return None
        if isinstance(node.names, cst.ImportStar):
            self.detections.append(Detection(
                file=self.path,
                line=self._line(node),
                kind="from-import-star",
                message="`from OrcFxAPI import *` not autofixed; switch to `import OrcFxAPI`",
            ))
            return None
        for alias in node.names:
            if not isinstance(alias.name, cst.Name):
                continue
            imported = alias.name.value
            if imported in REMOVED:
                self.detections.append(self._removed(alias, imported))
            elif (imported in SINGLETONS
                    or imported in ENUM_CONSTS
                    or imported in FUNCTIONS):
                self.detections.append(Detection(
                    file=self.path,
                    line=self._line(alias),
                    kind="from-import",
                    message=(
                        f"`from OrcFxAPI import {imported}` not autofixed; "
                        "rewrite the call sites or switch to `import OrcFxAPI`"
                    ),
                ))
        return None

    def leave_Attribute(
        self,
        original: cst.Attribute,
        updated: cst.Attribute,
    ) -> cst.BaseExpression:
        # `<expr>.__dict__` on a dataclass instance no longer enumerates
        # its fields (the new data classes use __slots__). The type of
        # <expr> is unknowable here, so flag rather than rewrite.
        if updated.attr.value == "__dict__":
            self.detections.append(Detection(
                file=self.path,
                line=self._line(original),
                kind="dict",
                message=(
                    "`.__dict__` no longer enumerates dataclass fields; "
                    "switch to `dataclasses.fields(...)` if the object "
                    "is an OrcFxAPI dataclass"
                ),
            ))
            return updated

        if not isinstance(updated.value, cst.Name):
            return updated
        base = updated.value.value
        if base not in self.aliases:
            return updated
        old = updated.attr.value
        if old in REMOVED:
            self.detections.append(self._removed(original, old))
            return updated

        replacement = None
        kind = ""
        if old in SINGLETONS:
            replacement = f"{base}.{SINGLETONS[old]}"
            kind = "singleton"
        elif old in ENUM_CONSTS:
            replacement = f"{base}.{ENUM_CONSTS[old]}"
            kind = "enum"
        elif old in FUNCTIONS:
            replacement = f"{base}.{FUNCTIONS[old]}"
            kind = "factory"
        if replacement is None:
            return updated

        self.changes.append(Change(
            file=self.path,
            line=self._line(original),
            kind=kind,
            before=f"{base}.{old}",
            after=replacement,
        ))
        return cst.parse_expression(replacement)

    def leave_Call(
        self,
        original: cst.Call,
        updated: cst.Call,
    ) -> cst.BaseExpression:
        # `<expr>.asObject()` with no args -> `<expr>`
        if (isinstance(updated.func, cst.Attribute)
                and isinstance(updated.func.attr, cst.Name)
                and updated.func.attr.value == "asObject"
                and not updated.args):
            self.changes.append(Change(
                file=self.path,
                line=self._line(original),
                kind="asObject",
                before=".asObject()",
                after="(removed)",
            ))
            return updated.func.value

        # `vars(<expr>)` cannot be safely autofixed without knowing the
        # type of <expr>. Flag it for human review -- unless `vars` is
        # shadowed by a local binding, in which case the builtin is not
        # being called at all.
        if (isinstance(updated.func, cst.Name)
                and updated.func.value == "vars"
                and len(updated.args) == 1
                and isinstance(original.func, cst.Name)
                and self._refersToBuiltin(original.func)):
            self.detections.append(Detection(
                file=self.path,
                line=self._line(original),
                kind="vars",
                message=(
                    "`vars(...)` no longer enumerates dataclass fields; "
                    "switch to `dataclasses.fields(...)` if the argument "
                    "is an OrcFxAPI dataclass"
                ),
            ))

        # Calls such as assertEqual(OrcinaUndefinedReal(), rg.Upper[i])
        # and numpy.isclose make the same comparison.
        if self._comparesCurveWithUndefined([arg.value for arg in original.args]):
            self.detections.append(self._rangeGraph(original))

        return updated

    def leave_Assign(
        self,
        original: cst.Assign,
        updated: cst.Assign,
    ) -> Union[cst.BaseStatement, cst.BaseSmallStatement, cst.RemovalSentinel]:
        if len(updated.targets) != 1:
            return updated
        target = updated.targets[0].target
        if not (isinstance(target, cst.Attribute) and isinstance(target.attr, cst.Name)):
            return updated
        attrName = target.attr.value
        if attrName not in HANDLE_FIELDS:
            return updated
        rhs = updated.value
        if not (isinstance(rhs, cst.Attribute)
                and isinstance(rhs.attr, cst.Name)
                and rhs.attr.value == "handle"):
            return updated

        newField = HANDLE_FIELDS[attrName]
        newTarget = target.with_changes(attr=cst.Name(newField))
        newRhs = rhs.value
        self.changes.append(Change(
            file=self.path,
            line=self._line(original),
            kind="handle",
            before=f".{attrName} = ....handle",
            after=f".{newField} = ...",
        ))
        return updated.with_changes(
            targets=[updated.targets[0].with_changes(target=newTarget)],
            value=newRhs,
        )

    def _isUndefinedReal(self, node: cst.BaseExpression) -> bool:
        if not isinstance(node, cst.Call):
            return False
        func = node.func
        if isinstance(func, cst.Name):
            return func.value == "OrcinaUndefinedReal"
        return (isinstance(func, cst.Attribute)
                and isinstance(func.value, cst.Name)
                and func.value.value in self.aliases
                and func.attr.value == "OrcinaUndefinedReal")

    @staticmethod
    def _isRangeGraphCurve(node: cst.BaseExpression) -> bool:
        if isinstance(node, cst.Subscript):
            node = node.value
        return isinstance(node, cst.Attribute) and node.attr.value in RANGE_GRAPH_CURVES

    def _comparesCurveWithUndefined(self, operands: list[cst.BaseExpression]) -> bool:
        # Comparing a curve that is now None with the undefined value
        # gives a different answer silently, unlike indexing it, which
        # raises. The type of <expr> is unknowable here, so the undefined
        # value is what marks the comparison as a range graph check.
        return (any(self._isUndefinedReal(node) for node in operands)
                and any(self._isRangeGraphCurve(node) for node in operands))

    def _rangeGraph(self, node: cst.CSTNode) -> Detection:
        return Detection(
            file=self.path,
            line=self._line(node),
            kind="RangeGraph",
            message=(
                "a range graph curve that does not apply to the variable "
                "is now `None`, not an array of `OrcinaUndefinedReal()`; "
                "test it with `is None`"
            ),
        )

    def leave_Comparison(
        self,
        original: cst.Comparison,
        updated: cst.Comparison,
    ) -> cst.BaseExpression:
        operands = [original.left] + [target.comparator for target in original.comparisons]
        for index, target in enumerate(original.comparisons):
            if (isinstance(target.operator, (cst.Equal, cst.NotEqual))
                    and self._comparesCurveWithUndefined(operands[index:index + 2])):
                self.detections.append(self._rangeGraph(original))
                break
        return updated

    def leave_For(
        self,
        original: cst.For,
        updated: cst.For,
    ) -> Union[cst.BaseStatement, cst.RemovalSentinel]:
        # Detect `for lower, upper in <expr>.ToleranceIntervals():`
        iterable = updated.iter
        if (isinstance(iterable, cst.Call)
                and isinstance(iterable.func, cst.Attribute)
                and isinstance(iterable.func.attr, cst.Name)
                and iterable.func.attr.value == "ToleranceIntervals"
                and isinstance(updated.target, cst.Tuple)
                and len(updated.target.elements) == 2):
            self.detections.append(Detection(
                file=self.path,
                line=self._line(original),
                kind="ToleranceIntervals",
                message=(
                    "`ToleranceIntervals()` returns `Interval` objects, "
                    "not 2-tuples; replace tuple unpacking with `.Lower` "
                    "and `.Upper` attribute access"
                ),
            ))
        return updated
