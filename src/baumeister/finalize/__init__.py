"""The state finalizer (D7, ADR-012): the pass between the grid a blueprint wrote and the build a
delivery consumes, recomputing the connection states, wall posts, stair shapes and door hinges
the game would compute.

This is the import surface. Nothing outside the package reaches into its modules.
"""

from baumeister.finalize.errors import (
    DoorHalfMissing,
    FinalizeDidNotSettle,
    FinalizeError,
    ShapeFactsInvalid,
)
from baumeister.finalize.facts import Kind, ShapeFacts, StateFacts, default_facts, load_facts
from baumeister.finalize.finalizer import finalize
from baumeister.finalize.sides import Side

__all__ = [
    "DoorHalfMissing",
    "FinalizeDidNotSettle",
    "FinalizeError",
    "Kind",
    "ShapeFacts",
    "ShapeFactsInvalid",
    "Side",
    "StateFacts",
    "default_facts",
    "finalize",
    "load_facts",
]
