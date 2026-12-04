import re
from pathlib import Path
from typing import TypedDict

from baumeister.assets.cache import default_cache
from baumeister.block import BlockState
from baumeister.schematic.errors import MalformedSchematic
from baumeister.schematic.reader import read_schematic
from baumeister.schematic.spec import index_of
from baumeister.studio.paths import confined_path

DROP_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
RESOURCE_TREES = {
    ("blockstates",): ".json",
    ("models", "block"): ".json",
    ("textures", "block"): ".png",
    ("textures", "entity"): ".png",
    ("textures", "colormap"): ".png",
}


class ViewerGrid(TypedDict):
    size: tuple[int, int, int]
    palette: list[str]
    runs: list[tuple[int, int, int]]


def finalized_grid(schematic: Path) -> ViewerGrid:
    grid = read_schematic(schematic)
    if not all(grid.size):
        raise MalformedSchematic("Every schematic dimension must be positive")

    indices: dict[BlockState, int] = {}
    runs: list[tuple[int, int, int]] = []
    start, count, last = 0, 0, -1
    for cell, state in grid.blocks.items():
        if state.name in ("minecraft:cave_air", "minecraft:void_air"):
            continue
        index = indices.get(state)
        if index is None:
            index = indices.setdefault(state, len(indices))
        position = index_of(cell.x, cell.y, cell.z, grid.size)
        if index == last and position == start + count:
            count += 1
        else:
            if count:
                runs.append((start, count, last))
            start, count, last = position, 1, index
    if count:
        runs.append((start, count, last))
    return {"size": grid.size, "palette": [str(state) for state in indices], "runs": runs}


def assets_root(drop: str) -> Path | None:
    if not DROP_NAME.fullmatch(drop):
        return None
    cache = default_cache(drop)
    base = cache.root.parent.resolve()
    return confined_path(base, cache.root.name, "assets", "minecraft")


def assets_available(root: Path, drop: str) -> bool:
    cache = default_cache(drop)
    if confined_path(root.parent.parent, cache.marker_path.name) is None:
        return False
    marker = cache.read_marker()
    if marker is None:
        return False
    counts = marker.counts
    return (
        min(counts.blockstates, counts.block_models, counts.block_textures) > 0
        and cache.counts() == counts
    )


def resource_file(root: Path, parts: list[str]) -> Path | None:
    for tree, suffix in RESOURCE_TREES.items():
        depth = len(tree)
        if len(parts) > depth and tuple(parts[:depth]) == tree and parts[-1].endswith(suffix):
            path = confined_path(root, *parts)
            return path if path is not None and path.is_file() else None
    return None
