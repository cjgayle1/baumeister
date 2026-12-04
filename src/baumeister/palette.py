"""The palette tiers, loaded.

A disciplined vocabulary is most of what separates a builder's work from a random pile of
materials. The tier file names an architectural core the agent reaches for by default and an
extended decor tier it can opt into; everything else in the drop is off by default. Lint and the
skill's palette step are the callers.

A `PaletteTiers` is valid by construction: every name in it is a block in the pinned drop, no name
is listed twice, and a wall-mounted block sits in the same tier as its standing counterpart. A
drop bump that renames a listed block fails here, on load.

The file also carries the render annotation: the listed names the pinned drop gives no drawable
block model, which a render draws as a magenta placeholder cube. It is a hand-written claim about
the drop, validated here the same way a tier is, and proved in the render lane.
"""

import tomllib
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Final, cast

from baumeister.block import BlockState, MalformedState
from baumeister.errors import BaumeisterError
from baumeister.registry import Registry, ShapeFamily, UnknownBlock, default_registry

TIERS_SCHEMA: Final = 2
PACKAGE: Final = "baumeister"
TIERS_PATH: Final = ("data", "palettes", "tiers.toml")
TOP_LEVEL: Final = frozenset({"schema", "core", "decor", "render"})
RENDER: Final = "render"
UNRENDERED: Final = "unrendered"

NAMESPACE_SEPARATOR: Final = ":"
WALL_INFIX: Final = "_wall_"
WALL_PREFIX: Final = "wall_"

LIGHT_GROUP: Final = "light"
"""The group both listed tiers name their light-emitting blocks in."""


class PaletteTiersInvalid(BaumeisterError):
    """The palette tier file is missing, malformed, or names something the pinned drop lacks."""


class Tier(StrEnum):
    CORE = "core"
    DECOR = "decor"
    OFF = "off"


LISTED: Final = (Tier.CORE, Tier.DECOR)


@dataclass(frozen=True)
class PaletteTiers:
    groups: Mapping[Tier, Mapping[str, tuple[str, ...]]]
    """CORE and DECOR only, group name to namespaced block names, in file order."""

    unrendered: frozenset[str]
    """Namespaced names the pinned drop gives no drawable block model, so a render draws a magenta
    placeholder cube where they sit. Hand-annotated, proved against the renderer by the coverage
    sheet's render-marked test."""

    def names(self, tier: Tier) -> frozenset[str]:
        """Every namespaced name in a tier. Raises ValueError for Tier.OFF, which is unbounded."""
        if tier is Tier.OFF:
            raise ValueError("the off tier is everything not listed and has no finite name set")
        return frozenset(name for group in self.groups[tier].values() for name in group)

    def lights(self) -> frozenset[str]:
        """Every listed block that emits light, core and decor together (D17).

        The tier file's own answer to "is this a light", which is the only answer there is: no
        registry table and no shape-facts bit carries luminance. Empty groups are legal, so a
        tier that lists no light contributes none rather than raising.
        """
        return frozenset(name for tier in LISTED for name in self.groups[tier].get(LIGHT_GROUP, ()))

    def tier(self, name: str) -> Tier:
        """CORE, DECOR, or OFF for anything not listed. Bare or namespaced. Does not consult
        the registry: an unknown block is OFF here and an error at `Registry.entry`."""
        namespaced = BlockState(name=name).name
        for tier, table in self.groups.items():
            if any(namespaced in names for names in table.values()):
                return tier
        return Tier.OFF

    def draws(self, name: str) -> bool:
        """Whether a render shows this block at all. Bare or namespaced, like `tier`."""
        return BlockState(name=name).name not in self.unrendered


def load_tiers(registry: Registry, *, path: Path | None = None) -> PaletteTiers:
    """Reads and validates the shipped tier file, or a file at an explicit path.

    The path argument exists so a test can point the loader at a broken file; the shipped
    callers all take the file that ships in the wheel.
    """
    label = str(path) if path is not None else "/".join(TIERS_PATH)
    payload = _object(_parsed(_read(path, label), label), "the file", label)
    _check_keys(payload, label)
    if type(payload["schema"]) is not int or payload["schema"] != TIERS_SCHEMA:
        raise PaletteTiersInvalid(
            f"{label}: schema is {payload['schema']!r}, but this build of baumeister reads "
            f"schema {TIERS_SCHEMA}"
        )
    groups = {tier: _groups(payload[tier.value], tier, registry, label) for tier in LISTED}
    places = _places(groups, label)
    _check_wall_pairs(places, registry, label)
    unrendered = _unrendered(payload[RENDER], places, registry, label)
    return PaletteTiers(groups=groups, unrendered=unrendered)


@cache
def default_tiers() -> PaletteTiers:
    return load_tiers(default_registry())


def _read(path: Path | None, label: str) -> str:
    try:
        if path is not None:
            return path.read_text(encoding="utf-8")
        return resources.files(PACKAGE).joinpath(*TIERS_PATH).read_text("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise PaletteTiersInvalid(f"{label}: the tier file cannot be read ({error})") from error


def _parsed(raw: str, label: str) -> object:
    try:
        return tomllib.loads(raw)
    except tomllib.TOMLDecodeError as error:
        raise PaletteTiersInvalid(
            f"{label}: the tier file is not readable TOML ({error})"
        ) from error


def _check_keys(payload: Mapping[str, object], label: str) -> None:
    missing = sorted(TOP_LEVEL - payload.keys())
    unexpected = sorted(payload.keys() - TOP_LEVEL)
    if missing or unexpected:
        problems = [f"missing {', '.join(missing)}"] if missing else []
        problems += [f"unexpected {', '.join(unexpected)}"] if unexpected else []
        raise PaletteTiersInvalid(
            f"{label}: top-level keys must be exactly {', '.join(sorted(TOP_LEVEL))}; "
            f"{'; '.join(problems)}"
        )


def _groups(
    payload: object, tier: Tier, registry: Registry, label: str
) -> dict[str, tuple[str, ...]]:
    table = _object(payload, f"the {tier} tier", label)
    groups: dict[str, tuple[str, ...]] = {}
    for group, entries in table.items():
        if not isinstance(entries, list):
            raise PaletteTiersInvalid(
                f"{label}: {tier}.{group} is {entries!r}, where a list of block names belongs"
            )
        groups[group] = tuple(
            _name(entry, tier, group, registry, label) for entry in cast(list[object], entries)
        )
    return groups


def _name(entry: object, tier: Tier | str, group: str, registry: Registry, label: str) -> str:
    if not isinstance(entry, str):
        raise PaletteTiersInvalid(
            f"{label}: {tier}.{group} lists {entry!r}, where a block name string belongs"
        )
    try:
        state = BlockState.parse(entry)
    except MalformedState as error:
        raise PaletteTiersInvalid(
            f"{label}: {tier}.{group} lists {entry!r}, which does not parse ({error}); "
            f"tiers list block names, not states"
        ) from error
    if state.properties:
        raise PaletteTiersInvalid(
            f"{label}: {tier}.{group} lists {entry!r}; tiers list block names, not states"
        )
    try:
        registry.entry(state.name)
    except UnknownBlock as error:
        raise PaletteTiersInvalid(f"{label}: {tier}.{group} lists {entry}; {error}") from error
    return state.name


def _unrendered(
    payload: object, places: Mapping[str, Tier], registry: Registry, label: str
) -> frozenset[str]:
    table = _object(payload, f"the {RENDER} table", label)
    unexpected = sorted(table.keys() - {UNRENDERED})
    if UNRENDERED not in table or unexpected:
        raise PaletteTiersInvalid(
            f"{label}: [{RENDER}] holds exactly the key {UNRENDERED}, a list of the block names "
            f"the drop gives no drawable model; found {', '.join(sorted(table)) or 'nothing'}"
        )
    entries = table[UNRENDERED]
    if not isinstance(entries, list):
        raise PaletteTiersInvalid(
            f"{label}: {RENDER}.{UNRENDERED} is {entries!r}, where a list of block names belongs"
        )
    seen: list[str] = []
    for entry in cast(list[object], entries):
        name = _name(entry, RENDER, UNRENDERED, registry, label)
        if name in seen:
            raise PaletteTiersInvalid(f"{label}: {RENDER}.{UNRENDERED} lists {name} twice")
        if name not in places:
            raise PaletteTiersInvalid(
                f"{label}: {RENDER}.{UNRENDERED} lists {name}, which is in no tier; annotate only "
                f"names listed in core or decor, because the annotation is what the building "
                f"reference says about a name an author can reach for"
            )
        seen.append(name)
    return frozenset(seen)


def _places(groups: Mapping[Tier, Mapping[str, tuple[str, ...]]], label: str) -> dict[str, Tier]:
    seen: dict[str, str] = {}
    places: dict[str, Tier] = {}
    for tier, group, name in _listed(groups):
        where = f"{tier}.{group}"
        if name in seen:
            raise PaletteTiersInvalid(
                f"{label}: {name} is listed twice, in {seen[name]} and {where}"
            )
        seen[name] = where
        places[name] = tier
    return places


def _listed(
    groups: Mapping[Tier, Mapping[str, tuple[str, ...]]],
) -> Iterator[tuple[Tier, str, str]]:
    for tier, table in groups.items():
        for group, names in table.items():
            for name in names:
                yield tier, group, name


def _check_wall_pairs(places: Mapping[str, Tier], registry: Registry, label: str) -> None:
    for wall, standing in _wall_pairs(registry):
        if wall not in places and standing not in places:
            continue
        if places.get(wall) is places.get(standing):
            continue
        raise PaletteTiersInvalid(
            f"{label}: the wall-mounted {wall} is in {_where(places, wall)} but its standing "
            f"counterpart {standing} is in {_where(places, standing)}; list both in the same tier"
        )


def _wall_pairs(registry: Registry) -> tuple[tuple[str, str], ...]:
    pairs: list[tuple[str, str]] = []
    for name, entry in registry.entries.items():
        namespace, _, bare = name.rpartition(NAMESPACE_SEPARATOR)
        if WALL_PREFIX not in bare or entry.family is ShapeFamily.WALL:
            continue
        standing = f"{namespace}{NAMESPACE_SEPARATOR}" + bare.replace(WALL_INFIX, "_").replace(
            WALL_PREFIX, ""
        )
        if registry.has(standing):
            pairs.append((name, standing))
    return tuple(pairs)


def _where(places: Mapping[str, Tier], name: str) -> str:
    tier = places.get(name)
    return "nowhere" if tier is None else str(tier)


def _object(payload: object, what: str, label: str) -> dict[str, object]:
    if not isinstance(payload, dict):
        raise PaletteTiersInvalid(f"{label}: {what} is {payload!r}, where a table belongs")
    return cast(dict[str, object], payload)
