"""What a Delivery consumes.

One pair, and deliberately nothing else: the finalized grid, which is the truth for what every
cell holds, and the ordered placement events, which are the truth for the order it got that way
(D4). The schematic writer reads the grid; live mode and the show writer walk the events and look
each cell's final state up in the grid. The writer is reachable only through Delivery (ADR-003).
"""

from __future__ import annotations

from dataclasses import dataclass

from baumeister.events import PlacementEvent
from baumeister.grid import Grid


@dataclass(frozen=True)
class Build:
    """The finalized grid and the log that produced it (D4)."""

    grid: Grid
    events: tuple[PlacementEvent, ...]

    @classmethod
    def of(cls, grid: Grid) -> Build:
        """The build a grid is right now: its cells and the log it has accumulated.

        The events are copied, so a build already handed to a Delivery cannot grow a tail
        under it when the same grid is written to again.
        """
        return cls(grid=grid, events=grid.events)
