"""Whether a block offers a top face something can stand on.

Lint's own copy of the rule `api/interior.py` places furniture by (DP18), kept here rather than
imported because step 5 claims `src/baumeister/api/` and a lint that reached into its privates
would break on the day that step lands. `tests/test_lint_support.py` asserts the two agree for
every name in the shape-facts table, so the copy cannot drift in silence (DP33).

The one difference is temperament. `api/interior.py` answers during a build, where an unknown
block is the author's mistake and raising names the line that made it. Lint answers about a build
that already exists, where a block the pinned drop has never heard of is a thing to report and
never a reason to refuse: anything unreadable is simply not something to stand on.
"""

from __future__ import annotations

from typing import Final

from baumeister.block import BlockState
from baumeister.errors import BaumeisterError
from baumeister.finalize.facts import ShapeFacts
from baumeister.grid import AIR
from baumeister.registry import Registry, ShapeFamily

HALF: Final = "half"
SLAB_TYPE: Final = "type"

ALWAYS: Final[frozenset[str]] = frozenset()
"""A family that offers the face in every state it has, because no property gates it."""

STANDS_BELOW: Final[dict[ShapeFamily, frozenset[str]]] = {
    ShapeFamily.SLAB: frozenset({"top", "double"}),
    ShapeFamily.STAIRS: frozenset({"top"}),
    ShapeFamily.FENCE: ALWAYS,
    ShapeFamily.WALL: ALWAYS,
}
"""Hand-set for P3: which families offer a top face to stand on, and which of their states (DP18).

The same table `api/interior.py` names `STANDS_BELOW`, and the test that ties them is what keeps
the two spellings one rule.
"""

CENTRE_SUFFIXES: Final = ("_fence_gate",)
"""The same name rule `api/interior.py` names `CENTRE_SUFFIXES`: blocks whose post is their own
centre column and whose family cannot say so. A gate offers its top face and not its underside,
which is all the question this module answers reaches."""


def stands_on(state: BlockState, registry: Registry, facts: ShapeFacts) -> bool:
    """Whether this block offers a top face something can stand on (DP18, DP33).

    A full block, a top or double slab, stairs at `half=top`, a fence, a wall or a fence gate.
    Air, a name the drop does not carry and a state the facts table cannot key on are all "no"
    rather than an error, because lint reports and never refuses.
    """
    if state.name == AIR.name or not registry.has(state.name):
        return False
    try:
        complete = registry.complete(state)
        if facts.of(complete).full_block:
            return True
    except BaumeisterError:
        return False
    if _bare(complete.name).endswith(CENTRE_SUFFIXES):
        return True
    family = registry.family(complete.name)
    wanted = STANDS_BELOW.get(family)
    if wanted is None:
        return False
    if not wanted:
        return True
    key = HALF if family is ShapeFamily.STAIRS else SLAB_TYPE
    return complete.get(key) in wanted


def _bare(name: str) -> str:
    return name.rpartition(":")[2]
