"""One block state, as a value.

`BlockState` is what every later step passes around instead of a string: the grid holds it, the
event log formats it, the schematic writer keys its palette on it. It knows nothing about the
registry, so holding a state costs nothing and a state the pinned drop has never heard of can
still be read back and reported as a mismatch (D5).

Namespacing and property order are invariants of the value, not courtesies of the parser, so
`BlockState("oak_fence")` and `BlockState.parse("minecraft:oak_fence")` are the same value.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baumeister.errors import BaumeisterError

NAMESPACE: Final = "minecraft"

OPEN: Final = "["
CLOSE: Final = "]"
SEPARATOR: Final = ","
ASSIGN: Final = "="


class MalformedState(BaumeisterError):
    """A block state string does not parse."""


@dataclass(frozen=True)
class BlockState:
    """One block and the properties written on it, namespaced and sorted by construction.

    Every block string a call is given parses to one of these, so you rarely build one by hand;
    `BlockState.parse("oak_stairs[facing=east]")` is there when you want the value rather than
    the string, and `str()` turns it back.
    """

    name: str
    properties: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", _namespaced(self.name))
        object.__setattr__(self, "properties", tuple(sorted(self.properties, key=_by_key)))

    @classmethod
    def parse(cls, text: str) -> BlockState:
        """Turns `oak_stairs[facing=east]` into a value.

        Syntax only: whether the block exists and whether it carries that property is checked
        later, by the verb that writes it, on the line that wrote it.
        """
        raw = text.strip()
        open_at = raw.find(OPEN)
        if open_at < 0:
            if CLOSE in raw:
                raise MalformedState(_problem(text, f"a {CLOSE} with no {OPEN}"))
            return cls(name=_name_of(text, raw))
        if not raw.endswith(CLOSE):
            raise MalformedState(_problem(text, f"a property list not closed with {CLOSE}"))
        body = raw[open_at + 1 : -1]
        if OPEN in body or CLOSE in body:
            raise MalformedState(_problem(text, f"a nested {OPEN} or {CLOSE}"))
        return cls(name=_name_of(text, raw[:open_at]), properties=_properties_of(text, body))

    def __str__(self) -> str:
        if not self.properties:
            return self.name
        pairs = SEPARATOR.join(f"{key}{ASSIGN}{value}" for key, value in self.properties)
        return f"{self.name}{OPEN}{pairs}{CLOSE}"

    def get(self, name: str) -> str | None:
        """The value written for that property, or None when it is not written here."""
        for key, value in self.properties:
            if key == name:
                return value
        return None

    def with_properties(self, **properties: str) -> BlockState:
        """The same block with those properties written over whatever was there."""
        merged = self.as_dict()
        merged.update(properties)
        return BlockState(name=self.name, properties=tuple(merged.items()))

    def as_dict(self) -> dict[str, str]:
        """The properties as a plain dictionary."""
        return dict(self.properties)


def _by_key(pair: tuple[str, str]) -> str:
    return pair[0]


def _namespaced(name: str) -> str:
    return name if ":" in name else f"{NAMESPACE}:{name}"


def _name_of(text: str, name: str) -> str:
    if not name:
        raise MalformedState(_problem(text, "an empty block name"))
    if any(character.isspace() for character in name):
        raise MalformedState(_problem(text, "whitespace in the block name"))
    if ":" not in name:
        return name
    namespace, _, path = name.partition(":")
    if not namespace or not path or ":" in path:
        raise MalformedState(_problem(text, f"{name!r}, which is not a namespace:path name"))
    return name


def _properties_of(text: str, body: str) -> tuple[tuple[str, str], ...]:
    if not body:
        raise MalformedState(_problem(text, "an empty property list"))
    pairs: list[tuple[str, str]] = []
    seen: set[str] = set()
    for chunk in body.split(SEPARATOR):
        if any(character.isspace() for character in chunk):
            raise MalformedState(_problem(text, f"whitespace in the property {chunk!r}"))
        key, assigned, value = chunk.partition(ASSIGN)
        if not assigned or not key or not value or ASSIGN in value:
            raise MalformedState(_problem(text, f"{chunk!r}, which is not name{ASSIGN}value"))
        if key in seen:
            raise MalformedState(_problem(text, f"the property {key!r} twice"))
        seen.add(key)
        pairs.append((key, value))
    return tuple(pairs)


def _problem(text: str, found: str) -> str:
    return (
        f"{text!r} is not a block state: it has {found}. "
        f"Expected a name like oak_stairs or minecraft:oak_stairs[facing=east,half=bottom]"
    )
