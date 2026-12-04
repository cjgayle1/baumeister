"""Where a finished build leaves the engine.

Delivery is an interface (ADR-003). It consumes a Build, the finalized grid plus the ordered
placement events (D4), and a target, and returns what it delivered. SchematicDelivery is the only
implementation in P1: it writes a Sponge v3 file from the grid and never consults the events. Live
mode and the show add implementations beside it rather than a second route out of the build path.

This module is the only route to the schematic writer. A test walks the engine and fails on any
other module that reaches it.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from baumeister.build import Build
from baumeister.schematic.writer import write_schematic


class Delivery(Protocol):
    """Takes a finished build to a target. Returns the target it delivered to."""

    def deliver(self, build: Build, target: Path) -> Path: ...


@dataclass(frozen=True)
class SchematicDelivery:
    """Writes the build's grid to `target` as a Sponge v3 `.schem`, verbatim path, one write."""

    name: str | None = None

    def deliver(self, build: Build, target: Path) -> Path:
        return write_schematic(target, build.grid, name=self.name)
