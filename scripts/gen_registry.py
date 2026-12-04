"""Regenerate the committed block table for the pinned drop (ADR-023).

Developer-side, run once per drop. It downloads the server jar Mojang's version manifest names,
runs Mojang's own data generator in a throwaway container, and boils the report down to the four
things the engine reads: the block's name, its properties with their allowed values, the state
the game hands you when you place one, and its shape family.

    uv run scripts/gen_registry.py
    uv run scripts/gen_registry.py --jar ~/Downloads/server-26.2.jar
    uv run scripts/gen_registry.py --keep /tmp/regen

This lives outside `src/` so it never ships in the wheel. Nothing in the engine, the tests or
the CLI runs it, and the shipped registry needs no network, no JVM and no Docker. The jar, the
report and the container's working directory never enter the repository (ADR-013); the derived
table is the only thing that does.

Generation is deterministic: two runs of the same jar produce byte-identical output, so the
proof that the committed table is what the generator emits is a re-run and `git diff`.

The same run writes a second derived table, the shape facts the finalizer reads
(`src/baumeister/data/finalize/<drop>.json`): per block state, which horizontal faces are sturdy,
whether the collision shape is a full block, and whether its underside covers a wall's post and
sides; per block, the tags and classes vanilla's connection rules test. `scripts/ShapeFacts.java`
computes the per-state facts inside the pinned jar in a second throwaway container, and the tags
are read from the jar's own tag files. One command regenerates both tables, so a drop bump cannot
refresh one and forget the other.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from itertools import combinations
from pathlib import Path
from typing import Final, cast

from baumeister.drop import DATA_VERSION, DROP
from baumeister.registry.families import ShapeFamily, family_of

TABLE_SCHEMA: Final = 1
REPORT_PATH: Final = "generated/reports/blocks.json"

VERSION_MANIFEST_URL: Final = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
REQUEST_TIMEOUT: Final = 30.0
CHUNK_BYTES: Final = 1 << 20
USER_AGENT: Final = "baumeister/gen_registry"

DOCKER_IMAGE: Final = "eclipse-temurin:25-jre"
SERVER_JAR: Final = "server.jar"
BUNDLER_MAIN: Final = "-DbundlerMainClass=net.minecraft.data.Main"

TABLE_DIR: Final = Path("src") / "baumeister" / "data" / "registry"

FACTS_SCHEMA: Final = 1
FACTS_DIR: Final = Path("src") / "baumeister" / "data" / "finalize"
PROBE_SOURCE: Final = Path(__file__).resolve().parent / "ShapeFacts.java"
PROBE_IMAGE: Final = "eclipse-temurin:25-jdk"
PROBE_OUTPUT: Final = "shape-facts.jsonl"
COMPACT: Final = (", ", ": ")
FACT_BITS: Final = (
    "sturdy_north",
    "sturdy_east",
    "sturdy_south",
    "sturdy_west",
    "full_block",
    "covers_post",
    "covers_north",
    "covers_east",
    "covers_south",
    "covers_west",
)
TAGS_ROOT: Final = "data/minecraft/tags/block/"
EXCEPTION_BLOCKS: Final = frozenset(
    {
        "minecraft:barrier",
        "minecraft:carved_pumpkin",
        "minecraft:jack_o_lantern",
        "minecraft:melon",
        "minecraft:pumpkin",
    }
)
KIND_OF_FAMILY: Final[Mapping[ShapeFamily, str]] = {
    ShapeFamily.FENCE: "fence",
    ShapeFamily.WALL: "wall",
    ShapeFamily.PANE: "bars",
    ShapeFamily.STAIRS: "stairs",
    ShapeFamily.DOOR: "door",
}

CROSS_CHECK: Final[Mapping[ShapeFamily, frozenset[str]]] = {
    ShapeFamily.STAIRS: frozenset({"stair", "weathering_copper_stair"}),
    ShapeFamily.SLAB: frozenset({"slab", "weathering_copper_slab"}),
    ShapeFamily.FENCE: frozenset({"fence"}),
    ShapeFamily.WALL: frozenset({"wall"}),
    ShapeFamily.PANE: frozenset({"stained_glass_pane", "iron_bars", "weathering_copper_bar"}),
    ShapeFamily.DOOR: frozenset({"door", "weathering_copper_door"}),
    ShapeFamily.TRAPDOOR: frozenset({"trapdoor", "weathering_copper_trapdoor"}),
}


class GenerationFailed(Exception):
    """The table could not be generated. The message is the one line the developer reads."""


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"Regenerate the {DROP} block table.")
    parser.add_argument(
        "--jar",
        type=Path,
        default=None,
        help="Use this local server jar instead of downloading the one Mojang publishes.",
    )
    parser.add_argument(
        "--keep",
        type=Path,
        default=None,
        help="Work in this directory and leave it behind, instead of a temp dir.",
    )
    arguments = parser.parse_args(argv)
    jar = cast(Path | None, arguments.jar)
    keep = cast(Path | None, arguments.keep)

    try:
        if keep is None:
            with tempfile.TemporaryDirectory(prefix="baumeister-registry-") as scratch:
                generate(Path(scratch), jar)
        else:
            keep.mkdir(parents=True, exist_ok=True)
            generate(keep, jar)
    except GenerationFailed as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


def generate(work: Path, jar: Path | None) -> None:
    server_jar, sha1 = _server_jar(work, jar)
    _run_generator(work, server_jar)
    report = _read_report(work / Path(REPORT_PATH))
    blocks = _entries(report)
    _cross_check(report, blocks)
    table = _table_path()
    _write_table(table, blocks, sha1)
    _report_counts(table, blocks)
    _run_probe(work)
    profiles, rows = _facts(work, blocks)
    facts_path = _facts_path()
    _write_facts(facts_path, profiles, rows, sha1)
    print(
        f"wrote {facts_path} with {len(rows)} blocks in {len(profiles)} profiles, "
        f"{facts_path.stat().st_size} bytes"
    )


def _server_jar(work: Path, jar: Path | None) -> tuple[Path, str]:
    if jar is not None:
        if not jar.is_file():
            raise GenerationFailed(f"{jar} is not a file; point --jar at a {DROP} server jar")
        destination = work / SERVER_JAR
        shutil.copyfile(jar, destination)
        sha1 = _sha1_of(destination)
        print(f"using the local server jar {jar}, sha1 {sha1}")
        return destination, sha1

    url, published = _published_server_jar(DROP)
    destination = work / SERVER_JAR
    print(f"downloading the {DROP} server jar from {url}")
    observed = _download(url, destination)
    if observed != published:
        raise GenerationFailed(
            f"the jar downloaded from {url} has sha1 {observed}, but the version manifest "
            f"published {published}; nothing was generated"
        )
    print(f"downloaded {destination.stat().st_size // (1 << 20)} MB, sha1 verified")
    return destination, observed


def _published_server_jar(drop: str) -> tuple[str, str]:
    index = _get_json(VERSION_MANIFEST_URL)
    versions = _field(index, "versions")
    entry_url: str | None = None
    if isinstance(versions, list):
        for entry in cast(list[object], versions):
            if _string(_field(entry, "id")) == drop:
                entry_url = _string(_field(entry, "url"))
                break
    if entry_url is None:
        raise GenerationFailed(
            f"{VERSION_MANIFEST_URL} does not publish {drop}; the pin in "
            f"src/baumeister/drop.py names a drop Mojang does not list"
        )
    release = _get_json(entry_url)
    server = _field(_field(release, "downloads"), "server")
    url = _string(_field(server, "url"))
    sha1 = _string(_field(server, "sha1"))
    if url is None or sha1 is None:
        raise GenerationFailed(f"{entry_url} names no server download for {drop}")
    return url, sha1


def _run_generator(work: Path, server_jar: Path) -> None:
    if shutil.which("docker") is None:
        raise GenerationFailed(
            "docker is not on PATH; the data generator runs in a throwaway container (ADR-023)"
        )
    command = [
        "docker",
        "run",
        "--rm",
        "--network",
        "none",
        "-v",
        f"{work.resolve()}:/work",
        "-w",
        "/work",
        "-u",
        f"{os.getuid()}:{os.getgid()}",
        "-e",
        "HOME=/work",
        DOCKER_IMAGE,
        "java",
        BUNDLER_MAIN,
        "-jar",
        server_jar.name,
        "--reports",
    ]
    print(f"running the data generator in {DOCKER_IMAGE}")
    finished = subprocess.run(command, capture_output=True, text=True, check=False)
    if finished.returncode != 0:
        tail = (finished.stderr or finished.stdout).strip().splitlines()[-5:]
        raise GenerationFailed(
            f"the data generator exited {finished.returncode}: {' / '.join(tail)}"
        )


def _run_probe(work: Path) -> None:
    """Runs `ShapeFacts.java` against the libraries and inner jar the bundler extracted into `work`
    when the report ran."""
    shutil.copyfile(PROBE_SOURCE, work / PROBE_SOURCE.name)
    jars = sorted(path.relative_to(work).as_posix() for path in (work / "libraries").rglob("*.jar"))
    inner = sorted(
        path.relative_to(work).as_posix() for path in (work / "versions").glob("*/*.jar")
    )
    if not jars or len(inner) != 1:
        raise GenerationFailed(
            f"the data generator left {len(jars)} libraries and {len(inner)} server jars in "
            f"{work}, so the shape facts probe has no classpath"
        )
    command = [
        "docker",
        "run",
        "--rm",
        "--network",
        "none",
        "-v",
        f"{work.resolve()}:/work",
        "-w",
        "/work",
        "-u",
        f"{os.getuid()}:{os.getgid()}",
        "-e",
        "HOME=/work",
        PROBE_IMAGE,
        "java",
        "-cp",
        ":".join([*jars, *inner]),
        f"/work/{PROBE_SOURCE.name}",
        PROBE_OUTPUT,
    ]
    print(f"running the shape facts probe in {PROBE_IMAGE}")
    finished = subprocess.run(command, capture_output=True, text=True, check=False)
    if finished.returncode != 0:
        tail = (finished.stderr or finished.stdout).strip().splitlines()[-5:]
        raise GenerationFailed(
            f"the shape facts probe exited {finished.returncode}: {' / '.join(tail)}"
        )


def _facts(
    work: Path, blocks: Mapping[str, Mapping[str, object]]
) -> tuple[list[dict[str, object]], dict[str, dict[str, object]]]:
    classes, states = _read_probe(work / PROBE_OUTPUT, blocks)
    tags = _tags(work)
    rows: dict[str, dict[str, object]] = {}
    profiles: list[dict[str, object]] = []
    profile_index: dict[str, int] = {}
    problems: list[str] = []
    for name in blocks:
        kinds = _kinds(name, classes[name], tags)
        family = ShapeFamily(cast(str, blocks[name]["family"]))
        expected = KIND_OF_FAMILY.get(family)
        for kind in KIND_OF_FAMILY.values():
            if (kind in kinds) != (kind == expected):
                problems.append(f"{name} is {family} by signature but kinds say {sorted(kinds)}")
                break
        if ("wall" in kinds) != ("wall_block" in classes[name]):
            problems.append(f"{name} disagrees between the walls tag and the WallBlock class")
        properties = cast(Mapping[str, Sequence[str]], blocks[name]["properties"])
        profile = _profile(name, properties, states[name])
        encoded = json.dumps(profile, separators=COMPACT)
        if encoded not in profile_index:
            profile_index[encoded] = len(profiles)
            profiles.append(profile)
        rows[name] = {"profile": profile_index[encoded], "kinds": sorted(kinds)}
    if problems:
        raise GenerationFailed(
            f"the shape facts disagree with the block table on {len(problems)} blocks, so no "
            "facts table was written: " + "; ".join(problems)
        )
    return profiles, rows


def _read_probe(
    path: Path, blocks: Mapping[str, Mapping[str, object]]
) -> tuple[dict[str, list[str]], dict[str, dict[tuple[tuple[str, str], ...], int]]]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise GenerationFailed(f"the shape facts probe wrote no {PROBE_OUTPUT}: {error}") from error
    classes: dict[str, list[str]] = {}
    states: dict[str, dict[tuple[tuple[str, str], ...], int]] = {}
    for line in lines:
        row = json.loads(line)
        name = cast(str, row["block"])
        if "classes" in row:
            classes[name] = cast(list[str], row["classes"])
            states[name] = {}
            continue
        values = cast(dict[str, str], row["properties"])
        states[name][tuple(sorted(values.items()))] = cast(int, row["facts"])
    if set(classes) != set(blocks):
        raise GenerationFailed(
            f"the shape facts probe saw {len(classes)} blocks and the report {len(blocks)}; "
            f"they differ on {sorted(set(classes) ^ set(blocks))[:5]}"
        )
    for name, entry in blocks.items():
        properties = cast(Mapping[str, Sequence[str]], entry["properties"])
        expected = 1
        for values in properties.values():
            expected *= len(values)
        if len(states[name]) != expected:
            raise GenerationFailed(
                f"the shape facts probe saw {len(states[name])} states of {name}, "
                f"the report declares {expected}"
            )
    return classes, states


def _tags(work: Path) -> dict[str, frozenset[str]]:
    inner = sorted((work / "versions").glob("*/*.jar"))
    raw: dict[str, list[object]] = {}
    with zipfile.ZipFile(inner[0]) as jar:
        for member in jar.namelist():
            if member.startswith(TAGS_ROOT) and member.endswith(".json"):
                tag = "minecraft:" + member[len(TAGS_ROOT) : -len(".json")]
                raw[tag] = cast(list[object], json.loads(jar.read(member))["values"])
    resolved: dict[str, frozenset[str]] = {}

    def resolve(tag: str, seen: tuple[str, ...]) -> frozenset[str]:
        if tag in resolved:
            return resolved[tag]
        if tag in seen or tag not in raw:
            raise GenerationFailed(f"the block tag {tag} is missing or refers to itself")
        members: set[str] = set()
        for value in raw[tag]:
            required = True
            if isinstance(value, dict):
                entry = cast(dict[str, object], value)
                required = entry.get("required", True) is True
                value = entry["id"]
            text = cast(str, value)
            if text.startswith("#"):
                if required or text[1:] in raw:
                    members |= resolve(text[1:], (*seen, tag))
            else:
                members.add(text)
        resolved[tag] = frozenset(members)
        return resolved[tag]

    for tag in raw:
        resolve(tag, ())
    return resolved


def _kinds(name: str, classes: Iterable[str], tags: Mapping[str, frozenset[str]]) -> set[str]:
    found = set(classes)
    kinds: set[str] = set()
    if "leaves" in found or name in EXCEPTION_BLOCKS or name in tags["minecraft:shulker_boxes"]:
        kinds.add("connection_exception")
    for kind, tag in (
        ("fence", "minecraft:fences"),
        ("wooden_fence", "minecraft:wooden_fences"),
        ("wall", "minecraft:walls"),
        ("wall_post_override", "minecraft:wall_post_override"),
    ):
        if name in tags[tag]:
            kinds.add(kind)
    kinds.update(found & {"bars", "fence_gate", "stairs", "door"})
    return kinds


def _profile(
    name: str,
    properties: Mapping[str, Sequence[str]],
    states: Mapping[tuple[tuple[str, str], ...], int],
) -> dict[str, object]:
    """The smallest sorted set of property keys the facts are a function of, and the facts keyed
    by those properties' values joined with a comma."""
    keys = sorted(properties)
    for size in range(len(keys) + 1):
        for chosen in combinations(keys, size):
            table: dict[str, int] = {}
            consistent = True
            for state, bits in states.items():
                values = dict(state)
                key = ",".join(values[k] for k in chosen)
                if table.setdefault(key, bits) != bits:
                    consistent = False
                    break
            if consistent:
                return {"keys": list(chosen), "facts": dict(sorted(table.items()))}
    raise GenerationFailed(f"the shape facts of {name} are not a function of its properties")


def _facts_path() -> Path:
    root = Path(__file__).resolve().parent.parent
    directory = root / FACTS_DIR
    directory.mkdir(parents=True, exist_ok=True)
    return directory / f"{DROP}.json"


def _write_facts(
    path: Path,
    profiles: Sequence[Mapping[str, object]],
    rows: Mapping[str, Mapping[str, object]],
    sha1: str,
) -> None:
    lines = [
        "{",
        f'  "schema": {FACTS_SCHEMA},',
        f'  "drop": {json.dumps(DROP)},',
        f'  "data_version": {DATA_VERSION},',
        f'  "source": {{"server_jar_sha1": {json.dumps(sha1)}}},',
        f'  "bits": {json.dumps(list(FACT_BITS), separators=COMPACT)},',
        '  "profiles": [',
    ]
    lines.extend(
        f"    {json.dumps(profile, separators=COMPACT)}{',' if index < len(profiles) - 1 else ''}"
        for index, profile in enumerate(profiles)
    )
    lines.extend(["  ],", '  "blocks": {'])
    names = list(rows)
    lines.extend(
        f"    {json.dumps(name)}: {json.dumps(rows[name], separators=COMPACT)}"
        f"{',' if index < len(names) - 1 else ''}"
        for index, name in enumerate(names)
    )
    lines.extend(["  }", "}"])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _read_report(path: Path) -> Mapping[str, object]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise GenerationFailed(f"the generator wrote no {REPORT_PATH}: {error}") from error
    except ValueError as error:
        raise GenerationFailed(f"{REPORT_PATH} is not readable JSON: {error}") from error
    if not isinstance(payload, dict):
        raise GenerationFailed(f"{REPORT_PATH} is not a JSON object of blocks")
    return cast(Mapping[str, object], payload)


def _entries(report: Mapping[str, object]) -> dict[str, dict[str, object]]:
    entries: dict[str, dict[str, object]] = {}
    for name in sorted(report):
        properties = _properties_of(name, _field(report[name], "properties"))
        default = _default_of(name, _field(report[name], "states"), properties)
        entries[name] = {
            "properties": properties,
            "default": default,
            "family": str(family_of(name, properties)),
        }
    return entries


def _properties_of(name: str, payload: object) -> dict[str, list[str]]:
    if payload is None:
        return {}
    if not isinstance(payload, dict):
        raise GenerationFailed(f"{name} declares properties that are not an object")
    properties: dict[str, list[str]] = {}
    for key in sorted(cast(dict[str, object], payload)):
        values = cast(dict[str, object], payload)[key]
        if not isinstance(values, list) or not all(
            isinstance(value, str) for value in cast(list[object], values)
        ):
            raise GenerationFailed(f"{name} declares {key} with values that are not strings")
        properties[key] = cast(list[str], values)
    return properties


def _default_of(
    name: str, payload: object, properties: Mapping[str, Sequence[str]]
) -> dict[str, str]:
    if not isinstance(payload, list):
        raise GenerationFailed(f"{name} declares no states")
    defaults = [state for state in cast(list[object], payload) if _field(state, "default") is True]
    if len(defaults) != 1:
        raise GenerationFailed(f"{name} has {len(defaults)} default states, expected exactly one")
    declared = _field(defaults[0], "properties")
    values: dict[str, str] = {}
    if declared is not None:
        if not isinstance(declared, dict):
            raise GenerationFailed(
                f"{name}'s default state carries properties that are not an object"
            )
        for key in sorted(cast(dict[str, object], declared)):
            value = cast(dict[str, object], declared)[key]
            if not isinstance(value, str):
                raise GenerationFailed(f"{name}'s default state sets {key} to a non-string")
            values[key] = value
    if set(values) != set(properties):
        raise GenerationFailed(
            f"{name}'s default state sets {sorted(values)}, but the block declares "
            f"{sorted(properties)}"
        )
    for key, value in values.items():
        if value not in properties[key]:
            raise GenerationFailed(
                f"{name}'s default sets {key}={value}, which is not one of {list(properties[key])}"
            )
    return values


def _cross_check(report: Mapping[str, object], blocks: Mapping[str, Mapping[str, object]]) -> None:
    """Fails generation when the game's own classifier disagrees with the property signature.

    The signature is the source of truth (ADR-023); this is the guard that would have caught the
    copper bars, and the one that will name a new drop's new family before the table is committed.
    """
    disagreements: list[str] = []
    for name, entry in blocks.items():
        family = ShapeFamily(cast(str, entry["family"]))
        accepted = CROSS_CHECK.get(family)
        if accepted is None:
            continue
        declared = _string(_field(_field(report[name], "definition"), "type")) or ""
        if declared.rpartition(":")[2] not in accepted:
            disagreements.append(f"{name} is {family} by signature but {declared} by definition")
    if disagreements:
        raise GenerationFailed(
            "the property signature and the report's definition type disagree on "
            f"{len(disagreements)} blocks, so no table was written: " + "; ".join(disagreements)
        )


def _table_path() -> Path:
    root = Path(__file__).resolve().parent.parent
    directory = root / TABLE_DIR
    directory.mkdir(parents=True, exist_ok=True)
    return directory / f"{DROP}.json"


def _write_table(path: Path, blocks: Mapping[str, Mapping[str, object]], sha1: str) -> None:
    lines = [
        "{",
        f'  "schema": {TABLE_SCHEMA},',
        f'  "drop": {json.dumps(DROP)},',
        f'  "data_version": {DATA_VERSION},',
        '  "source": {',
        f'    "report": {json.dumps(REPORT_PATH)},',
        f'    "server_jar_sha1": {json.dumps(sha1)}',
        "  },",
        '  "blocks": {',
    ]
    rows = [
        f"    {json.dumps(name)}: {json.dumps(entry, separators=(', ', ': '))}"
        for name, entry in blocks.items()
    ]
    lines.extend(f"{row}," for row in rows[:-1])
    lines.append(rows[-1])
    lines.extend(["  }", "}"])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _report_counts(path: Path, blocks: Mapping[str, Mapping[str, object]]) -> None:
    counts = Counter(cast(str, entry["family"]) for entry in blocks.values())
    print(f"wrote {path} with {len(blocks)} blocks, {path.stat().st_size} bytes")
    for family, count in counts.most_common():
        print(f"  {family}: {count}")


def _sha1_of(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as stream:
        while chunk := stream.read(CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def _download(url: str, destination: Path) -> str:
    digest = hashlib.sha1()
    try:
        with (
            urllib.request.urlopen(_request(url), timeout=REQUEST_TIMEOUT) as body,
            destination.open("wb") as sink,
        ):
            while chunk := body.read(CHUNK_BYTES):
                digest.update(chunk)
                sink.write(chunk)
    except OSError as error:
        raise GenerationFailed(f"cannot download {url}: {error}") from error
    return digest.hexdigest()


def _request(url: str) -> urllib.request.Request:
    return urllib.request.Request(url, headers={"User-Agent": USER_AGENT})


def _get_json(url: str) -> object:
    try:
        with urllib.request.urlopen(_request(url), timeout=REQUEST_TIMEOUT) as response:
            payload = cast(bytes, response.read())
    except OSError as error:
        raise GenerationFailed(f"cannot reach {url}: {error}") from error
    try:
        return json.loads(payload)
    except (UnicodeDecodeError, ValueError) as error:
        raise GenerationFailed(f"{url} did not answer with JSON") from error


def _field(payload: object, key: str) -> object:
    if not isinstance(payload, dict):
        return None
    return cast(dict[str, object], payload).get(key)


def _string(value: object) -> str | None:
    return value if isinstance(value, str) else None


if __name__ == "__main__":
    raise SystemExit(main())
