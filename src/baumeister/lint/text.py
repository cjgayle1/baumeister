"""The report as a person reads it on a terminal.

One block for the nine, one for the carve share and one for the raw share. A check that found
nothing says "clean" rather than "0", because a column of zeroes is a column a reader skims past
and the whole point of lint is that the one line that is not clean is the line they stop at. The
carve block sits before the raw block, because the product skill tells the author the raw share
is the last line of `lint`.

Kept apart from `sidecar.py` for `query/answers.py`'s reason: the text a person reads and the
JSON a loop reads are two renderings of one value, and neither is a parse of the other.
"""

from __future__ import annotations

from typing import Final

from baumeister.grid import Cell
from baumeister.lint.report import CarveShare, Check, Finding, LintReport, RawShare

CLEAN: Final = "clean"
NAME_WIDTH: Final = 20
COUNT_WIDTH: Final = 12
INDENT: Final = "  "

NOT_MEASURED: Final = (
    "raw: not measured, because this run holds no events file; the nine above still ran"
)
CARVE_NOT_MEASURED: Final = "carve: not measured, because this run holds no events file"
HISTOGRAM: Final = 6
"""How many block names the raw line names before it stops. `lint.json` carries all of them."""


def lint_text(report: LintReport, *, shares: bool = True) -> str:
    """The whole report, headline first, ready for stdout.

    `shares=False` leaves out the carve and raw blocks, "not measured" lines included: the model
    judge reads the nine and never who wrote a build (P5 step 4).
    """
    lines = [_headline(report)]
    for check in report.checks:
        lines += _check(check, report.origin)
    if shares:
        lines += _carve(report.carve, report.origin)
        lines += _raw(report.raw, report.origin)
    return "\n".join(lines)


def summary(report: LintReport) -> str:
    """The one line `build` prints to stderr, which is all an agent needs to decide to look."""
    checks = sum(1 for check in report.checks if not check.clean)
    found = (
        f"{_amount(report.findings, 'findings')} across {_amount(checks, 'checks')}, "
        f"{report.clean} clean"
    )
    return f"lint: {found}{_raw_summary(report.raw)}{_carve_summary(report.carve)}"


def _headline(report: LintReport) -> str:
    found = sum(1 for check in report.checks if not check.clean)
    return f"lint: {found} of {len(report.checks)} checks with findings, {report.clean} clean"


def _check(check: Check, origin: Cell) -> list[str]:
    name = str(check.name).ljust(NAME_WIDTH)
    if check.clean:
        return [f"{INDENT}{name}{CLEAN}"]
    amount = _amount(check.count, check.unit).ljust(COUNT_WIDTH)
    head = f"{INDENT}{name}{amount}"
    if not check.first:
        return [head]
    lines = [f"{head}{_where(check.first[0], origin)}"]
    pad = " " * len(head)
    lines += [f"{pad}{_where(finding, origin)}" for finding in check.first[1:]]
    return lines


def _carve(share: CarveShare | None, origin: Cell) -> list[str]:
    if share is None:
        return [CARVE_NOT_MEASURED]
    cut = f"; {share.cut} more cut by the cutters" if share.cut else ""
    lines = [
        f"carve: {share.carved} of {share.cells} cells ({share.share:.1%}) emptied after they "
        f"were filled{cut}"
    ]
    if share.by_verb:
        named = ", ".join(f"{name} {count}" for name, count in share.by_verb[:HISTOGRAM])
        rest = len(share.by_verb) - HISTOGRAM
        lines.append(f"{INDENT}{named}" + (f", and {rest} more" if rest > 0 else ""))
    lines += [f"{INDENT}{_where(finding, origin)}" for finding in share.first]
    return lines


def _raw(share: RawShare | None, origin: Cell) -> list[str]:
    if share is None:
        return [NOT_MEASURED]
    ceiling = f"{share.ceiling:.0%}"
    verdict = f"over the {ceiling} ceiling" if share.over else f"under the {ceiling} ceiling"
    lines = [f"raw: {share.raw} of {share.cells} cells ({share.share:.1%}), {verdict}"]
    if share.stray:
        lines.append(f"{INDENT}{share.stray} cells the events file does not account for")
    if share.by_block:
        named = ", ".join(f"{name} {count}" for name, count in share.by_block[:HISTOGRAM])
        rest = len(share.by_block) - HISTOGRAM
        lines.append(f"{INDENT}{named}" + (f", and {rest} more" if rest > 0 else ""))
    lines += [f"{INDENT}{_where(finding, origin)}" for finding in share.first]
    return lines


def _carve_summary(share: CarveShare | None) -> str:
    if share is None:
        return "; carve not measured"
    return f"; carve {share.share:.1%} of {share.cells} cells"


def _raw_summary(share: RawShare | None) -> str:
    if share is None:
        return "; raw not measured"
    return f"; raw {share.share:.1%} of {share.cells} cells (ceiling {share.ceiling:.0%})"


def _where(finding: Finding, origin: Cell) -> str:
    """Blueprint first and build last, always both, so the last parenthesised group on a line
    is always the build-space cell `query block` takes."""
    cell = finding.cell
    blueprint = f"({cell.x + origin.x}, {cell.y + origin.y}, {cell.z + origin.z})"
    return f"blueprint {blueprint}  build ({cell.x}, {cell.y}, {cell.z})  {finding.detail}"


def _amount(count: int, unit: str) -> str:
    return f"{count} {unit if count != 1 else unit[:-1]}"
