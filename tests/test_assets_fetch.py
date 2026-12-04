import hashlib
import json
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from baumeister.assets import (
    AssetCache,
    AssetCounts,
    ChecksumMismatch,
    DropNotFound,
    DropRelease,
    FetchResult,
    JarIncomplete,
    JarInvalid,
    ManifestSource,
    ManifestUnreachable,
    MojangManifest,
    fetch_assets,
)

JarFactory = Callable[[str, Mapping[str, bytes | str]], Path]


def sha1(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


class FixedManifest:
    def __init__(self, release: DropRelease) -> None:
        self.release = release
        self.calls = 0

    def resolve(self, drop: str) -> DropRelease:
        self.calls += 1
        if drop != self.release.drop:
            raise DropNotFound(f"{drop} is not published")
        return self.release


class UnreachableManifest:
    def resolve(self, drop: str) -> DropRelease:
        raise ManifestUnreachable(f"cannot reach the version manifest for {drop}")


class ForbiddenManifest:
    def resolve(self, drop: str) -> DropRelease:
        raise AssertionError(f"the manifest must not be consulted for {drop}")


def manifest_for(jar: Path, drop: str) -> FixedManifest:
    return FixedManifest(DropRelease(drop=drop, client_url=jar.as_uri(), client_sha1=sha1(jar)))


def write_manifest_files(root: Path, drop: str, jar: Path, *, jar_sha1: str | None = None) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    version = root / "version.json"
    version.write_text(
        json.dumps(
            {
                "id": drop,
                "downloads": {
                    "client": {
                        "url": jar.as_uri(),
                        "sha1": jar_sha1 if jar_sha1 is not None else sha1(jar),
                        "size": jar.stat().st_size,
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    index = root / "version_manifest_v2.json"
    index.write_text(
        json.dumps(
            {
                "latest": {"release": drop},
                "versions": [
                    {"id": "99.9", "url": "https://example.invalid/99.9.json"},
                    {"id": drop, "url": version.as_uri()},
                ],
            }
        ),
        encoding="utf-8",
    )
    return index


def local_fetch(
    cache: AssetCache,
    jar: Path,
    *,
    force: bool = False,
    manifest: ManifestSource | None = None,
    report: Callable[[str], None] | None = None,
) -> FetchResult:
    return fetch_assets(
        cache,
        jar=jar,
        force=force,
        manifest=manifest if manifest is not None else manifest_for(jar, cache.drop),
        report=report,
    )


def test_fetch_extracts_the_five_trees(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts]
) -> None:
    jar, counts = synthetic_jar
    result = fetch_assets(temp_cache, jar=jar, manifest=manifest_for(jar, temp_cache.drop))

    assert result.skipped is False
    assert result.counts == counts
    assert temp_cache.counts() == counts
    assert temp_cache.colormaps_dir.is_dir()
    assert (temp_cache.colormaps_dir / "grass.png").is_file()
    assert (temp_cache.colormaps_dir / "foliage.png").is_file()
    assert temp_cache.entity_textures_dir.is_dir()
    assert (temp_cache.entity_textures_dir / "bed" / "red.png").is_file()
    assert (temp_cache.entity_textures_dir / "signs" / "hanging" / "oak.png").is_file()
    assert temp_cache.is_complete()


def test_fetch_keeps_mcmeta_sidecars_and_drops_decoys(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts]
) -> None:
    jar, _ = synthetic_jar
    local_fetch(temp_cache, jar)
    root = temp_cache.root

    assert (temp_cache.block_textures_dir / "oak_planks.png.mcmeta").is_file()
    assert (temp_cache.entity_textures_dir / "bed" / "red.png.mcmeta").is_file()
    assert not (root / "net").exists()
    assert not (root / "assets" / "minecraft" / "models" / "item").exists()
    assert not (root / "assets" / "minecraft" / "lang").exists()


def test_fetch_copies_the_jar_into_the_cache(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts]
) -> None:
    jar, _ = synthetic_jar
    result = fetch_assets(temp_cache, jar=jar, manifest=manifest_for(jar, temp_cache.drop))

    assert temp_cache.jar_path.is_file()
    assert sha1(temp_cache.jar_path) == sha1(jar)
    assert result.jar_sha1 == sha1(jar)


def test_a_verified_local_jar_is_recorded_as_verified(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts]
) -> None:
    jar, counts = synthetic_jar
    fetch_assets(temp_cache, jar=jar, manifest=manifest_for(jar, temp_cache.drop))

    marker = temp_cache.read_marker()
    assert marker is not None
    assert marker.drop == temp_cache.drop
    assert marker.source == "local-jar"
    assert marker.jar_sha1 == sha1(jar)
    assert marker.jar_sha1_verified is True
    assert marker.counts == counts


def test_fetch_warns_when_the_counts_miss_the_pin(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts]
) -> None:
    jar, _ = synthetic_jar
    said: list[str] = []
    local_fetch(temp_cache, jar, report=said.append)

    warnings = [line for line in said if line.startswith("warning:")]
    assert len(warnings) == 5
    assert any("blockstates" in line for line in warnings)
    assert any("colormaps" in line for line in warnings)
    assert any("entity textures" in line for line in warnings)
    assert all("drop.py" in line for line in warnings)


def test_a_second_fetch_skips_without_asking_the_manifest(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts]
) -> None:
    jar, counts = synthetic_jar
    local_fetch(temp_cache, jar)
    touched = temp_cache.blockstates_dir / "oak_stairs.json"
    touched.write_text("sentinel", encoding="utf-8")

    said: list[str] = []
    result = fetch_assets(temp_cache, jar=jar, manifest=ForbiddenManifest(), report=said.append)

    assert result.skipped is True
    assert result.counts == counts
    assert touched.read_text(encoding="utf-8") == "sentinel"
    assert any("already populated" in line for line in said)


def test_force_re_extracts_and_does_ask_the_manifest(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts]
) -> None:
    jar, counts = synthetic_jar
    local_fetch(temp_cache, jar)
    touched = temp_cache.blockstates_dir / "oak_stairs.json"
    touched.write_text("sentinel", encoding="utf-8")

    manifest = manifest_for(jar, temp_cache.drop)
    result = fetch_assets(temp_cache, jar=jar, force=True, manifest=manifest)

    assert result.skipped is False
    assert result.counts == counts
    assert touched.read_text(encoding="utf-8") == "{}"
    assert manifest.calls == 1

    with pytest.raises(AssertionError):
        fetch_assets(temp_cache, jar=jar, force=True, manifest=ForbiddenManifest())


def test_an_incomplete_cache_is_re_fetched(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts]
) -> None:
    jar, counts = synthetic_jar
    local_fetch(temp_cache, jar)
    (temp_cache.blockstates_dir / "oak_stairs.json").unlink()

    result = local_fetch(temp_cache, jar)

    assert result.skipped is False
    assert temp_cache.counts() == counts
    assert temp_cache.is_complete()


def test_an_unreachable_manifest_warns_and_extracts_unverified(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts]
) -> None:
    jar, counts = synthetic_jar
    said: list[str] = []
    result = fetch_assets(temp_cache, jar=jar, manifest=UnreachableManifest(), report=said.append)

    assert result.jar_sha1_verified is False
    assert result.counts == counts
    assert any("without checking its sha1" in line for line in said)

    marker = temp_cache.read_marker()
    assert marker is not None
    assert marker.jar_sha1_verified is False


def test_a_local_jar_for_another_drop_is_refused(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts]
) -> None:
    jar, _ = synthetic_jar
    published = "0" * 40
    manifest = FixedManifest(
        DropRelease(drop=temp_cache.drop, client_url=jar.as_uri(), client_sha1=published)
    )

    with pytest.raises(ChecksumMismatch) as caught:
        fetch_assets(temp_cache, jar=jar, manifest=manifest)

    message = str(caught.value)
    assert sha1(jar) in message
    assert published in message
    assert temp_cache.read_marker() is None


def test_a_traversing_member_is_refused(
    temp_cache: AssetCache, jar_member_map: dict[str, bytes | str], make_jar: JarFactory
) -> None:
    jar_member_map["assets/minecraft/blockstates/../../../evil.json"] = "{}"
    jar = make_jar("evil.jar", jar_member_map)

    with pytest.raises(JarInvalid) as caught:
        local_fetch(temp_cache, jar)
    assert "evil.json" in str(caught.value)
    assert not (temp_cache.root / "evil.json").exists()
    assert temp_cache.read_marker() is None


def test_a_jar_without_blockstates_is_incomplete(
    temp_cache: AssetCache, make_jar: JarFactory
) -> None:
    jar = make_jar(
        "thin.jar",
        {
            "assets/minecraft/models/block/oak_stairs.json": "{}",
            "assets/minecraft/textures/block/oak_planks.png": b"\x89PNG",
        },
    )

    with pytest.raises(JarIncomplete) as caught:
        local_fetch(temp_cache, jar)
    assert "assets/minecraft/blockstates/" in str(caught.value)
    assert str(jar) in str(caught.value)


def test_a_non_zip_is_refused(temp_cache: AssetCache, tmp_path: Path) -> None:
    jar = tmp_path / "not-a-jar.jar"
    jar.write_text("this is not a zip", encoding="utf-8")

    with pytest.raises(JarInvalid) as caught:
        local_fetch(temp_cache, jar)
    assert str(jar) in str(caught.value)


def test_a_failed_fetch_leaves_no_marker(temp_cache: AssetCache, tmp_path: Path) -> None:
    jar = tmp_path / "not-a-jar.jar"
    jar.write_text("this is not a zip", encoding="utf-8")

    with pytest.raises(JarInvalid):
        local_fetch(temp_cache, jar)
    assert temp_cache.read_marker() is None
    assert not temp_cache.is_complete()


def test_the_download_route_verifies_and_populates(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts], tmp_path: Path
) -> None:
    jar, counts = synthetic_jar
    index = write_manifest_files(tmp_path / "meta", temp_cache.drop, jar)

    said: list[str] = []
    result = fetch_assets(
        temp_cache, manifest=MojangManifest(manifest_url=index.as_uri()), report=said.append
    )

    assert result.skipped is False
    assert result.source == "mojang"
    assert result.jar_sha1_verified is True
    assert result.jar_sha1 == sha1(jar)
    assert result.counts == counts
    assert temp_cache.is_complete()
    assert sha1(temp_cache.jar_path) == sha1(jar)
    assert list(temp_cache.root.glob("*.part")) == []
    assert any("downloading" in line for line in said)


def test_a_download_with_the_wrong_sha1_writes_nothing(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts], tmp_path: Path
) -> None:
    jar, _ = synthetic_jar
    published = "0" * 40
    index = write_manifest_files(tmp_path / "meta", temp_cache.drop, jar, jar_sha1=published)

    with pytest.raises(ChecksumMismatch) as caught:
        fetch_assets(temp_cache, manifest=MojangManifest(manifest_url=index.as_uri()))

    message = str(caught.value)
    assert sha1(jar) in message
    assert published in message
    assert not temp_cache.jar_path.exists()
    assert list(temp_cache.root.glob("*.part")) == []
    assert temp_cache.read_marker() is None


def test_the_manifest_resolves_the_client_download(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts], tmp_path: Path
) -> None:
    jar, _ = synthetic_jar
    index = write_manifest_files(tmp_path / "meta", temp_cache.drop, jar)

    release = MojangManifest(manifest_url=index.as_uri()).resolve(temp_cache.drop)

    assert release.drop == temp_cache.drop
    assert release.client_url == jar.as_uri()
    assert release.client_sha1 == sha1(jar)


def test_a_manifest_without_the_drop_raises_drop_not_found(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts], tmp_path: Path
) -> None:
    jar, _ = synthetic_jar
    index = write_manifest_files(tmp_path / "meta", "13.37", jar)

    with pytest.raises(DropNotFound) as caught:
        MojangManifest(manifest_url=index.as_uri()).resolve(temp_cache.drop)
    assert temp_cache.drop in str(caught.value)
    assert "drop.py" in str(caught.value)


def test_a_manifest_that_is_not_there_raises_manifest_unreachable(
    temp_cache: AssetCache, tmp_path: Path
) -> None:
    missing = (tmp_path / "nowhere.json").as_uri()

    with pytest.raises(ManifestUnreachable) as caught:
        MojangManifest(manifest_url=missing).resolve(temp_cache.drop)
    assert missing in str(caught.value)


def test_a_manifest_that_is_not_json_raises_manifest_unreachable(
    temp_cache: AssetCache, tmp_path: Path
) -> None:
    garbled = tmp_path / "garbled.json"
    garbled.write_text("<html>maintenance</html>", encoding="utf-8")

    with pytest.raises(ManifestUnreachable):
        MojangManifest(manifest_url=garbled.as_uri()).resolve(temp_cache.drop)
