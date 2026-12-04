import json
from pathlib import Path

import pytest

from baumeister.assets import MARKER_SCHEMA, AssetCache, AssetCounts, FetchRecord, default_cache
from baumeister.drop import DROP

COUNTS = AssetCounts(
    blockstates=2, block_models=3, block_textures=1, colormaps=2, entity_textures=2
)


def record(
    counts: AssetCounts = COUNTS, *, drop: str = DROP, schema: int = MARKER_SCHEMA
) -> FetchRecord:
    return FetchRecord(
        schema=schema,
        drop=drop,
        jar_sha1="a" * 40,
        jar_sha1_verified=True,
        source="local-jar",
        fetched_at="2026-09-16T12:00:00+00:00",
        counts=counts,
    )


def write_marker(cache: AssetCache, marker: FetchRecord) -> None:
    cache.marker_path.parent.mkdir(parents=True, exist_ok=True)
    cache.marker_path.write_text(json.dumps(marker.as_dict()), encoding="utf-8")


def populate(cache: AssetCache, counts: AssetCounts) -> None:
    for kind, directory, suffix in (
        (counts.blockstates, cache.blockstates_dir, ".json"),
        (counts.block_models, cache.block_models_dir, ".json"),
        (counts.block_textures, cache.block_textures_dir, ".png"),
        (counts.colormaps, cache.colormaps_dir, ".png"),
    ):
        directory.mkdir(parents=True, exist_ok=True)
        for index in range(kind):
            (directory / f"thing_{index}{suffix}").write_text("{}", encoding="utf-8")
    nest = cache.entity_textures_dir / "bed"
    nest.mkdir(parents=True, exist_ok=True)
    for index in range(counts.entity_textures):
        (nest / f"thing_{index}.png").write_text("{}", encoding="utf-8")


def test_env_override_wins_over_xdg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BAUMEISTER_CACHE_DIR", str(tmp_path / "chosen"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "ignored"))
    assert default_cache().root == tmp_path / "chosen" / DROP


def test_xdg_cache_home_wins_over_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BAUMEISTER_CACHE_DIR", raising=False)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    assert default_cache().root == tmp_path / "xdg" / "baumeister" / DROP


def test_home_cache_is_the_last_rung(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BAUMEISTER_CACHE_DIR", raising=False)
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    assert default_cache().root == tmp_path / "home" / ".cache" / "baumeister" / DROP


def test_cache_paths_hang_off_the_root(temp_cache: AssetCache) -> None:
    root = temp_cache.root
    assert temp_cache.jar_path == root / "client.jar"
    assert temp_cache.marker_path == root / "fetch.json"
    assert temp_cache.blockstates_dir == root / "assets" / "minecraft" / "blockstates"
    assert temp_cache.block_models_dir == root / "assets" / "minecraft" / "models" / "block"
    assert temp_cache.block_textures_dir == root / "assets" / "minecraft" / "textures" / "block"
    assert temp_cache.colormaps_dir == root / "assets" / "minecraft" / "textures" / "colormap"
    assert temp_cache.entity_textures_dir == root / "assets" / "minecraft" / "textures" / "entity"


def test_marker_round_trips(temp_cache: AssetCache) -> None:
    original = record()
    write_marker(temp_cache, original)
    assert temp_cache.read_marker() == original


def test_read_marker_is_none_when_absent(temp_cache: AssetCache) -> None:
    assert temp_cache.read_marker() is None


def test_read_marker_is_none_when_malformed(temp_cache: AssetCache) -> None:
    temp_cache.marker_path.parent.mkdir(parents=True, exist_ok=True)
    temp_cache.marker_path.write_text("not json at all", encoding="utf-8")
    assert temp_cache.read_marker() is None


def test_read_marker_is_none_on_a_wrong_schema(temp_cache: AssetCache) -> None:
    write_marker(temp_cache, record(schema=MARKER_SCHEMA + 1))
    assert temp_cache.read_marker() is None


def test_read_marker_is_none_on_a_wrong_drop(temp_cache: AssetCache) -> None:
    write_marker(temp_cache, record(drop="0.0"))
    assert temp_cache.read_marker() is None


def test_read_marker_is_none_when_a_field_is_missing(temp_cache: AssetCache) -> None:
    payload = record().as_dict()
    del payload["jar_sha1"]
    temp_cache.marker_path.parent.mkdir(parents=True, exist_ok=True)
    temp_cache.marker_path.write_text(json.dumps(payload), encoding="utf-8")
    assert temp_cache.read_marker() is None


def test_counts_on_an_empty_root_are_zero(temp_cache: AssetCache) -> None:
    assert temp_cache.counts() == AssetCounts(0, 0, 0, 0, 0)


def test_counts_ignore_mcmeta_sidecars(temp_cache: AssetCache) -> None:
    populate(temp_cache, COUNTS)
    (temp_cache.block_textures_dir / "thing_0.png.mcmeta").write_text("{}", encoding="utf-8")
    (temp_cache.entity_textures_dir / "bed" / "thing_0.png.mcmeta").write_text(
        "{}", encoding="utf-8"
    )
    assert temp_cache.counts() == COUNTS


def test_the_entity_tree_is_counted_through_its_subdirectories(temp_cache: AssetCache) -> None:
    deep = temp_cache.entity_textures_dir / "signs" / "hanging"
    deep.mkdir(parents=True, exist_ok=True)
    (deep / "oak.png").write_text("{}", encoding="utf-8")

    assert temp_cache.counts().entity_textures == 1


def test_is_complete_needs_both_the_marker_and_the_files(temp_cache: AssetCache) -> None:
    populate(temp_cache, COUNTS)
    assert not temp_cache.is_complete()

    write_marker(temp_cache, record())
    assert temp_cache.is_complete()

    min(temp_cache.blockstates_dir.iterdir()).unlink()
    assert not temp_cache.is_complete()


def test_blockstate_names_are_namespaced(temp_cache: AssetCache) -> None:
    populate(temp_cache, AssetCounts(0, 0, 0, 0, 0))
    temp_cache.blockstates_dir.mkdir(parents=True, exist_ok=True)
    (temp_cache.blockstates_dir / "oak_stairs.json").write_text("{}", encoding="utf-8")
    (temp_cache.blockstates_dir / "glass_pane.json").write_text("{}", encoding="utf-8")
    (temp_cache.blockstates_dir / "notes.txt").write_text("skip me", encoding="utf-8")
    assert temp_cache.blockstate_names() == frozenset(
        {"minecraft:oak_stairs", "minecraft:glass_pane"}
    )


def test_blockstate_names_are_empty_without_a_cache(temp_cache: AssetCache) -> None:
    assert temp_cache.blockstate_names() == frozenset()
