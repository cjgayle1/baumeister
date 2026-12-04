"""How the cached vanilla assets got there.

One entry point, `fetch_assets`. It puts a client jar for the pinned drop in the cache, either
by downloading the one Mojang's version manifest names or by taking one the user already has,
extracts the five asset trees the engine and the renderer need, and writes the completion
marker last so a fetch that dies halfway never looks finished.

The manifest sits behind `ManifestSource` so every test can prove the whole path offline,
including that a second run never asks the network anything.
"""

import hashlib
import json
import shutil
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Final, Protocol, cast

from baumeister import __version__
from baumeister.assets.cache import (
    MARKER_SCHEMA,
    AssetCache,
    AssetCounts,
    FetchRecord,
)
from baumeister.assets.errors import (
    ChecksumMismatch,
    DropNotFound,
    JarIncomplete,
    JarInvalid,
    ManifestUnreachable,
)
from baumeister.drop import (
    EXPECTED_BLOCK_MODELS,
    EXPECTED_BLOCK_TEXTURES,
    EXPECTED_BLOCKSTATES,
    EXPECTED_COLORMAPS,
    EXPECTED_ENTITY_TEXTURES,
)

CHUNK_BYTES: Final = 1 << 20
REQUEST_TIMEOUT: Final = 30.0
USER_AGENT: Final = f"baumeister/{__version__}"
VERSION_MANIFEST_URL: Final = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"

SOURCE_MOJANG: Final = "mojang"
SOURCE_LOCAL_JAR: Final = "local-jar"

PARTIAL_SUFFIX: Final = ".jar.part"


@dataclass(frozen=True)
class ExtractRule:
    prefix: str
    suffixes: tuple[str, ...]
    counted_suffix: str

    def matches(self, name: str) -> bool:
        return name.startswith(self.prefix) and name.endswith(self.suffixes)


EXTRACT_RULES: Final = (
    ExtractRule("assets/minecraft/blockstates/", (".json",), ".json"),
    ExtractRule("assets/minecraft/models/block/", (".json",), ".json"),
    ExtractRule("assets/minecraft/textures/block/", (".png", ".mcmeta"), ".png"),
    ExtractRule("assets/minecraft/textures/colormap/", (".png",), ".png"),
    ExtractRule("assets/minecraft/textures/entity/", (".png", ".mcmeta"), ".png"),
)


@dataclass(frozen=True)
class DropRelease:
    drop: str
    client_url: str
    client_sha1: str


class ManifestSource(Protocol):
    def resolve(self, drop: str) -> DropRelease: ...


@dataclass(frozen=True)
class MojangManifest:
    """Mojang's public version manifest, the authority on the client jar and its sha1."""

    manifest_url: str = VERSION_MANIFEST_URL
    timeout: float = REQUEST_TIMEOUT

    def resolve(self, drop: str) -> DropRelease:
        index = _get_json(self.manifest_url, self.timeout)
        entry = _version_entry(index, drop)
        if entry is None:
            raise DropNotFound(
                f"{self.manifest_url} does not publish {drop}; "
                f"the pin in src/baumeister/drop.py names a drop Mojang does not list"
            )
        entry_url = _string(_field(entry, "url"))
        if entry_url is None:
            raise ManifestUnreachable(f"{self.manifest_url} lists {drop} with no version url")
        release = _get_json(entry_url, self.timeout)
        client = _field(_field(release, "downloads"), "client")
        client_url = _string(_field(client, "url"))
        client_sha1 = _string(_field(client, "sha1"))
        if client_url is None or client_sha1 is None:
            raise ManifestUnreachable(f"{entry_url} names no client download for {drop}")
        return DropRelease(drop=drop, client_url=client_url, client_sha1=client_sha1)


@dataclass(frozen=True)
class FetchResult:
    cache: AssetCache
    counts: AssetCounts
    skipped: bool
    jar_sha1: str
    jar_sha1_verified: bool
    source: str


def sha1_of(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as stream:
        while chunk := stream.read(CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def download_jar(release: DropRelease, cache: AssetCache, report: Callable[[str], None]) -> str:
    partial = cache.jar_path.with_suffix(PARTIAL_SUFFIX)
    cache.root.mkdir(parents=True, exist_ok=True)
    report(f"downloading the {release.drop} client jar from {release.client_url}")
    digest = hashlib.sha1()
    written = 0
    try:
        with (
            urllib.request.urlopen(_request(release.client_url), timeout=REQUEST_TIMEOUT) as body,
            partial.open("wb") as sink,
        ):
            while chunk := body.read(CHUNK_BYTES):
                digest.update(chunk)
                written += sink.write(chunk)
    except OSError as error:
        partial.unlink(missing_ok=True)
        raise ManifestUnreachable(f"cannot download {release.client_url}: {error}") from error

    observed = digest.hexdigest()
    if observed != release.client_sha1:
        partial.unlink(missing_ok=True)
        raise ChecksumMismatch(
            f"the jar downloaded from {release.client_url} has sha1 {observed}, but the version "
            f"manifest published {release.client_sha1}; nothing was written to the cache"
        )
    partial.replace(cache.jar_path)
    report(f"downloaded {written // (1 << 20)} MB, sha1 verified")
    return observed


def extract_jar(jar: Path, cache: AssetCache) -> AssetCounts:
    root = cache.root.resolve()
    counted = [0 for _ in EXTRACT_RULES]
    try:
        with zipfile.ZipFile(jar) as archive:
            for member in archive.infolist():
                if member.is_dir():
                    continue
                index = _rule_index(member.filename)
                if index is None:
                    continue
                destination = _destination(root, member.filename, jar)
                destination.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as source, destination.open("wb") as sink:
                    shutil.copyfileobj(source, sink)
                if member.filename.endswith(EXTRACT_RULES[index].counted_suffix):
                    counted[index] += 1
    except zipfile.BadZipFile as error:
        raise JarInvalid(f"{jar} is not a readable jar; pass a client jar for the drop") from error

    for rule, count in zip(EXTRACT_RULES, counted, strict=True):
        if count == 0:
            raise JarIncomplete(
                f"{jar} holds no {rule.counted_suffix} files under {rule.prefix}; "
                f"it is not a client jar for {cache.drop}"
            )
    return AssetCounts(counted[0], counted[1], counted[2], counted[3], counted[4])


def write_marker(
    cache: AssetCache,
    *,
    counts: AssetCounts,
    jar_sha1: str,
    jar_sha1_verified: bool,
    source: str,
) -> FetchRecord:
    record = FetchRecord(
        schema=MARKER_SCHEMA,
        drop=cache.drop,
        jar_sha1=jar_sha1,
        jar_sha1_verified=jar_sha1_verified,
        source=source,
        fetched_at=datetime.now(UTC).isoformat(timespec="seconds"),
        counts=counts,
    )
    cache.marker_path.parent.mkdir(parents=True, exist_ok=True)
    cache.marker_path.write_text(json.dumps(record.as_dict(), indent=2) + "\n", encoding="utf-8")
    return record


def fetch_assets(
    cache: AssetCache,
    *,
    jar: Path | None = None,
    force: bool = False,
    manifest: ManifestSource | None = None,
    report: Callable[[str], None] | None = None,
) -> FetchResult:
    say = report if report is not None else _silence

    if not force:
        marker = cache.read_marker()
        if marker is not None and cache.counts() == marker.counts:
            say(f"asset cache for {cache.drop} is already populated at {cache.root}")
            return FetchResult(
                cache=cache,
                counts=marker.counts,
                skipped=True,
                jar_sha1=marker.jar_sha1,
                jar_sha1_verified=marker.jar_sha1_verified,
                source=marker.source,
            )

    source: ManifestSource = manifest if manifest is not None else MojangManifest()
    if jar is None:
        release = source.resolve(cache.drop)
        jar_sha1 = download_jar(release, cache, say)
        jar = cache.jar_path
        verified = True
        origin = SOURCE_MOJANG
    else:
        jar_sha1 = sha1_of(jar)
        verified = _verified_against_manifest(source, cache.drop, jar, jar_sha1, say)
        origin = SOURCE_LOCAL_JAR

    say(f"extracting {cache.drop} assets into {cache.root}")
    counts = extract_jar(jar, cache)
    _install_jar(jar, cache)
    for line in _count_warnings(cache, counts):
        say(line)
    write_marker(
        cache,
        counts=counts,
        jar_sha1=jar_sha1,
        jar_sha1_verified=verified,
        source=origin,
    )
    return FetchResult(
        cache=cache,
        counts=counts,
        skipped=False,
        jar_sha1=jar_sha1,
        jar_sha1_verified=verified,
        source=origin,
    )


def _verified_against_manifest(
    manifest: ManifestSource,
    drop: str,
    jar: Path,
    jar_sha1: str,
    say: Callable[[str], None],
) -> bool:
    try:
        release = manifest.resolve(drop)
    except ManifestUnreachable as error:
        say(f"warning: extracting {jar} without checking its sha1, because {error}")
        return False
    if jar_sha1 != release.client_sha1:
        raise ChecksumMismatch(
            f"{jar} has sha1 {jar_sha1}, but Mojang published {release.client_sha1} for the "
            f"{drop} client jar; point --jar at a {drop} jar or drop the flag to download one"
        )
    return True


def _install_jar(jar: Path, cache: AssetCache) -> None:
    if jar.resolve() == cache.jar_path.resolve():
        return
    cache.jar_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(jar, cache.jar_path)


def _count_warnings(cache: AssetCache, counts: AssetCounts) -> list[str]:
    expected = AssetCounts(
        EXPECTED_BLOCKSTATES,
        EXPECTED_BLOCK_MODELS,
        EXPECTED_BLOCK_TEXTURES,
        EXPECTED_COLORMAPS,
        EXPECTED_ENTITY_TEXTURES,
    )
    labels = ("blockstates", "block models", "block textures", "colormaps", "entity textures")
    return [
        f"warning: {found} {label} extracted, {wanted} expected for {cache.drop}; "
        f"the pin in src/baumeister/drop.py may be stale"
        for label, found, wanted in zip(labels, counts, expected, strict=True)
        if found != wanted
    ]


def _rule_index(name: str) -> int | None:
    for index, rule in enumerate(EXTRACT_RULES):
        if rule.matches(name):
            return index
    return None


def _destination(root: Path, name: str, jar: Path) -> Path:
    member = PurePosixPath(name)
    if member.is_absolute() or ".." in member.parts:
        raise JarInvalid(f"{jar} holds a member that escapes the cache: {name}")
    destination = (root / name).resolve()
    if not destination.is_relative_to(root):
        raise JarInvalid(f"{jar} holds a member that escapes the cache: {name}")
    return destination


def _request(url: str) -> urllib.request.Request:
    return urllib.request.Request(url, headers={"User-Agent": USER_AGENT})


def _get_json(url: str, timeout: float) -> object:
    try:
        with urllib.request.urlopen(_request(url), timeout=timeout) as response:
            payload = cast(bytes, response.read())
    except OSError as error:
        raise ManifestUnreachable(f"cannot reach {url}: {error}") from error
    try:
        return json.loads(payload)
    except (UnicodeDecodeError, ValueError) as error:
        raise ManifestUnreachable(f"{url} did not answer with JSON") from error


def _version_entry(index: object, drop: str) -> object:
    if not isinstance(index, dict):
        return None
    versions = cast(dict[str, object], index).get("versions")
    if not isinstance(versions, list):
        return None
    for entry in cast(list[object], versions):
        if _string(_field(entry, "id")) == drop:
            return entry
    return None


def _field(payload: object, key: str) -> object:
    if not isinstance(payload, dict):
        return None
    return cast(dict[str, object], payload).get(key)


def _string(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _silence(line: str) -> None:
    return None
