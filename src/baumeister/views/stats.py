"""What a build is made of: one count per material.

Counted by block name with properties dropped, which is what makes this a material histogram
rather than a state histogram. A person asking what a house is made of wants to read "112 oak
planks", not four counts of oak stairs split by which way each one faces, and `views.json` and
`query stats` both print the same number for the same reason (D12).

The order is total: descending by count, then ascending by name. Two machines counting one build
therefore write the same bytes, which is what lets a sidecar be diffed.

`orientations` counts the same build the other way, by shown state, and is the only channel in
which a block facing the wrong way announces itself at build level: the material histogram cannot
express it, and a plan is one course, so a flight of stairs that climbs puts its odd step on no
course a level plan draws. It is printed by `query stats` and is deliberately not in `views.json`,
which stays exactly the histogram D12 specifies.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from typing import Final

from baumeister.grid import Grid
from baumeister.views.orientation import shown_state

TOP_MATERIALS: Final = 10
"""D12's "top ten materials"."""


def materials(grid: Grid) -> Mapping[str, int]:
    """How many cells each block name covers, properties dropped, in the total order above."""
    counts = Counter(state.name for _, state in grid.blocks())
    return dict(sorted(counts.items(), key=_by_count_then_name))


def top_materials(
    counts: Mapping[str, int], limit: int = TOP_MATERIALS
) -> tuple[tuple[str, int], ...]:
    """The first `limit` pairs of `materials`, or all of them when there are fewer.

    Sorted again rather than trusted: a caller can hand this a mapping it built itself, and a
    top ten that depended on insertion order would be a different list for the same build.
    """
    return tuple(sorted(counts.items(), key=_by_count_then_name)[:limit])


def orientations(grid: Grid) -> Mapping[str, Mapping[str, int]]:
    """For every block name that points more than one way, how many cells point each way.

    Block names in `materials` order, so the tally reads in the same order as the histogram above
    it. States within a name descending by count then ascending by state, so the majority comes
    first and the odd one out is last: "5 south, 1 north" is the shape a reader is hunting. A name
    with one shown state is left out; it tells the reader nothing and would double the table.
    """
    tally: dict[str, Counter[str]] = {}
    for _, state in grid.blocks():
        tally.setdefault(state.name, Counter())[shown_state(state)] += 1
    pointed = {name: states for name, states in tally.items() if len(states) > 1}
    ordered = sorted(
        ((name, sum(states.values())) for name, states in pointed.items()), key=_by_count_then_name
    )
    return {name: _ranked(pointed[name]) for name, _ in ordered}


def _ranked(states: Counter[str]) -> dict[str, int]:
    return dict(sorted(states.items(), key=_by_count_then_name))


def _by_count_then_name(pair: tuple[str, int]) -> tuple[int, str]:
    name, count = pair
    return (-count, name)
