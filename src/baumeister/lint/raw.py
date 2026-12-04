"""How much of a build the author placed by hand, and why it is the first event that counts.

D3 allows the raw verbs and counts them: the share of placed cells that came from `b.set_block`
or `b.fill` rather than from a primitive or a technique is the gate's signal for which part of the
vocabulary is missing. The ledger settled the ceiling at five percent of placed **cells**, not of
calls (A1), because one raw fill over a chimney would otherwise read as one blemish.

The reduction is over the event log and it attributes every cell to the **first** event that
placed something there, never the last (A2, DP35). `replace` and `scatter` are themselves
registered primitives, so their rewrite of a cell stamps `"replace"` or `"scatter"` on it
(`api/postprocess.py:131`). Under a last-event reading a blueprint could raw-fill a wall and then
`replace` it with the block it already holds, and the fill would launder itself into looking
API-native. Under a first-event reading it cannot, and `tests/test_lint_raw.py` proves it.

First **non-air**, because an air write is a removal and not a placement. Without that clause a
blueprint that raw-clears terrain and then builds with primitives reads as entirely raw; with it, a
cell cleared to air and never written again drops out of both the numerator and the denominator,
which is the honest answer for a cell that is not in the build.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Final

from baumeister.events import PlacementEvent
from baumeister.grid import AIR, Cell, Grid
from baumeister.lint.columns import reading_order
from baumeister.lint.report import LOCATIONS, Finding, RawShare

RAW_CEILING: Final = 0.05
"""Five percent of placed cells, the D3 ceiling the gate at step 13 reads (A1).

A share of cells and never of calls: one raw fill over a chimney must not read as one blemish.
Lint reports the share against this number and never fails on it (D9).
"""


def raw_share(
    events: Sequence[PlacementEvent],
    grid: Grid,
    *,
    ceiling: float = RAW_CEILING,
    locations: int = LOCATIONS,
) -> RawShare:
    """The share of `grid`'s placed cells whose first non-air placement was raw (D3, A2, DP35).

    Walks the events once in order, keeps the first non-air label per cell, tracks occupancy so a
    cell cleared and never rewritten drops out, and rebases the surviving frame onto build space.
    The finalizer places no new cells, so the events' frame is the grid's frame; a cell the events
    cannot account for is counted as stray and never raised on.
    """
    labels = _first_labels(events)
    frame = grid.bounds()
    if frame is None or not labels:
        return RawShare(
            cells=0,
            raw=0,
            stray=len(grid),
            by_block=(),
            first=(),
            ceiling=ceiling,
        )
    origin = _origin(labels)
    cells = 0
    stray = 0
    blocks: Counter[str] = Counter()
    findings: list[Finding] = []
    for cell, state in grid.blocks():
        here = Cell(
            cell.x - frame.min.x + origin.x,
            cell.y - frame.min.y + origin.y,
            cell.z - frame.min.z + origin.z,
        )
        if here not in labels:
            stray += 1
            continue
        cells += 1
        if labels[here] is not None:
            continue
        blocks[state.name] += 1
        findings.append(
            Finding(
                cell=Cell(cell.x - frame.min.x, cell.y - frame.min.y, cell.z - frame.min.z),
                detail=state.name,
            )
        )
    ordered = sorted(findings, key=lambda finding: reading_order(finding.cell))
    return RawShare(
        cells=cells,
        raw=len(findings),
        stray=stray,
        by_block=tuple(sorted(blocks.items(), key=lambda row: (-row[1], row[0]))),
        first=tuple(ordered) if locations <= 0 else tuple(ordered[:locations]),
        ceiling=ceiling,
    )


def _first_labels(events: Sequence[PlacementEvent]) -> dict[Cell, str | None]:
    """The label of the first non-air write at every cell the events leave occupied.

    A write of air forgets the cell, so the next non-air write at it is a first placement again.
    That is what keeps a raw clear of terrain from making everything built afterwards read raw.
    """
    labels: dict[Cell, str | None] = {}
    for event in events:
        cell = Cell(event.x, event.y, event.z)
        if event.state.name == AIR.name:
            labels.pop(cell, None)
            continue
        if cell not in labels:
            labels[cell] = event.label
    return labels


def _origin(labels: dict[Cell, str | None]) -> Cell:
    """The minimum corner of what the events left placed: the blueprint's own frame."""
    return Cell(
        min(cell.x for cell in labels),
        min(cell.y for cell in labels),
        min(cell.z for cell in labels),
    )
