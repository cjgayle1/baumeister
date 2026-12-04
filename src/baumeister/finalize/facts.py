"""The committed shape facts table, loaded (DV6, ADR-023).

What vanilla's connection rules ask of a neighbour and the block table does not say: which faces
are sturdy, whether the collision shape is a full block, whether its underside covers a wall's
post and sides, and which tags and classes a block belongs to. `scripts/gen_registry.py` computes
them inside the pinned server jar; nothing at runtime regenerates them.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Final, cast

from baumeister.block import BlockState
from baumeister.drop import DATA_VERSION, DROP
from baumeister.finalize.errors import ShapeFactsInvalid
from baumeister.finalize.sides import Side

FACTS_SCHEMA: Final = 1
PACKAGE: Final = "baumeister"
FACTS_DIR: Final = ("data", "finalize")
GENERATOR: Final = "uv run scripts/gen_registry.py"
SIDE_ORDER: Final = (Side.NORTH, Side.EAST, Side.SOUTH, Side.WEST)
BITS: Final = (
    "sturdy_north",
    "sturdy_east",
    "sturdy_south",
    "sturdy_west",
    "full_block",
    "covers_post",
    "covers_north",
    "covers_east",
    "covers_south",
    "covers_west",
)
FULL_BLOCK_BIT: Final = 4
COVERS_POST_BIT: Final = 5
COVERS_SIDE_BIT: Final = 6


class Kind(StrEnum):
    CONNECTION_EXCEPTION = "connection_exception"
    FENCE = "fence"
    WOODEN_FENCE = "wooden_fence"
    WALL = "wall"
    WALL_POST_OVERRIDE = "wall_post_override"
    BARS = "bars"
    FENCE_GATE = "fence_gate"
    STAIRS = "stairs"
    DOOR = "door"


@dataclass(frozen=True)
class StateFacts:
    sturdy: frozenset[Side]
    full_block: bool
    covers_post: bool
    covers_side: frozenset[Side]

    @classmethod
    def decode(cls, bits: int) -> "StateFacts":
        return cls(
            sturdy=frozenset(side for i, side in enumerate(SIDE_ORDER) if bits >> i & 1),
            full_block=bool(bits >> FULL_BLOCK_BIT & 1),
            covers_post=bool(bits >> COVERS_POST_BIT & 1),
            covers_side=frozenset(
                side for i, side in enumerate(SIDE_ORDER) if bits >> (COVERS_SIDE_BIT + i) & 1
            ),
        )


@dataclass(frozen=True)
class _Profile:
    keys: tuple[str, ...]
    facts: Mapping[str, StateFacts]


@dataclass(frozen=True)
class _Row:
    profile: _Profile
    kinds: frozenset[Kind]


@dataclass(frozen=True)
class ShapeFacts:
    drop: str
    rows: Mapping[str, _Row]

    def kinds(self, name: str) -> frozenset[Kind]:
        return self._row(name).kinds

    def of(self, state: BlockState) -> StateFacts:
        """The facts of a complete state; a property the profile keys on must be present."""
        profile = self._row(state.name).profile
        values = state.as_dict()
        try:
            key = ",".join(values[name] for name in profile.keys)
            return profile.facts[key]
        except KeyError as error:
            raise ShapeFactsInvalid(
                f"the shape facts for {self.drop} know no {state}; complete the state through "
                f"the registry first, or regenerate the table: {GENERATOR}"
            ) from error

    def names(self) -> frozenset[str]:
        return frozenset(self.rows)

    def _row(self, name: str) -> _Row:
        found = self.rows.get(BlockState(name).name)
        if found is None:
            raise ShapeFactsInvalid(
                f"the shape facts for {self.drop} carry no block {name}; regenerate them for "
                f"the pinned drop: {GENERATOR}"
            )
        return found


def load_facts(drop: str = DROP, *, path: Path | None = None) -> ShapeFacts:
    """Reads the committed facts for a drop, or a table at an explicit path (for tests)."""
    label = str(path) if path is not None else f"{'/'.join(FACTS_DIR)}/{drop}.json"
    payload = _object(_parsed(_read(drop, path, label), label), label)
    _check_header(payload, drop, label)
    profiles = [_profile(entry, label) for entry in _list(payload.get("profiles"), label)]
    rows: dict[str, _Row] = {}
    for name, raw in _object(payload.get("blocks"), label).items():
        row = _object(raw, label)
        index = row.get("profile")
        if not isinstance(index, int) or not 0 <= index < len(profiles):
            raise ShapeFactsInvalid(f"{name} in {label} names no profile; regenerate: {GENERATOR}")
        rows[name] = _Row(profile=profiles[index], kinds=_kinds(row.get("kinds"), name, label))
    return ShapeFacts(drop=drop, rows=rows)


@cache
def default_facts() -> ShapeFacts:
    return load_facts()


def _read(drop: str, path: Path | None, label: str) -> str:
    try:
        if path is not None:
            return path.read_text(encoding="utf-8")
        return resources.files(PACKAGE).joinpath(*FACTS_DIR, f"{drop}.json").read_text("utf-8")
    except OSError as error:
        raise ShapeFactsInvalid(
            f"the shape facts {label} cannot be read ({error}); regenerate them with: {GENERATOR}"
        ) from error


def _parsed(raw: str, label: str) -> object:
    try:
        return json.loads(raw)
    except ValueError as error:
        raise ShapeFactsInvalid(
            f"the shape facts {label} are not readable JSON ({error}); "
            f"they are generated, not hand-edited: {GENERATOR}"
        ) from error


def _check_header(payload: Mapping[str, object], drop: str, label: str) -> None:
    _expect(payload.get("schema"), FACTS_SCHEMA, "schema", label)
    _expect(payload.get("drop"), drop, "drop", label)
    _expect(payload.get("data_version"), DATA_VERSION, "data_version", label)
    _expect(payload.get("bits"), list(BITS), "bits", label)


def _expect(found: object, wanted: object, field: str, label: str) -> None:
    if found != wanted:
        raise ShapeFactsInvalid(
            f"the shape facts {label} carry {field} {found!r}, but this build of baumeister "
            f"pins {field} {wanted!r}; regenerate them for the pinned drop: {GENERATOR}"
        )


def _profile(payload: object, label: str) -> _Profile:
    entry = _object(payload, label)
    keys = tuple(_string(key, label) for key in _list(entry.get("keys"), label))
    facts: dict[str, StateFacts] = {}
    for key, bits in _object(entry.get("facts"), label).items():
        if not isinstance(bits, int):
            raise ShapeFactsInvalid(f"a profile in {label} carries {bits!r} where facts belong")
        facts[key] = StateFacts.decode(bits)
    return _Profile(keys=keys, facts=facts)


def _kinds(payload: object, name: str, label: str) -> frozenset[Kind]:
    try:
        return frozenset(Kind(_string(kind, label)) for kind in _list(payload, label))
    except ValueError as error:
        raise ShapeFactsInvalid(
            f"{name} in {label} names a kind this build does not know ({error}); "
            f"regenerate: {GENERATOR}"
        ) from error


def _object(payload: object, label: str) -> dict[str, object]:
    if not isinstance(payload, dict):
        raise ShapeFactsInvalid(
            f"the shape facts {label} are not shaped like a facts table; regenerate: {GENERATOR}"
        )
    return cast(dict[str, object], payload)


def _list(payload: object, label: str) -> list[object]:
    if not isinstance(payload, list):
        raise ShapeFactsInvalid(
            f"the shape facts {label} are not shaped like a facts table; regenerate: {GENERATOR}"
        )
    return cast(list[object], payload)


def _string(payload: object, label: str) -> str:
    if not isinstance(payload, str):
        raise ShapeFactsInvalid(f"{label} carries {payload!r} where a string belongs")
    return payload
