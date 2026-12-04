"""How much of a build was hacked open after it was built, and which cuts are the vocabulary's own.

D6 puts a second number beside the raw share, because the raw share cannot see the workaround its
own gate report names: `box` is a registered primitive, so a one-cell `box(..., "air")` through a
plinth is attributed, the cell's first label stands, and the raw share reads zero while a hole is
standing in the front of the build. The carve share counts the distinct cells a blueprint emptied
back to air after an earlier event filled them, when the emptying came from a raw verb, `box` or
any other general writer, and reports the verb that carved and where.

The rule is an exemption list, not a list of counted verbs: a carve counts unless the label on its
air event names a function whose documented job is to empty cells. That is why `box`, every other
massing primitive, `replace`, `scatter`, the raw verbs and a helper an author registers inside a
blueprint all count: the author's own registered helper is the next workaround after `box`, and a
list of counted verbs would miss it.

The cutters, each named for the opening it exists to cut:

`doorway` cuts a hole clean through a wall. `stairwell` cuts the well in the floor above its
flight. `hearth` cuts the firebox cavity. `chimney` cuts the flue and the firebox. `dormer` cuts
the hole in the main roof the dormer is. `wall_relief` cuts the recess of a sunk panel; it is not
an opening, but its carve is the vocabulary doing its documented job, and counting it would put a
correct use of the API in the number that exists to find workarounds.

`door`, `framed_opening` and the window family are absent because they never empty a cell: they
put a door or glazing where the wall was, so a carve is never attributed to them at all.

The unit is the distinct cell, attributed to its first counted carve, and a cell carved and then
refilled still counts, because the refill is usually the thing the vocabulary lacked. A cell a
cutter emptied and nothing carved is counted in `cut`, seen and not counted, so a reader can tell
"nothing was carved" from "the carves were all legitimate". Lint does not import
`baumeister.api`; `CUTTERS` is a set of names, kept honest by a test against the catalog.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Final

from baumeister.events import PlacementEvent
from baumeister.grid import AIR, Cell
from baumeister.lint.columns import reading_order
from baumeister.lint.report import LOCATIONS, CarveShare, Finding

CUTTERS: Final[frozenset[str]] = frozenset(
    {"doorway", "stairwell", "hearth", "chimney", "dormer", "wall_relief"}
)
RAW_VERB: Final = "raw"


def carve_share(
    events: Sequence[PlacementEvent],
    *,
    locations: int = LOCATIONS,
) -> CarveShare:
    """The share of the cells the events leave placed that a general writer emptied after a fill.

    Walks the events once in order, so the attribution is the first counted carve at a cell and
    never the last, and rebases the frame onto build space through the minimum corner of what the
    events leave occupied, the same origin `raw.py` walks in, so a carve and a raw cell at one
    place print one coordinate. Never raises, for any sequence, including an empty one.
    """
    held: set[Cell] = set()
    cut: set[Cell] = set()
    carved: dict[Cell, str] = {}
    for event in events:
        cell = Cell(event.x, event.y, event.z)
        if event.state.name == AIR.name:
            if cell not in held:
                continue
            held.remove(cell)
            if event.label in CUTTERS:
                cut.add(cell)
            elif cell not in carved:
                carved[cell] = RAW_VERB if event.label is None else event.label
        else:
            held.add(cell)
    uncut = cut - carved.keys()
    histogram = tuple(sorted(Counter(carved.values()).items(), key=lambda row: (-row[1], row[0])))
    if not held:
        return CarveShare(cells=0, carved=len(carved), cut=len(uncut), by_verb=histogram, first=())
    origin = Cell(
        min(cell.x for cell in held),
        min(cell.y for cell in held),
        min(cell.z for cell in held),
    )
    findings = sorted(
        (
            Finding(
                cell=Cell(cell.x - origin.x, cell.y - origin.y, cell.z - origin.z),
                detail=verb,
            )
            for cell, verb in carved.items()
        ),
        key=lambda finding: reading_order(finding.cell),
    )
    return CarveShare(
        cells=len(held),
        carved=len(carved),
        cut=len(uncut),
        by_verb=histogram,
        first=tuple(findings) if locations <= 0 else tuple(findings[:locations]),
    )
