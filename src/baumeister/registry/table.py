"""The committed block table, loaded.

A value over one JSON file: no network, no JVM, no Docker, no asset cache. `scripts/gen_registry.py`
put the file there; nothing at runtime ever regenerates it (ADR-023).

The method the rest of P1 calls is `state`. It turns loose text into a state the schematic writer
can emit: parsed, namespaced, checked against the drop, and filled out from the block's default.
Complete is an invariant of anything that came through here, which is what makes the step 6 paste
comparison meaningful, because the game always hands back a complete state.
"""

import difflib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Final, cast

from baumeister.block import BlockState
from baumeister.drop import DATA_VERSION, DROP
from baumeister.registry.errors import (
    BadPropertyValue,
    RegistryTableInvalid,
    UnknownBlock,
    UnknownProperty,
)
from baumeister.registry.families import ShapeFamily

TABLE_SCHEMA: Final = 1
PACKAGE: Final = "baumeister"
TABLE_DIR: Final = ("data", "registry")
GENERATOR: Final = "uv run scripts/gen_registry.py"

SUGGESTIONS: Final = 3


@dataclass(frozen=True)
class BlockEntry:
    name: str
    properties: Mapping[str, tuple[str, ...]]
    default: BlockState
    family: ShapeFamily


@dataclass(frozen=True)
class Registry:
    drop: str
    data_version: int
    entries: Mapping[str, BlockEntry]

    def names(self) -> frozenset[str]:
        return frozenset(self.entries)

    def has(self, name: str) -> bool:
        return _namespaced(name) in self.entries

    def entry(self, name: str) -> BlockEntry:
        namespaced = _namespaced(name)
        found = self.entries.get(namespaced)
        if found is None:
            raise UnknownBlock(
                f"{namespaced} is not a block in {self.drop}{self._suggestion(namespaced)}"
            )
        return found

    def default(self, name: str) -> BlockState:
        return self.entry(name).default

    def family(self, name: str) -> ShapeFamily:
        return self.entry(name).family

    def validate(self, state: BlockState) -> None:
        entry = self.entry(state.name)
        for key, value in state.properties:
            allowed = entry.properties.get(key)
            if allowed is None:
                raise UnknownProperty(
                    f"{entry.name} has no property {key}; it carries "
                    f"{_listed(sorted(entry.properties))}"
                )
            if value not in allowed:
                raise BadPropertyValue(
                    f"{entry.name} does not accept {key}={value}; "
                    f"{key} is one of {_listed(allowed)}"
                )

    def complete(self, state: BlockState) -> BlockState:
        self.validate(state)
        filled = self.entry(state.name).default.as_dict()
        filled.update(state.as_dict())
        return BlockState(name=state.name, properties=tuple(filled.items()))

    def state(self, text: str) -> BlockState:
        return self.complete(BlockState.parse(text))

    def _suggestion(self, name: str) -> str:
        close = difflib.get_close_matches(name, self.entries, n=SUGGESTIONS)
        if not close:
            return f"; the table holds {len(self.entries)} blocks for this drop"
        return f"; did you mean {_listed(close)}?"


def load_registry(drop: str = DROP, *, path: Path | None = None) -> Registry:
    """Reads the committed table for a drop, or a table at an explicit path.

    The path argument exists so a test can point the loader at a broken header; the shipped
    callers all take the table that ships in the wheel.
    """
    label = str(path) if path is not None else f"{'/'.join(TABLE_DIR)}/{drop}.json"
    raw = _read(drop, path, label)
    payload = _object(_parsed(raw, label), label)
    _check_header(payload, drop, label)
    return Registry(
        drop=drop,
        data_version=DATA_VERSION,
        entries=_entries(_object(payload.get("blocks"), label), label),
    )


@cache
def default_registry() -> Registry:
    return load_registry()


def _read(drop: str, path: Path | None, label: str) -> str:
    try:
        if path is not None:
            return path.read_text(encoding="utf-8")
        return resources.files(PACKAGE).joinpath(*TABLE_DIR, f"{drop}.json").read_text("utf-8")
    except OSError as error:
        raise RegistryTableInvalid(
            f"the block table {label} cannot be read ({error}); regenerate it with: {GENERATOR}"
        ) from error


def _parsed(raw: str, label: str) -> object:
    try:
        return json.loads(raw)
    except ValueError as error:
        raise RegistryTableInvalid(
            f"the block table {label} is not readable JSON ({error}); "
            f"it is generated, not hand-edited: {GENERATOR}"
        ) from error


def _check_header(payload: Mapping[str, object], drop: str, label: str) -> None:
    _expect(payload.get("schema"), TABLE_SCHEMA, "schema", label)
    _expect(payload.get("drop"), drop, "drop", label)
    _expect(payload.get("data_version"), DATA_VERSION, "data_version", label)


def _expect(found: object, wanted: object, field: str, label: str) -> None:
    if found != wanted:
        raise RegistryTableInvalid(
            f"the block table {label} carries {field} {found!r}, but this build of baumeister "
            f"pins {field} {wanted!r}; regenerate the table for the pinned drop: {GENERATOR}"
        )


def _entries(blocks: Mapping[str, object], label: str) -> dict[str, BlockEntry]:
    entries: dict[str, BlockEntry] = {}
    for name in blocks:
        row = _object(blocks[name], label)
        properties = {
            key: tuple(_strings(values, name, label))
            for key, values in _object(row.get("properties"), label).items()
        }
        default = {
            key: _string(value, name, label)
            for key, value in _object(row.get("default"), label).items()
        }
        entries[name] = BlockEntry(
            name=name,
            properties=properties,
            default=BlockState(name=name, properties=tuple(default.items())),
            family=_family(row.get("family"), name, label),
        )
    return entries


def _object(payload: object, label: str) -> dict[str, object]:
    if not isinstance(payload, dict):
        raise RegistryTableInvalid(
            f"the block table {label} is not shaped like a block table; regenerate it: {GENERATOR}"
        )
    return cast(dict[str, object], payload)


def _strings(payload: object, name: str, label: str) -> list[str]:
    if not isinstance(payload, list):
        raise RegistryTableInvalid(f"{name} in {label} declares values that are not a list")
    return [_string(value, name, label) for value in cast(list[object], payload)]


def _string(payload: object, name: str, label: str) -> str:
    if not isinstance(payload, str):
        raise RegistryTableInvalid(f"{name} in {label} carries {payload!r} where a string belongs")
    return payload


def _family(payload: object, name: str, label: str) -> ShapeFamily:
    try:
        return ShapeFamily(payload)
    except ValueError as error:
        raise RegistryTableInvalid(
            f"{name} in {label} names the family {payload!r}, which is not one of "
            f"{_listed([str(family) for family in ShapeFamily])}"
        ) from error


def _namespaced(name: str) -> str:
    return BlockState(name=name).name


def _listed(values: Iterable[str]) -> str:
    return ", ".join(values)
