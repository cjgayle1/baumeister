"""A style, loaded: what a build in one idiom is made of, part by part.

The tier file says which blocks are in the vocabulary at all. A style file says what one kind of
building is made of: a weighted table per building part, the blocks the style never uses, its
proportions, which technique serves which rubric line, and in prose what makes it read as what it
is. The agent reads the file; code loads a `MaterialSet` from it by part, so a blueprint writes
`style.materials(Part.WALL)` instead of inventing a palette, and the tables can be swapped for
derived ones without touching either reader.

A style's parts are building parts, and a `MaterialSet`'s roles are what one call reads. The two
vocabularies share the word "trim" and mean different things by it: the trim part is the timber
that finishes a roof's edges, and the trim role of any part is whatever the call reading that
part says it is. Each part's table carries its own primary, secondary, trim and accent, and the
file's comments say which call reads which.

This loader accepts block states where the tier loader refuses them, and on purpose: a leaf that
decays and a lantern that hangs are states, and a style that cannot say them is wrong. Every
state goes through the registry the same way a written block does, so a bad property fails here
with the registry's own message. Two rules of the vocabulary are load-time invariants because a
file that broke them would build a wrong roof or a bald garden with no error anywhere: a roof
table declares a full-block secondary for the fill behind each stair at pitch 2 and a full block
or a slab as trim for the ridge, since a ridge drawn from a stair set is written with no facing;
and a leaf block is written `persistent=true` or it decays after a paste. Every block a table
names is also checked against the tiers, so "every block named is in the tiers" is a property of
loading and not of a test that can drift.

The reading helpers are copied from `palette.py` rather than shared: the two error classes and
the two labels differ, and a shared helper would carry a parameter for each.
"""

import tomllib
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from functools import cache
from importlib import resources
from pathlib import Path
from types import MappingProxyType
from typing import Final, cast

from baumeister.api.errors import UnknownRegistration
from baumeister.api.materials import MaterialSet, Role, Weighted
from baumeister.api.registration import entry as catalog_entry
from baumeister.block import BlockState, MalformedState
from baumeister.errors import BaumeisterError
from baumeister.palette import PACKAGE, TIERS_PATH, PaletteTiers, Tier, default_tiers
from baumeister.registry import Registry, RegistryError, ShapeFamily, UnknownBlock, default_registry

STYLE_SCHEMA: Final = 1
STYLES_PATH: Final = ("data", "styles")
SUFFIX: Final = ".toml"
DEFAULT_STYLE: Final = "rustic-medieval"
TOP_LEVEL: Final = frozenset(
    {"schema", "name", "parts", "alternates", "proportions", "techniques", "never", "prose"}
)
RUBRIC_LINES: Final = ("massing", "depth", "palette", "roof", "openings", "interior", "ground")
PROSE_KEYS: Final = frozenset(
    {"reads_as", "palette", "roof", "openings", "ground", "weathering", "never"}
)
PROPORTION_KEYS: Final = (
    "storey_courses",
    "window_width",
    "window_height",
    "window_gap",
    "window_margin",
    "overhang",
    "pitch",
)
MIN_STOREY: Final = 4
MAX_OVERHANG: Final = 2
PERSISTENT: Final = "persistent"
DECAYS: Final = "false"
"""The registry default that marks a block the game will remove after a paste."""
FILL: Final = frozenset({ShapeFamily.FULL})
RIDGE: Final = frozenset({ShapeFamily.FULL, ShapeFamily.SLAB})

TIERS_FILE: Final = "/".join(TIERS_PATH)


class StyleInvalid(BaumeisterError):
    """The style file is missing, malformed, or names something the drop or the tiers lack."""


class Part(StrEnum):
    """A building part a style has a table for. Not a role: a role is what one call reads."""

    WALL = "wall"
    ROOF = "roof"
    TRIM = "trim"
    PLINTH = "plinth"
    FLOOR = "floor"
    FRAME = "frame"
    GROUND = "ground"


@dataclass(frozen=True)
class Proportions:
    """The numbers a style states about a building's shape, in cells and courses."""

    storey_courses: int
    """Floor to floor. An upper storey needs the walls run past its deck, a knee wall."""
    window_width: int
    window_height: int
    window_gap: int
    window_margin: int
    overhang: int
    pitch: int
    """1 is 45 degrees; 2 is steep and draws the fill behind each stair from the roof's
    secondary."""


@dataclass(frozen=True)
class Style:
    name: str
    parts: Mapping[Part, MaterialSet]
    alternates: Mapping[Part, Mapping[str, MaterialSet]]
    never: frozenset[str]
    """Namespaced names the style never uses. Advisory: nothing in a finished grid says which
    set drew a cell, so this is for the author and the critic, not for lint."""
    proportions: Proportions
    techniques: Mapping[str, tuple[str, ...]]
    """Rubric line to catalog names, in the order to try them."""
    prose: Mapping[str, str]

    def materials(self, part: Part, *, alternate: str | None = None) -> MaterialSet:
        """The set for that part, or one of its named alternates."""
        if alternate is None:
            return self.parts[part]
        offered = self.alternates.get(part, {})
        found = offered.get(alternate)
        if found is None:
            listed = ", ".join(sorted(offered)) if offered else "none"
            raise StyleInvalid(
                f"the {self.name} style has no {part} alternate called {alternate}; it offers "
                f"{listed}"
            )
        return found

    def blocks(self) -> frozenset[str]:
        """Every namespaced name any part or alternate draws, states dropped."""
        return frozenset(state.name for state, _ in _drawn(self))


def load_style(
    name: str, registry: Registry, tiers: PaletteTiers, *, path: Path | None = None
) -> Style:
    """Reads and validates the shipped style file of that name, or a file at an explicit path.

    The path argument exists so a test can point the loader at a broken file; the shipped
    callers all take the file that ships in the wheel. The file's `name` is its stem either way.
    """
    label = str(path) if path is not None else "/".join((*STYLES_PATH, f"{name}{SUFFIX}"))
    stem = path.stem if path is not None else name
    payload = _object(_parsed(_read(name, path, label), label), "the file", label)
    _check_keys(payload, label)
    if type(payload["schema"]) is not int or payload["schema"] != STYLE_SCHEMA:
        raise StyleInvalid(
            f"{label}: schema is {payload['schema']!r}, but this build of baumeister reads "
            f"schema {STYLE_SCHEMA}"
        )
    if payload["name"] != stem:
        raise StyleInvalid(
            f"{label}: name is {payload['name']!r}, and a style is named by its file, so write "
            f"name = {stem!r}"
        )
    checker = _Checker(registry, tiers, label)
    parts = checker.parts(payload["parts"])
    alternates = checker.alternates(payload["alternates"])
    style = Style(
        name=stem,
        parts=MappingProxyType(parts),
        alternates=MappingProxyType({part: MappingProxyType(v) for part, v in alternates.items()}),
        never=checker.never(payload["never"]),
        proportions=checker.proportions(payload["proportions"]),
        techniques=MappingProxyType(checker.techniques(payload["techniques"])),
        prose=MappingProxyType(checker.prose(payload["prose"])),
    )
    _check_never_disjoint(style, label)
    return style


@cache
def default_style(name: str = DEFAULT_STYLE) -> Style:
    return load_style(name, default_registry(), default_tiers())


class _Checker:
    """The rules, each with a message naming the file, the key and the fix."""

    def __init__(self, registry: Registry, tiers: PaletteTiers, label: str) -> None:
        self.registry = registry
        self.tiers = tiers
        self.label = label

    def parts(self, payload: object) -> dict[Part, MaterialSet]:
        table = _object(payload, "parts", self.label)
        wanted = {part.value for part in Part}
        missing = sorted(wanted - table.keys())
        unexpected = sorted(table.keys() - wanted)
        if missing or unexpected:
            problems = [f"missing {', '.join(missing)}"] if missing else []
            problems += [f"unexpected {', '.join(unexpected)}"] if unexpected else []
            raise StyleInvalid(
                f"{self.label}: parts holds exactly one table per building part, "
                f"{', '.join(part.value for part in Part)}; {'; '.join(problems)}"
            )
        return {part: self.part(table[part.value], part, f"parts.{part}") for part in Part}

    def alternates(self, payload: object) -> dict[Part, dict[str, MaterialSet]]:
        table = _object(payload, "alternates", self.label)
        found: dict[Part, dict[str, MaterialSet]] = {}
        for key, offered in table.items():
            part = self._part_named(key, f"alternates.{key}")
            named = _object(offered, f"alternates.{key}", self.label)
            if not named:
                raise StyleInvalid(
                    f"{self.label}: alternates.{key} is empty; give it a table per alternate, "
                    f"[alternates.{key}.<name>], or leave it out"
                )
            found[part] = {
                alternate: self.part(value, part, f"alternates.{key}.{alternate}")
                for alternate, value in named.items()
            }
        return found

    def part(self, payload: object, part: Part, key: str) -> MaterialSet:
        table = _object(payload, key, self.label)
        wanted = {role.value for role in Role}
        unexpected = sorted(table.keys() - wanted)
        if unexpected:
            raise StyleInvalid(
                f"{self.label}: {key} has {', '.join(unexpected)}, and a part's roles are "
                f"exactly {', '.join(role.value for role in Role)}"
            )
        if Role.PRIMARY.value not in table:
            raise StyleInvalid(
                f"{self.label}: {key} declares no primary, and primary is the role every other "
                f"role falls back to; give {key} a primary block or a table of them"
            )
        roles = {
            role: self.role(table[role.value], f"{key}.{role}") for role in Role if role in table
        }
        materials = MaterialSet.of(
            roles[Role.PRIMARY],
            secondary=roles.get(Role.SECONDARY),
            trim=roles.get(Role.TRIM),
            accent=roles.get(Role.ACCENT),
        )
        if part is Part.ROOF:
            self._roof(materials, key)
        return materials

    def role(self, payload: object, key: str) -> Weighted:
        if isinstance(payload, str):
            return self.state(payload, key)
        table = _object(payload, key, self.label)
        if not table:
            raise StyleInvalid(
                f"{self.label}: {key} is an empty table; a role is one block name or a table "
                f"of name = weight with at least one entry"
            )
        weighted: list[tuple[BlockState, float]] = []
        for name, weight in table.items():
            if type(weight) is not int or weight <= 0:
                raise StyleInvalid(
                    f"{self.label}: {key} weights {name} at {weight!r}; a weight is a positive "
                    f"whole number, and a block that should never be drawn is left out"
                )
            weighted.append((self.state(name, key), weight))
        return weighted

    def state(self, text: str, key: str) -> BlockState:
        try:
            state = BlockState.parse(text)
        except MalformedState as error:
            raise StyleInvalid(
                f"{self.label}: {key} names {text!r}, which does not parse ({error})"
            ) from error
        try:
            found = self.registry.entry(state.name)
            self.registry.validate(state)
        except UnknownBlock as error:
            raise StyleInvalid(f"{self.label}: {key} names {text}; {error}") from error
        except RegistryError as error:
            raise StyleInvalid(
                f"{self.label}: {key} names {text}, which the pinned drop refuses: {error}"
            ) from error
        if self.tiers.tier(state.name) is Tier.OFF:
            raise StyleInvalid(
                f"{self.label}: {key} names {text}, which is in no tier; a style draws only on "
                f"blocks the vocabulary lists, so add it to core or decor in {TIERS_FILE} or "
                f"leave it out"
            )
        if found.default.get(PERSISTENT) == DECAYS and state.get(PERSISTENT) != "true":
            raise StyleInvalid(
                f"{self.label}: {key} names {text}, which the game removes after a paste unless "
                f"it is written persistent; write {_bare(state.name)}[{PERSISTENT}=true]"
            )
        return state

    def never(self, payload: object) -> frozenset[str]:
        if not isinstance(payload, list):
            raise StyleInvalid(
                f"{self.label}: never is {payload!r}, where a list of block names belongs"
            )
        names: list[str] = []
        for item in cast(list[object], payload):
            if not isinstance(item, str):
                raise StyleInvalid(
                    f"{self.label}: never lists {item!r}, where a block name string belongs"
                )
            try:
                state = BlockState.parse(item)
                self.registry.entry(state.name)
            except (MalformedState, UnknownBlock) as error:
                raise StyleInvalid(f"{self.label}: never lists {item}; {error}") from error
            if state.properties:
                raise StyleInvalid(
                    f"{self.label}: never lists {item}; the never-list names blocks, not states"
                )
            names.append(state.name)
        return frozenset(names)

    def proportions(self, payload: object) -> Proportions:
        table = _object(payload, "proportions", self.label)
        missing = sorted(set(PROPORTION_KEYS) - table.keys())
        unexpected = sorted(table.keys() - set(PROPORTION_KEYS))
        if missing or unexpected:
            problems = [f"missing {', '.join(missing)}"] if missing else []
            problems += [f"unexpected {', '.join(unexpected)}"] if unexpected else []
            raise StyleInvalid(
                f"{self.label}: proportions holds exactly {', '.join(PROPORTION_KEYS)}; "
                f"{'; '.join(problems)}"
            )
        numbers: dict[str, int] = {}
        for key in PROPORTION_KEYS:
            value = table[key]
            if type(value) is not int:
                raise StyleInvalid(
                    f"{self.label}: proportions.{key} is {value!r}, where a whole number of "
                    f"cells belongs"
                )
            numbers[key] = value
        self._bounded(numbers, "storey_courses", MIN_STOREY, None, "a room under a deck")
        self._bounded(numbers, "overhang", 0, MAX_OVERHANG, "none up to two")
        self._bounded(numbers, "pitch", 1, None, "1 is 45 degrees and 2 is steep")
        for key in ("window_width", "window_height", "window_gap", "window_margin"):
            self._bounded(numbers, key, 1, None, "counted in cells")
        return Proportions(**numbers)

    def techniques(self, payload: object) -> dict[str, tuple[str, ...]]:
        table = _object(payload, "techniques", self.label)
        unexpected = sorted(table.keys() - set(RUBRIC_LINES))
        if unexpected:
            raise StyleInvalid(
                f"{self.label}: techniques has {', '.join(unexpected)}, and its keys are rubric "
                f"lines: {', '.join(RUBRIC_LINES)}"
            )
        expected = [line for line in RUBRIC_LINES if line in table]
        if list(table) != expected:
            raise StyleInvalid(
                f"{self.label}: techniques lists its rubric lines as {', '.join(table)}; write "
                f"them in the rubric's order, {', '.join(expected)}"
            )
        found: dict[str, tuple[str, ...]] = {}
        for line, names in table.items():
            if not isinstance(names, list) or not names:
                raise StyleInvalid(
                    f"{self.label}: techniques.{line} is {names!r}, where a non-empty list of "
                    f"primitive or technique names belongs"
                )
            found[line] = tuple(
                self._technique(item, f"techniques.{line}") for item in cast(list[object], names)
            )
        return found

    def prose(self, payload: object) -> dict[str, str]:
        table = _object(payload, "prose", self.label)
        missing = sorted(PROSE_KEYS - table.keys())
        unexpected = sorted(table.keys() - PROSE_KEYS)
        if missing or unexpected:
            problems = [f"missing {', '.join(missing)}"] if missing else []
            problems += [f"unexpected {', '.join(unexpected)}"] if unexpected else []
            raise StyleInvalid(
                f"{self.label}: prose holds exactly {', '.join(sorted(PROSE_KEYS))}; "
                f"{'; '.join(problems)}"
            )
        found: dict[str, str] = {}
        for key, text in table.items():
            if not isinstance(text, str) or not text.strip():
                raise StyleInvalid(
                    f"{self.label}: prose.{key} is {text!r}, where a paragraph the author reads "
                    f"belongs; a prose key is never empty"
                )
            found[key] = text.strip()
        return found

    def _roof(self, materials: MaterialSet, key: str) -> None:
        if not materials.declared(Role.SECONDARY):
            raise StyleInvalid(
                f"{self.label}: {key} declares no secondary, and a roof at pitch 2 draws the "
                f"solid course behind each stair from it; declare a full block as secondary"
            )
        self._family(materials, Role.SECONDARY, FILL, key, "the fill behind each stair")
        if not materials.declared(Role.TRIM):
            raise StyleInvalid(
                f"{self.label}: {key} declares no trim, and a ridge drawn from a stair set is "
                f"written with no facing; declare a full block or a slab as trim"
            )
        self._family(materials, Role.TRIM, RIDGE, key, "the ridge line over an odd span")

    def _family(
        self,
        materials: MaterialSet,
        role: Role,
        allowed: frozenset[ShapeFamily],
        key: str,
        what: str,
    ) -> None:
        for state in materials.blocks(role):
            family = self.registry.family(state.name)
            if family not in allowed:
                raise StyleInvalid(
                    f"{self.label}: {key}.{role} names {_bare(state.name)}, a {family} block, "
                    f"and a roof's {role} is {what}, so it is one of "
                    f"{', '.join(sorted(allowed))}"
                )

    def _bounded(
        self, numbers: Mapping[str, int], key: str, low: int, high: int | None, why: str
    ) -> None:
        value = numbers[key]
        if value < low or (high is not None and value > high):
            span = f"at least {low}" if high is None else f"{low} to {high}"
            raise StyleInvalid(
                f"{self.label}: proportions.{key} is {value}, and it runs {span} ({why})"
            )

    def _part_named(self, key: str, where: str) -> Part:
        try:
            return Part(key)
        except ValueError as error:
            raise StyleInvalid(
                f"{self.label}: {where} names no building part; the parts are "
                f"{', '.join(part.value for part in Part)}"
            ) from error

    def _technique(self, item: object, key: str) -> str:
        if not isinstance(item, str):
            raise StyleInvalid(
                f"{self.label}: {key} lists {item!r}, where a primitive or technique name belongs"
            )
        try:
            catalog_entry(item)
        except UnknownRegistration as error:
            raise StyleInvalid(f"{self.label}: {key} lists {item}; {error}") from error
        return item


def _check_never_disjoint(style: Style, label: str) -> None:
    for state, where in _drawn(style):
        if state.name in style.never:
            raise StyleInvalid(
                f"{label}: {where} draws {_bare(state.name)}, which never lists; a style does "
                f"not use what it says it never uses, so drop it from one of the two"
            )


def _drawn(style: Style) -> Iterator[tuple[BlockState, str]]:
    """Every state any part or alternate draws, with the key it is drawn under."""
    for part, materials in style.parts.items():
        yield from _states_of(materials, f"parts.{part}")
    for part, offered in style.alternates.items():
        for alternate, materials in offered.items():
            yield from _states_of(materials, f"alternates.{part}.{alternate}")


def _states_of(materials: MaterialSet, where: str) -> Iterator[tuple[BlockState, str]]:
    for choices in materials.roles.values():
        for state, _ in choices:
            yield state, where


def _read(name: str, path: Path | None, label: str) -> str:
    try:
        if path is not None:
            return path.read_text(encoding="utf-8")
        return resources.files(PACKAGE).joinpath(*STYLES_PATH, f"{name}{SUFFIX}").read_text("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise StyleInvalid(f"{label}: the style file cannot be read ({error})") from error


def _parsed(raw: str, label: str) -> object:
    try:
        return tomllib.loads(raw)
    except tomllib.TOMLDecodeError as error:
        raise StyleInvalid(f"{label}: the style file is not readable TOML ({error})") from error


def _check_keys(payload: Mapping[str, object], label: str) -> None:
    missing = sorted(TOP_LEVEL - payload.keys())
    unexpected = sorted(payload.keys() - TOP_LEVEL)
    if missing or unexpected:
        problems = [f"missing {', '.join(missing)}"] if missing else []
        problems += [f"unexpected {', '.join(unexpected)}"] if unexpected else []
        raise StyleInvalid(
            f"{label}: top-level keys must be exactly {', '.join(sorted(TOP_LEVEL))}; "
            f"{'; '.join(problems)}"
        )


def _object(payload: object, what: str, label: str) -> dict[str, object]:
    if not isinstance(payload, dict):
        raise StyleInvalid(f"{label}: {what} is {payload!r}, where a table belongs")
    return cast(dict[str, object], payload)


def _bare(name: str) -> str:
    return name.rpartition(":")[2]
