"""The one entry point: every judgement over one finalized grid.

The frame is measured once here and handed to every check, so the nine cannot drift apart by a
constant offset. The checks run in `CheckName` order and all nine always run, which is what makes
two `lint.json` files comparable.

`baumeister lint` and `build` both call this, over the same inputs, so the number a person reads
on the command line and the number the sidecar carries are one computation and not two.
"""

from __future__ import annotations

from collections.abc import Sequence

from baumeister.events import PlacementEvent
from baumeister.finalize.facts import ShapeFacts, default_facts
from baumeister.grid import Cell, Grid
from baumeister.lint.carve import carve_share
from baumeister.lint.checks import (
    flat_walls,
    floating_blocks,
    floor_gaps,
    nothing,
    off_palette_blocks,
    opening_groups,
    roof_coverage,
    sealed_rooms,
    unlit_rooms,
    unreachable_levels,
    unsupported_doors,
)
from baumeister.lint.raw import RAW_CEILING, raw_share
from baumeister.lint.report import LOCATIONS, CarveShare, LintReport, RawShare
from baumeister.palette import PaletteTiers, default_tiers
from baumeister.registry import Registry, default_registry
from baumeister.rooms import RoomReport, derive_rooms


def lint_build(
    grid: Grid,
    *,
    events: Sequence[PlacementEvent] | None = None,
    rooms: RoomReport | None = None,
    registry: Registry | None = None,
    tiers: PaletteTiers | None = None,
    facts: ShapeFacts | None = None,
    locations: int = LOCATIONS,
    ceiling: float = RAW_CEILING,
    origin: Cell | None = None,
) -> LintReport:
    """Every judgement over a finalized grid, and the raw share when events are given (D9, D17).

    `rooms` defaults to `derive_rooms(grid)`; a caller that already has the report passes it so the
    flood fill is not run twice. `locations` caps how many findings each check keeps and 0 keeps
    every one, which is what `baumeister lint --limit 0` prints. Returns a report with every check
    at zero for an empty grid and for a build with no enclosed air. Raises nothing, for any grid.

    `origin` is the blueprint coordinate of build-space (0, 0, 0), which the report renders every
    location in beside build space. It defaults to the grid's minimum corner, which is right for
    `build`, whose grid is still in the blueprint's frame. A grid read back out of a run sits at
    (0, 0, 0), so `lint --run` must pass the schematic's Offset or the two frames print equal.
    """
    table = registry if registry is not None else default_registry()
    listed = tiers if tiers is not None else default_tiers()
    shapes = facts if facts is not None else default_facts()
    frame = grid.bounds()
    corner = origin if origin is not None else frame.min if frame is not None else Cell(0, 0, 0)
    if frame is None:
        return LintReport(
            checks=nothing(),
            raw=_raw(events, grid, ceiling, locations),
            carve=_carve(events, locations),
            origin=corner,
        )
    report = rooms if rooms is not None else derive_rooms(grid, table, listed)
    openings = opening_groups(grid, frame, report, table)
    return LintReport(
        checks=(
            floating_blocks(grid, frame, limit=locations),
            floor_gaps(openings, limit=locations),
            unsupported_doors(grid, frame, report, table, shapes, limit=locations),
            unreachable_levels(report, openings, limit=locations),
            unlit_rooms(report, limit=locations),
            sealed_rooms(report, openings, limit=locations),
            off_palette_blocks(grid, frame, listed, limit=locations),
            roof_coverage(grid, frame, report, limit=locations),
            flat_walls(grid, frame, report, table, limit=locations),
        ),
        raw=_raw(events, grid, ceiling, locations),
        carve=_carve(events, locations),
        origin=corner,
    )


def _raw(
    events: Sequence[PlacementEvent] | None, grid: Grid, ceiling: float, locations: int
) -> RawShare | None:
    """None and not zero when nobody handed lint any events: the share was not measured, which
    is a different thing from a build with nothing placed by hand."""
    if events is None:
        return None
    return raw_share(events, grid, ceiling=ceiling, locations=locations)


def _carve(events: Sequence[PlacementEvent] | None, locations: int) -> CarveShare | None:
    """The raw share's twin: None when there are no events, measured when there are."""
    if events is None:
        return None
    return carve_share(events, locations=locations)
