"""What lint says, stated before how it is found.

Every coordinate here is build space: zero at the build's minimum corner, the same numbers a view
name carries and `query` prints. Each location is also rendered in the blueprint's own frame, by
adding the report's origin at the moment it is written out, never stored or computed with.
Nothing in this module measures anything; it is the shape `checks.py` and `raw.py` fill in, so a
reader can see what a finding is said to be before reading how it is judged. `rooms/report.py`'s
doctrine, applied to judgements instead of rooms.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from baumeister.grid import Cell

LOCATIONS: Final = 10
"""How many locations a check keeps. Enough to find the problem, few enough to read.

Also what `lint.json` carries however many a report holds, so a sidecar stays a sidecar while
`baumeister lint --limit 0` still prints every one (DP36).
"""


class CheckName(StrEnum):
    """The nine, in D17's order. The keys `lint.json` is written with."""

    FLOATING_BLOCKS = "floating_blocks"
    FLOOR_GAPS = "floor_gaps"
    UNSUPPORTED_DOORS = "unsupported_doors"
    UNREACHABLE_LEVELS = "unreachable_levels"
    UNLIT_ROOMS = "unlit_rooms"
    SEALED_ROOMS = "sealed_rooms"
    OFF_PALETTE_BLOCKS = "off_palette_blocks"
    ROOF_COVERAGE = "roof_coverage"
    FLAT_WALLS = "flat_walls"


CHECK_ORDER: Final = tuple(CheckName)


@dataclass(frozen=True)
class Finding:
    """One thing a check found, and where it is."""

    cell: Cell
    """Build space, the numbers a view name carries and `query` prints."""

    detail: str
    """One short phrase a reader can act on: "1 cell", "room 3", "north face, 15 long"."""

    def as_dict(self, origin: Cell) -> dict[str, object]:
        return {
            "x": self.cell.x,
            "y": self.cell.y,
            "z": self.cell.z,
            "blueprint": {
                "x": self.cell.x + origin.x,
                "y": self.cell.y + origin.y,
                "z": self.cell.z + origin.z,
            },
            "detail": self.detail,
        }


@dataclass(frozen=True)
class Check:
    """One of the nine, run. Always present, even at zero."""

    name: CheckName

    count: int
    """What the check counts: cells, rooms, storeys, doors, columns or faces."""

    unit: str
    """The plural noun `count` counts. The unit is the check's own: a floating block is counted
    in cells and a flat wall in faces, and a reader who is told "3" and not "3 what" has to read
    the source to know what to look for."""

    first: tuple[Finding, ...]
    """The findings in reading order, capped by the caller's location limit. Fewer than `count`
    whenever a finding covers more than one cell or the cap bit."""

    @property
    def clean(self) -> bool:
        return self.count == 0

    def as_dict(self, *, limit: int = LOCATIONS, origin: Cell) -> dict[str, object]:
        return {
            "count": self.count,
            "unit": self.unit,
            "first": [finding.as_dict(origin) for finding in self.first[:limit]],
        }


@dataclass(frozen=True)
class RawShare:
    """How much of a build came from the raw escape hatch rather than the vocabulary (D3)."""

    cells: int
    """Placed cells the events accounted for. The denominator."""

    raw: int
    """Of those, the ones whose first non-air placement carried no label (DP35)."""

    stray: int
    """Placed cells the events did not account for. Zero for a run lint wrote itself; non-zero
    means the events file and the schematic came from different builds, and it is reported
    rather than raised on."""

    by_block: tuple[tuple[str, int], ...]
    """What was placed raw, by block name, commonest first. The D3 signal: which primitive or
    technique the author needed and did not have."""

    first: tuple[Finding, ...]
    """Raw cells in reading order, capped by the caller's location limit."""

    ceiling: float

    @property
    def share(self) -> float:
        """The fraction of accounted-for cells that were placed raw. Zero for an empty build,
        because nothing placed by hand is nothing placed by hand."""
        return self.raw / self.cells if self.cells else 0.0

    @property
    def over(self) -> bool:
        return self.share > self.ceiling

    def as_dict(self, *, limit: int = LOCATIONS, origin: Cell) -> dict[str, object]:
        return {
            "cells": self.cells,
            "raw": self.raw,
            "stray": self.stray,
            "share": self.share,
            "ceiling": self.ceiling,
            "over": self.over,
            "by_block": [{"name": name, "count": count} for name, count in self.by_block],
            "first": [finding.as_dict(origin) for finding in self.first[:limit]],
        }


@dataclass(frozen=True)
class CarveShare:
    """How much of a build was emptied back to air by a writer that is not an opening cutter."""

    cells: int
    """Cells the events leave placed. The raw share's denominator, so the two shares read on
    one base."""

    carved: int
    """Of those, the distinct cells emptied after an earlier event filled them, by a verb not in
    the cutters. A carved and refilled cell still counts."""

    cut: int
    """Cells only a cutter emptied: seen, not counted, so "nothing was carved" and "the carves
    were all legitimate" read differently."""

    by_verb: tuple[tuple[str, int], ...]
    """Each counted cell under its first counted carve's verb, commonest first, then by name.
    The D6 signal: which general writer the author reached for instead of the vocabulary."""

    first: tuple[Finding, ...]
    """Counted cells in reading order, capped by the caller's location limit. The detail is the
    verb that carved."""

    @property
    def share(self) -> float:
        """Carved over placed cells. Zero for an empty build, and not clamped: a build that
        carves more than it keeps passes 1.0, and the share gates nothing."""
        return self.carved / self.cells if self.cells else 0.0

    def as_dict(self, *, limit: int = LOCATIONS, origin: Cell) -> dict[str, object]:
        return {
            "cells": self.cells,
            "carved": self.carved,
            "cut": self.cut,
            "share": self.share,
            "by_verb": [{"name": name, "count": count} for name, count in self.by_verb],
            "first": [finding.as_dict(origin) for finding in self.first[:limit]],
        }


@dataclass(frozen=True)
class LintReport:
    """What lint says about one build: the nine, and the two authorship shares when they could
    be measured."""

    checks: tuple[Check, ...]
    """All nine, in CheckName order. Never a subset."""

    raw: RawShare | None
    """None when there are no events to read, which is every `--run` of a run whose events file
    is missing. The nine still ran."""

    origin: Cell
    """The blueprint coordinate of build-space (0, 0, 0). Every location is rendered in the
    blueprint's frame by adding it; nothing measures with it."""

    carve: CarveShare | None = None
    """None when not measured, for the same reason `raw` is. None because a schema 1 file has no
    carve block, and "not measured" has to stay a different thing from a measured zero."""

    @property
    def findings(self) -> int:
        """Every check's count added up. Units differ between checks, so this is a size and not
        a measurement: it says how much there is to look at."""
        return sum(check.count for check in self.checks)

    @property
    def clean(self) -> int:
        """How many of the nine found nothing."""
        return sum(1 for check in self.checks if check.clean)

    def check(self, name: CheckName) -> Check:
        return next(check for check in self.checks if check.name is name)

    def as_dict(self, *, limit: int = LOCATIONS) -> dict[str, object]:
        return {
            "clean": self.clean,
            "findings": self.findings,
            "checks": {
                str(check.name): check.as_dict(limit=limit, origin=self.origin)
                for check in self.checks
            },
            "raw": None if self.raw is None else self.raw.as_dict(limit=limit, origin=self.origin),
            "carve": (
                None if self.carve is None else self.carve.as_dict(limit=limit, origin=self.origin)
            ),
        }
