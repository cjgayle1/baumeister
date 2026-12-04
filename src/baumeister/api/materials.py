"""What a region is built out of: four named roles, each a block or a weighted list.

A `MaterialSet` is the value D7 asks for, and a bare block string is one of them. So
`walls(b, region, "cobblestone")` works on day one and the same call with a weighted three-role
set is the same call with more texture in it. `MaterialSet.of` is the coercion every primitive
runs its material argument through, and an existing set passes straight back.

The set always answers (DP4). A role that was not declared falls back, accent to trim, trim to
secondary, secondary to primary, and primary is required. That is what lets a technique ask a set
for its trim and rely on getting a block rather than a `None`. `declared(role)` is the separate
question a primitive asks when it would rather skip a detail than draw it in the fallback block.

Every `pick` draws exactly one value from the generator, whatever the role holds (DP5). A role
with one block still draws, because otherwise swapping a one-block palette for a weighted one
would reshuffle every later draw in the build and a seed would stop reproducing a grid. The draw
is one `random()` against a cumulative table, never `choice` or `choices`, so the count is
provable.

Weights are kept exactly as written and normalized at pick time (DP6). Storing normalized floats
would make two sets written the same way compare unequal after a float division.

This value parses block-state syntax and never consults the registry, exactly as `BlockState`
does not. A bad block name still fails on the author's line, at the verb that writes it, with the
message `BuildContext._validated` already gives.
"""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Final, cast

from baumeister.api.errors import BadWeight
from baumeister.block import BlockState

EVEN: Final = 1.0


class Role(StrEnum):
    """Which part of a building a block is for: the mass, the relief, the edges, the one detail.

    `primary` is the wall, the deck, the roof skin, whatever the call is mostly made of, and is
    the role every other one falls back to. `secondary` is the second material a call reaches
    for, the solid behind a stair or the mass under a flight. `trim` is the line that finishes a
    shape, the ridge course of a roof. `accent` is the rare one, used sparingly and on purpose.

    A role is a set a call draws from, never a parameter. `gable_roof(ends=)` is a parameter and
    fills the triangular end walls; `trim` is a role and draws the ridge course. Two mechanisms.

    **Declare `trim` as a full block or a slab whenever the primary role is stairs.** An
    undeclared trim falls back to primary, and a ridge drawn from stairs is written with no
    facing, so an odd-span roof made of a bare stair set carries a line of unoriented stairs
    along its top.
    """

    PRIMARY = "primary"
    SECONDARY = "secondary"
    TRIM = "trim"
    ACCENT = "accent"


FALLBACK: Final[Mapping[Role, Role]] = MappingProxyType(
    {Role.SECONDARY: Role.PRIMARY, Role.TRIM: Role.SECONDARY, Role.ACCENT: Role.TRIM}
)
"""Which role answers when a role was not declared (DP4).

PRIMARY is required, and it answers for every role that falls all the way through.
"""

Choice = str | BlockState
Weighted = Choice | Sequence[Choice] | Sequence[tuple[Choice, float]]


@dataclass(frozen=True)
class MaterialSet:
    """What a region is built out of: four named roles, each a block or a weighted list.

    A role is drawn from once per cell written, using the build's seeded generator, so a weighted
    set mottles a wall and the same seed mottles it the same way. Build one with `MaterialSet.of`.
    """

    roles: Mapping[Role, tuple[tuple[BlockState, float], ...]]

    def __post_init__(self) -> None:
        ordered = {role: tuple(self.roles[role]) for role in Role if role in self.roles}
        if Role.PRIMARY not in ordered:
            raise BadWeight(
                "a material set always has a primary role, because it is the block every other "
                "role falls back to; MaterialSet.of takes it first"
            )
        object.__setattr__(self, "roles", MappingProxyType(ordered))

    def __hash__(self) -> int:
        return hash(tuple(self.roles.items()))

    @classmethod
    def of(
        cls,
        primary: Weighted | MaterialSet,
        *,
        secondary: Weighted | None = None,
        trim: Weighted | None = None,
        accent: Weighted | None = None,
    ) -> MaterialSet:
        """A material set from a primary role and any of the other three.

        A bare block string or `BlockState` is one role and one block, which is why a primitive
        accepts one wherever it asks for a set. An existing set with no other role given is
        handed straight back; with one it is widened, and what was given wins.
        """
        given = ((Role.SECONDARY, secondary), (Role.TRIM, trim), (Role.ACCENT, accent))
        named = {role: value for role, value in given if value is not None}
        if isinstance(primary, MaterialSet):
            if not named:
                return primary
            roles = dict(primary.roles)
        else:
            roles = {Role.PRIMARY: _choices(Role.PRIMARY, primary)}
        for role, value in named.items():
            roles[role] = _choices(role, value)
        return cls(roles=roles)

    def declared(self, role: Role) -> bool:
        """True only for a role this set was given, before any fallback."""
        return role in self.roles

    def blocks(self, role: Role = Role.PRIMARY) -> tuple[BlockState, ...]:
        """The blocks that role draws from, in declared order, with no weights and no draw.

        Answers through the fallback chain like `pick`, so a role that was never declared still
        names the blocks it would produce.
        """
        return tuple(state for state, _ in self._answering(role))

    def pick(self, rng: random.Random, role: Role = Role.PRIMARY) -> BlockState:
        """One block for that role, drawn with exactly one value from `rng`.

        A role holding one block still draws, so swapping a plain palette for a weighted one
        leaves every later choice in the build where it was.
        """
        choices = self._answering(role)
        target = rng.random() * sum(weight for _, weight in choices)
        running = 0.0
        for state, weight in choices:
            running += weight
            if target < running:
                return state
        return choices[-1][0]

    def _answering(self, role: Role) -> tuple[tuple[BlockState, float], ...]:
        current = role
        while current not in self.roles:
            current = FALLBACK[current]
        return self.roles[current]


Materials = Weighted | MaterialSet
"""What a primitive accepts wherever a material set is asked for (D7).

A bare block is one role and one block. A weighted list is one role that mottles, which is what
`MaterialSet.of` already accepts for a role, so `floor(b, region, [("grass_block", 8),
("coarse_dirt", 1)])` is the same call as the set it would have to be written out as. The early
cottage wrote exactly that off the reference and only our own type gate objected."""


def _choices(role: Role, value: Weighted) -> tuple[tuple[BlockState, float], ...]:
    listed = [value] if isinstance(value, str | BlockState) else list(value)
    if not listed:
        raise BadWeight(
            f"a material role lists at least one block, and {role} lists none; "
            f"leave the role out to let it fall back instead"
        )
    return tuple(_choice(role, item) for item in listed)


def _choice(role: Role, item: object) -> tuple[BlockState, float]:
    if isinstance(item, str | BlockState):
        return _state(item), EVEN
    if isinstance(item, tuple | list):
        pair = cast("Sequence[object]", item)
        if len(pair) == 2:
            block, weight = pair
            if isinstance(block, str | BlockState) and isinstance(weight, int | float):
                return _state(block), _weight(role, block, weight)
    raise BadWeight(
        f"a material role lists blocks or (block, weight) pairs, and {role} lists {item!r}"
    )


def _weight(role: Role, block: Choice, weight: float) -> float:
    if weight <= 0:
        raise BadWeight(
            f"{_state(block)} is listed in {role} at a weight of {weight}, so it could never be "
            f"drawn; leave the block out instead"
        )
    return float(weight)


def _state(block: Choice) -> BlockState:
    return block if isinstance(block, BlockState) else BlockState.parse(block)
