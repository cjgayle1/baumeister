"""A Sponge v3 file, read back.

This is the instrument the paste gate is built on (ADR-022). Step 6 pastes our file into a
headless server, has WorldEdit copy the region back out, and reads that file with this reader to
compare against the finalized grid, so a reader that only understood files we wrote ourselves
would prove nothing.

It is therefore strict and tolerant in different places. Strict about the structure it needs: a
missing key, a palette with a gap in it, a data array that disagrees with the size fields and a
`Version` that is not 3 are each their own error naming the file and what was found. Tolerant
about the parts of the format a WorldEdit save carries and a building does not use: biomes,
entities, block entities and every `Metadata` field other than `Name` are read past without
comment.

Blocks come back keyed from the file's own minimum corner, never in world coordinates. A region
WorldEdit copied out of a world carries an offset relative to wherever the player was standing,
which is not our offset and is not reconstructible, so the relative frame is the only frame in
which two schematics of the same structure compare exactly. `placed` applies the offset for a
caller who wants to know where a paste lands.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, TypeGuard, cast

from baumeister.block import BlockState, MalformedState
from baumeister.grid import AIR, Cell
from baumeister.schematic.errors import MalformedSchematic
from baumeister.schematic.nbt import ByteArray, load
from baumeister.schematic.spec import (
    ROOT_KEY,
    SCHEMATIC_VERSION,
    Size,
    decode_varints,
    from_nbt_short,
)

ORIGIN: Final = Cell(0, 0, 0)
NO_OFFSET: Final = Cell(0, 0, 0)
AXES: Final = 3

SOURCE: Final = "<bytes>"

REQUIRED: Final = ("DataVersion", "Width", "Height", "Length", "Blocks")


@dataclass(frozen=True)
class Schematic:
    """What a Sponge v3 file says, in the file's own frame."""

    data_version: int
    size: Size
    offset: Cell
    palette: tuple[BlockState, ...]
    blocks: Mapping[Cell, BlockState]
    name: str | None

    def placed(self, origin: Cell = ORIGIN) -> dict[Cell, BlockState]:
        """Where these blocks land when the file is pasted at `origin`.

        The spec's rule: the first block goes to `origin + Offset`. For a file we wrote, a
        paste at the world origin reproduces the grid's own coordinates, which is what makes
        the round trip an equality rather than a comparison up to translation.
        """
        return {
            Cell(
                origin.x + self.offset.x + cell.x,
                origin.y + self.offset.y + cell.y,
                origin.z + self.offset.z + cell.z,
            ): state
            for cell, state in self.blocks.items()
        }


def read_schematic(path: Path) -> Schematic:
    """Reads a `.schem` from disk. Every failure is a MalformedSchematic naming the file."""
    label = str(path)
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise MalformedSchematic(_problem(label, f"nothing readable ({error})")) from error
    return _schematic(raw, label)


def parse_schematic(raw: bytes) -> Schematic:
    """The same, from bytes. What step 6 uses on a file pulled out of the container."""
    return _schematic(raw, SOURCE)


def _schematic(raw: bytes, label: str) -> Schematic:
    root = _root(raw, label)
    schematic = _compound(
        _required(root, ROOT_KEY, label, "a Schematic compound at its root"),
        label,
        "a Schematic compound",
    )
    _check_version(schematic, label)
    for key in REQUIRED:
        _required(schematic, key, label, f"a {key} key")
    size = _size(schematic, label)
    blocks = _compound(schematic["Blocks"], label, "a Blocks compound")
    palette = _palette(blocks, label)
    return Schematic(
        data_version=_integer(schematic["DataVersion"], "DataVersion", label),
        size=size,
        offset=_offset(schematic, label),
        palette=palette,
        blocks=_blocks(blocks, palette, size, label),
        name=_name(schematic),
    )


def _root(raw: bytes, label: str) -> Mapping[str, object]:
    try:
        return _tags(load(raw))
    except MalformedSchematic as error:
        raise MalformedSchematic(_problem(label, str(error))) from error


def _check_version(schematic: Mapping[str, object], label: str) -> None:
    found = _required(schematic, "Version", label, "a Version key")
    version = _integer(found, "Version", label)
    if version != SCHEMATIC_VERSION:
        raise MalformedSchematic(
            _problem(
                label,
                f"Version {version}, and this reader only reads version {SCHEMATIC_VERSION}; "
                f"version 2 moved the fields, so reading it as 3 would misread it silently",
            )
        )


def _size(schematic: Mapping[str, object], label: str) -> Size:
    return Size(
        width=from_nbt_short(_integer(schematic["Width"], "Width", label)),
        height=from_nbt_short(_integer(schematic["Height"], "Height", label)),
        length=from_nbt_short(_integer(schematic["Length"], "Length", label)),
    )


def _offset(schematic: Mapping[str, object], label: str) -> Cell:
    """`Offset` is optional in the spec and defaults to the origin.

    A default the format itself declares is not a guess. A wrong shape is, so a present Offset
    that is not three integers is refused rather than padded.
    """
    found = schematic.get("Offset")
    if found is None:
        return NO_OFFSET
    values = _numbers(found, "Offset", label)
    if len(values) != AXES:
        raise MalformedSchematic(
            _problem(label, f"an Offset of {len(values)} values where it holds x, y and z")
        )
    return Cell(values[0], values[1], values[2])


def _palette(blocks: Mapping[str, object], label: str) -> tuple[BlockState, ...]:
    entries = _compound(
        _required(blocks, "Palette", label, "a Blocks.Palette compound"),
        label,
        "a Blocks.Palette compound",
    )
    by_index: dict[int, BlockState] = {}
    for key, value in entries.items():
        index = _integer(value, f"the palette entry for {key!r}", label)
        by_index[index] = _state(key, label)
    if len(by_index) != len(entries):
        raise MalformedSchematic(
            _problem(
                label,
                f"a palette of {len(entries)} keys sharing {len(by_index)} indices, where "
                f"every key has an index of its own",
            )
        )
    for index in range(len(by_index)):
        if index not in by_index:
            raise MalformedSchematic(
                _problem(
                    label,
                    f"a palette of {len(by_index)} entries with no index {index}; the indices "
                    f"run 0 to {len(by_index) - 1} with no gap",
                )
            )
    return tuple(by_index[index] for index in range(len(by_index)))


def _blocks(
    blocks: Mapping[str, object],
    palette: tuple[BlockState, ...],
    size: Size,
    label: str,
) -> dict[Cell, BlockState]:
    data = _required(blocks, "Data", label, "a Blocks.Data array")
    raw = _data_bytes(data, label)
    try:
        indices = decode_varints(raw, size.volume)
    except MalformedSchematic as error:
        raise MalformedSchematic(_problem(label, str(error))) from error
    placed: dict[Cell, BlockState] = {}
    for cell, index in zip(_cells(size), indices, strict=True):
        if index >= len(palette):
            raise MalformedSchematic(
                _problem(
                    label,
                    f"the palette index {index} at ({cell.x}, {cell.y}, {cell.z}), where the "
                    f"palette holds {len(palette)} entries",
                )
            )
        state = palette[index]
        if state.name != AIR.name:
            placed[cell] = state
    return placed


def _data_bytes(value: object, label: str) -> bytes:
    """The block array's bytes, from the byte array the format says it holds.

    Any other tag is refused rather than coerced: an int array read through a mask would turn
    a bad entry into a different block instead of an error.
    """
    if not isinstance(value, ByteArray):
        raise MalformedSchematic(
            _problem(label, f"{_kind(value)} where the format holds a Blocks.Data byte array")
        )
    return bytes(byte & 0xFF for byte in cast(Iterable[int], value))


def _cells(size: Size) -> Iterator[Cell]:
    """The spec's index order, so the nth cell is the nth entry of the block array."""
    for y in range(size.height):
        for z in range(size.length):
            for x in range(size.width):
                yield Cell(x, y, z)


def _name(schematic: Mapping[str, object]) -> str | None:
    metadata = schematic.get("Metadata")
    if not _is_compound(metadata):
        return None
    found = metadata.get("Name")
    return found if isinstance(found, str) else None


def _tags(value: object) -> Mapping[str, object]:
    """nbtlib is untyped, so every read out of a parsed compound goes through here."""
    return cast(Mapping[str, object], value)


def _is_compound(value: object) -> TypeGuard[Mapping[str, object]]:
    return isinstance(value, dict)


def _compound(value: object, label: str, wanted: str) -> Mapping[str, object]:
    if not _is_compound(value):
        raise MalformedSchematic(_problem(label, f"{_kind(value)} where it needs {wanted}"))
    return value


def _required(value: object, key: str, label: str, wanted: str) -> object:
    if not _is_compound(value):
        raise MalformedSchematic(_problem(label, f"{_kind(value)} where it needs {wanted}"))
    found = value.get(key)
    if found is None:
        raise MalformedSchematic(_problem(label, f"no {key}, and it needs {wanted}"))
    return found


def _integer(value: object, key: str, label: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise MalformedSchematic(_problem(label, f"{key} {value!r}, which is not a whole number"))
    return int(value)


def _numbers(value: object, key: str, label: str) -> list[int]:
    if _is_compound(value) or isinstance(value, (str, bytes)):
        raise MalformedSchematic(_problem(label, f"{key} as {_kind(value)}, which is not an array"))
    try:
        return [int(entry) for entry in cast(Iterable[int], value)]
    except (TypeError, ValueError) as error:
        raise MalformedSchematic(
            _problem(
                label,
                f"{key} as {_kind(value)}, which is not an array of whole numbers ({error})",
            )
        ) from error


def _kind(value: object) -> str:
    return f"a {type(value).__name__}"


def _state(text: str, label: str) -> BlockState:
    try:
        return BlockState.parse(text)
    except MalformedState as error:
        raise MalformedSchematic(_problem(label, f"the palette key {text!r} ({error})")) from error


def _problem(label: str, found: str) -> str:
    return (
        f"{label}: the file carries {found}. "
        f"Expected a Sponge Schematic v{SCHEMATIC_VERSION} file: a Schematic compound holding "
        f"Version, DataVersion, Width, Height, Length and a Blocks compound with a Palette and "
        f"a Data array"
    )
