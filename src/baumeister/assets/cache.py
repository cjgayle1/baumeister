"""Where the cached vanilla assets are, and whether they are all there.

A value over a directory: no network, no writes, no CLI. This is the module the registry
cross-check and the renderer import.
"""

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final, NamedTuple, cast

from baumeister.drop import DROP

MARKER_SCHEMA: Final = 3
MARKER_NAME: Final = "fetch.json"
JAR_NAME: Final = "client.jar"

BLOCKSTATES_PATH: Final = ("assets", "minecraft", "blockstates")
BLOCK_MODELS_PATH: Final = ("assets", "minecraft", "models", "block")
BLOCK_TEXTURES_PATH: Final = ("assets", "minecraft", "textures", "block")
COLORMAP_PATH: Final = ("assets", "minecraft", "textures", "colormap")
ENTITY_TEXTURES_PATH: Final = ("assets", "minecraft", "textures", "entity")

CACHE_DIR_ENV: Final = "BAUMEISTER_CACHE_DIR"
XDG_CACHE_ENV: Final = "XDG_CACHE_HOME"
NAMESPACE: Final = "minecraft"


class AssetCounts(NamedTuple):
    blockstates: int
    block_models: int
    block_textures: int
    colormaps: int
    entity_textures: int


@dataclass(frozen=True)
class FetchRecord:
    schema: int
    drop: str
    jar_sha1: str
    jar_sha1_verified: bool
    source: str
    fetched_at: str
    counts: AssetCounts

    def as_dict(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "drop": self.drop,
            "jar_sha1": self.jar_sha1,
            "jar_sha1_verified": self.jar_sha1_verified,
            "source": self.source,
            "fetched_at": self.fetched_at,
            "counts": {
                "blockstates": self.counts.blockstates,
                "block_models": self.counts.block_models,
                "block_textures": self.counts.block_textures,
                "colormaps": self.counts.colormaps,
                "entity_textures": self.counts.entity_textures,
            },
        }


@dataclass(frozen=True)
class AssetCache:
    root: Path
    drop: str

    @property
    def jar_path(self) -> Path:
        return self.root / JAR_NAME

    @property
    def marker_path(self) -> Path:
        return self.root / MARKER_NAME

    @property
    def blockstates_dir(self) -> Path:
        return self.root.joinpath(*BLOCKSTATES_PATH)

    @property
    def block_models_dir(self) -> Path:
        return self.root.joinpath(*BLOCK_MODELS_PATH)

    @property
    def block_textures_dir(self) -> Path:
        return self.root.joinpath(*BLOCK_TEXTURES_PATH)

    @property
    def colormaps_dir(self) -> Path:
        return self.root.joinpath(*COLORMAP_PATH)

    @property
    def entity_textures_dir(self) -> Path:
        return self.root.joinpath(*ENTITY_TEXTURES_PATH)

    def counts(self) -> AssetCounts:
        return AssetCounts(
            blockstates=_count(self.blockstates_dir, ".json"),
            block_models=_count(self.block_models_dir, ".json"),
            block_textures=_count(self.block_textures_dir, ".png"),
            colormaps=_count(self.colormaps_dir, ".png"),
            entity_textures=_count_tree(self.entity_textures_dir, ".png"),
        )

    def read_marker(self) -> FetchRecord | None:
        payload = _read_json(self.marker_path)
        if _field(payload, "schema") != MARKER_SCHEMA or _field(payload, "drop") != self.drop:
            return None
        counts = _counts_of(_field(payload, "counts"))
        jar_sha1 = _string(_field(payload, "jar_sha1"))
        source = _string(_field(payload, "source"))
        fetched_at = _string(_field(payload, "fetched_at"))
        verified = _boolean(_field(payload, "jar_sha1_verified"))
        if counts is None or jar_sha1 is None or source is None or fetched_at is None:
            return None
        if verified is None:
            return None
        return FetchRecord(
            schema=MARKER_SCHEMA,
            drop=self.drop,
            jar_sha1=jar_sha1,
            jar_sha1_verified=verified,
            source=source,
            fetched_at=fetched_at,
            counts=counts,
        )

    def is_complete(self) -> bool:
        marker = self.read_marker()
        return marker is not None and self.counts() == marker.counts

    def blockstate_names(self) -> frozenset[str]:
        return frozenset(
            f"{NAMESPACE}:{path.stem}" for path in _files(self.blockstates_dir, ".json")
        )


def cache_root(drop: str = DROP) -> Path:
    override = os.environ.get(CACHE_DIR_ENV)
    if override:
        return Path(override).expanduser() / drop
    xdg = os.environ.get(XDG_CACHE_ENV)
    base = Path(xdg).expanduser() if xdg else Path.home() / ".cache"
    return base / "baumeister" / drop


def default_cache(drop: str = DROP) -> AssetCache:
    return AssetCache(root=cache_root(drop), drop=drop)


def _files(directory: Path, suffix: str) -> list[Path]:
    if not directory.is_dir():
        return []
    return [path for path in directory.iterdir() if path.is_file() and path.suffix == suffix]


def _count(directory: Path, suffix: str) -> int:
    return len(_files(directory, suffix))


def _count_tree(directory: Path, suffix: str) -> int:
    """Every matching file under a nested tree. The entity textures sit in subdirectories."""
    if not directory.is_dir():
        return 0
    return sum(1 for path in directory.rglob(f"*{suffix}") if path.is_file())


def _read_json(path: Path) -> object | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _field(payload: object, key: str) -> object:
    if not isinstance(payload, dict):
        return None
    return cast(dict[str, object], payload).get(key)


def _counts_of(payload: object) -> AssetCounts | None:
    blockstates = _integer(_field(payload, "blockstates"))
    block_models = _integer(_field(payload, "block_models"))
    block_textures = _integer(_field(payload, "block_textures"))
    colormaps = _integer(_field(payload, "colormaps"))
    entity_textures = _integer(_field(payload, "entity_textures"))
    if blockstates is None or block_models is None or block_textures is None:
        return None
    if colormaps is None or entity_textures is None:
        return None
    return AssetCounts(blockstates, block_models, block_textures, colormaps, entity_textures)


def _integer(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _string(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _boolean(value: object) -> bool | None:
    return value if isinstance(value, bool) else None
