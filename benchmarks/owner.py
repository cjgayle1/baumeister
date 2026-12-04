"""The owner's records: a sitting, its key, and the answers the owner's pages send back (P5 D8).

A scoring sitting lives at `<results-root>/<set>/owner/<sitting>/`, beside the judge's labels
under `<set>/judge/`; a pairwise sitting at `<results-root>/pairwise/<first>--<second>/owner/
<sitting>/`, beside the judge's pairwise labels. Each holds `sitting.json`, the record (and for a
pair, the key saying which side of each page is which set), and `answers/<id>.json`, one per
answered build or pair. Nothing here writes HTML or speaks HTTP: `pages.py` and `sitting.py` do,
and `report.py` reads these records back.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal, cast

from benchmarks.judge import CHECKOUT, LINES, PAIRWISE_DIR, SCORE_MAX, SCORE_MIN
from benchmarks.session import ENCODING, git, now, read_object

OWNER_DIR: Final = "owner"
SITTING_FILE: Final = "sitting.json"
ANSWERS_DIR: Final = "answers"
OWNER_SCHEMA: Final = 1
NOTE_LIMIT: Final = 2000
SITTING_PATTERN: Final = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
KINDS: Final = ("score", "pairwise")
SIDES: Final = ("first", "second")
PICKS: Final = ("left", "right")
SCORE_BUILD: Final = "build"
COMMENT_FIELD: Final = "comment"
NOTE_FIELD: Final = "note"
PICK_FIELD: Final = "pick"
NOTE_SUFFIX: Final = "-note"

Kind = Literal["score", "pairwise"]
Side = Literal["first", "second"]
Pick = Literal["left", "right"]


class SittingUnreadable(Exception):
    """sitting.json is missing, not JSON, or lacks a field; the message names it."""


class SittingExists(Exception):
    """A sitting directory already holds its record, which is never overwritten (PD5)."""


@dataclass(frozen=True)
class SittingBuild:
    set: str
    id: str
    run: str
    schematic_sha256: str


@dataclass(frozen=True)
class SittingItem:
    item: int
    """1-based; the page's URL segment."""
    id: str
    prompt: str
    builds: Mapping[str, SittingBuild]
    """A score: {"build": ...}; a pair: {"first": ..., "second": ...}."""
    left: Side | None
    """A pair only: which set's build the page shows on the left. The key."""

    def on(self, pick: Pick) -> SittingBuild:
        """The build a pairwise pick names, resolved through the key."""
        if self.left is None:
            raise ValueError(f"item {self.item} is not a pair")
        right: Side = "second" if self.left == "first" else "first"
        return self.builds[self.left if pick == "left" else right]


@dataclass(frozen=True)
class Sitting:
    kind: Kind
    name: str
    token: str
    """secrets.token_hex(16); matches the pages directory's marker."""
    sets: tuple[str, ...]
    """A score: (set,); a pair: (first, second)."""
    anchors_source: str
    anchors_sha256: str
    seed: int | None
    """A pair only: what drew the left sides."""
    items: tuple[SittingItem, ...]
    skipped: tuple[tuple[str, str], ...]
    """(id, reason): a pair with a side not delivered."""
    directory: Path
    """Where sitting.json lives; not serialised."""

    def item(self, number: int) -> SittingItem | None:
        return next((each for each in self.items if each.item == number), None)


def score_sitting_dir(results_root: Path, set_name: str, sitting: str) -> Path:
    return results_root / set_name / OWNER_DIR / sitting


def pairwise_sitting_dir(results_root: Path, first: str, second: str, sitting: str) -> Path:
    return results_root / PAIRWISE_DIR / f"{first}--{second}" / OWNER_DIR / sitting


def _build_dict(build: SittingBuild) -> dict[str, object]:
    return {
        "set": build.set,
        "id": build.id,
        "run": build.run,
        "schematic_sha256": build.schematic_sha256,
    }


def sitting_dict(sitting: Sitting) -> dict[str, object]:
    return {
        "schema": OWNER_SCHEMA,
        "kind": sitting.kind,
        "name": sitting.name,
        "token": sitting.token,
        "sets": list(sitting.sets),
        "anchors": {"source": sitting.anchors_source, "sha256": sitting.anchors_sha256},
        "seed": sitting.seed,
        "items": [
            {
                "item": item.item,
                "id": item.id,
                "prompt": item.prompt,
                "builds": {side: _build_dict(build) for side, build in item.builds.items()},
                "left": item.left,
            }
            for item in sitting.items
        ],
        "skipped": [{"id": prompt_id, "reason": reason} for prompt_id, reason in sitting.skipped],
    }


def write_sitting(sitting: Sitting) -> None:
    """Write `sitting.json` with when and at which commit; refuse when one is there."""
    path = sitting.directory / SITTING_FILE
    if path.exists():
        raise SittingExists(f"{path} already exists; a sitting is fixed once written")
    sitting.directory.mkdir(parents=True, exist_ok=True)
    record = {
        **sitting_dict(sitting),
        "written_at": now(),
        "commit": git(CHECKOUT, "rev-parse", "HEAD"),
    }
    _write_atomically(path, record)


def _string(record: Mapping[str, object], key: str, where: str) -> str:
    value = record.get(key)
    if not isinstance(value, str):
        raise SittingUnreadable(f"{where}{key} is not a string")
    return value


def _integer(record: Mapping[str, object], key: str, where: str) -> int:
    value = record.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise SittingUnreadable(f"{where}{key} is not an integer")
    return value


def _object(value: object, where: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise SittingUnreadable(f"{where} is not an object")
    return cast(dict[str, object], value)


def _list(record: Mapping[str, object], key: str, where: str) -> list[object]:
    value = record.get(key)
    if not isinstance(value, list):
        raise SittingUnreadable(f"{where}{key} is not a list")
    return cast(list[object], value)


def _read_build(value: object, where: str) -> SittingBuild:
    record = _object(value, where)
    return SittingBuild(
        set=_string(record, "set", f"{where}."),
        id=_string(record, "id", f"{where}."),
        run=_string(record, "run", f"{where}."),
        schematic_sha256=_string(record, "schematic_sha256", f"{where}."),
    )


def _read_item(value: object, kind: Kind, where: str) -> SittingItem:
    record = _object(value, where)
    builds = _object(record.get("builds"), f"{where}.builds")
    wanted = SIDES if kind == "pairwise" else (SCORE_BUILD,)
    if sorted(builds) != sorted(wanted):
        raise SittingUnreadable(f"{where}.builds must hold {', '.join(wanted)}")
    left = record.get("left")
    if kind == "pairwise" and left not in SIDES:
        raise SittingUnreadable(f"{where}.left is not first or second")
    if kind == "score" and left is not None:
        raise SittingUnreadable(f"{where}.left must be null in a scoring sitting")
    return SittingItem(
        item=_integer(record, "item", f"{where}."),
        id=_string(record, "id", f"{where}."),
        prompt=_string(record, "prompt", f"{where}."),
        builds={side: _read_build(builds[side], f"{where}.builds.{side}") for side in wanted},
        left=cast(Side | None, left),
    )


def read_sitting(directory: Path) -> Sitting:
    path = directory / SITTING_FILE
    if not path.is_file():
        raise SittingUnreadable(f"{path} does not exist")
    record = read_object(path)
    if record is None:
        raise SittingUnreadable(f"{path} is not a JSON object")
    where = f"{path}: "
    schema = record.get("schema")
    if schema != OWNER_SCHEMA:
        raise SittingUnreadable(f"{where}schema is {schema!r}, not {OWNER_SCHEMA}")
    found = record.get("kind")
    if found not in KINDS:
        raise SittingUnreadable(f"{where}kind is {found!r}, not score or pairwise")
    kind: Kind = found
    sets = _list(record, "sets", where)
    names = [name for name in sets if isinstance(name, str)]
    if len(names) != len(sets) or len(names) != (2 if kind == "pairwise" else 1):
        raise SittingUnreadable(f"{where}sets does not name the sitting's sets")
    anchors = _object(record.get("anchors"), f"{where}anchors")
    seed = _integer(record, "seed", where) if kind == "pairwise" else None
    skipped: list[tuple[str, str]] = []
    for number, entry in enumerate(_list(record, "skipped", where)):
        each = _object(entry, f"{where}skipped[{number}]")
        skipped.append(
            (
                _string(each, "id", f"{where}skipped[{number}]."),
                _string(each, "reason", f"{where}skipped[{number}]."),
            )
        )
    return Sitting(
        kind=kind,
        name=_string(record, "name", where),
        token=_string(record, "token", where),
        sets=tuple(names),
        anchors_source=_string(anchors, "source", f"{where}anchors."),
        anchors_sha256=_string(anchors, "sha256", f"{where}anchors."),
        seed=seed,
        items=tuple(
            _read_item(entry, kind, f"{where}items[{number}]")
            for number, entry in enumerate(_list(record, "items", where))
        ),
        skipped=tuple(skipped),
        directory=directory,
    )


def same_sitting(recorded: Sitting, wanted: Sitting) -> str | None:
    """What differs between the record and the sitting asked for, ignoring the token."""
    if recorded.kind != wanted.kind:
        return f"the kind is {recorded.kind}, not {wanted.kind}"
    if recorded.sets != wanted.sets:
        return f"the sets are {', '.join(recorded.sets)}, not {', '.join(wanted.sets)}"
    recorded_ids = [item.id for item in recorded.items]
    wanted_ids = [item.id for item in wanted.items]
    if recorded_ids != wanted_ids:
        return f"the ids are {', '.join(recorded_ids)}, not {', '.join(wanted_ids)}"
    if recorded.seed != wanted.seed:
        return f"the seed is {recorded.seed}, not {wanted.seed}"
    if recorded.anchors_sha256 != wanted.anchors_sha256:
        return (
            f"the anchors' sha256 is {recorded.anchors_sha256[:12]}, "
            f"not {wanted.anchors_sha256[:12]}"
        )
    for before, after in zip(recorded.items, wanted.items, strict=True):
        if before.builds != after.builds:
            return f"{before.id}'s build changed since the sitting was written"
        if before.left != after.left:
            return f"{before.id}'s left side is {before.left}, not {after.left}"
    if recorded.skipped != wanted.skipped:
        return "the skipped prompts differ"
    return None


def _single(fields: Mapping[str, list[str]], key: str, problems: list[str]) -> str | None:
    values = fields.get(key, [])
    if len(values) > 1:
        problems.append(f"{key} was sent {len(values)} times")
        return None
    return values[0] if values else None


def _note(fields: Mapping[str, list[str]], key: str, what: str, problems: list[str]) -> str | None:
    value = _single(fields, key, problems)
    if value is None:
        return None
    value = value.strip()
    if len(value) > NOTE_LIMIT:
        problems.append(f"{what} is over {NOTE_LIMIT} characters")
        return None
    return value or None


def _unknown(fields: Mapping[str, list[str]], known: Sequence[str], problems: list[str]) -> None:
    problems += [f"{key} is not a field of this form" for key in sorted(fields) if key not in known]


def parse_score_form(fields: Mapping[str, list[str]]) -> dict[str, object] | list[str]:
    """The scores, notes and comment of a scoring form, or every problem with it in words.

    `fields` is what `urllib.parse.parse_qs` returns, with blank values kept.
    """
    problems: list[str] = []
    known = [
        *(key for key, _ in LINES),
        *(f"{key}{NOTE_SUFFIX}" for key, _ in LINES),
        COMMENT_FIELD,
    ]
    _unknown(fields, known, problems)
    scores: dict[str, object] = {}
    allowed = [str(score) for score in range(SCORE_MIN, SCORE_MAX + 1)]
    for key, title in LINES:
        value = _single(fields, key, problems)
        if key in fields and value is None:
            continue
        if value not in allowed:
            problems.append(f"{title}: choose a score from {SCORE_MIN} to {SCORE_MAX}")
            continue
        note = _note(fields, f"{key}{NOTE_SUFFIX}", f"the note for {title}", problems)
        scores[key] = {"score": int(value), "note": note}
    comment = _note(fields, COMMENT_FIELD, "the comment", problems)
    if problems:
        return problems
    return {"scores": scores, "comment": comment}


def parse_pair_form(fields: Mapping[str, list[str]]) -> dict[str, object] | list[str]:
    """The pick and note of a pairwise form, or every problem with it in words."""
    problems: list[str] = []
    _unknown(fields, (PICK_FIELD, NOTE_FIELD), problems)
    pick = _single(fields, PICK_FIELD, problems)
    if PICK_FIELD not in fields or (pick is not None and pick not in PICKS):
        problems.append("choose left or right")
    note = _note(fields, NOTE_FIELD, "the note", problems)
    if problems:
        return problems
    return {"pick": pick, "note": note}


def answer_record(
    sitting: Sitting, item: SittingItem, answer: Mapping[str, object]
) -> dict[str, object]:
    """The answer as written: what the record knows about the item, then the owner's act."""
    base: dict[str, object] = {
        "schema": OWNER_SCHEMA,
        "kind": sitting.kind,
        "sitting": sitting.name,
        "item": item.item,
    }
    if sitting.kind == "pairwise":
        return {
            **base,
            "id": item.id,
            "prompt": item.prompt,
            "pick": answer["pick"],
            "note": answer["note"],
            "submitted_at": now(),
        }
    build = item.builds[SCORE_BUILD]
    return {
        **base,
        "set": build.set,
        "id": item.id,
        "prompt": item.prompt,
        "build": {"run": build.run, "schematic_sha256": build.schematic_sha256},
        "anchors": {"source": sitting.anchors_source, "sha256": sitting.anchors_sha256},
        "scores": answer["scores"],
        "comment": answer["comment"],
        "submitted_at": now(),
    }


def answers_dir(directory: Path) -> Path:
    return directory / ANSWERS_DIR


def write_answer(sitting: Sitting, item: SittingItem, answer: Mapping[str, object]) -> Path:
    """Write `answers/<id>.json`, replacing an earlier answer to the same item."""
    directory = answers_dir(sitting.directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{item.id}.json"
    _write_atomically(path, answer_record(sitting, item, answer))
    return path


def _write_atomically(path: Path, value: object) -> None:
    descriptor, temporary = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(descriptor, "w", encoding=ENCODING) as stream:
            stream.write(json.dumps(value, indent=2) + "\n")
        os.replace(temporary, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temporary)
        raise


def read_answers(directory: Path) -> list[dict[str, object]]:
    """Every answer in the sitting directory, sorted by id; a file that is not JSON is skipped."""
    folder = answers_dir(directory)
    if not folder.is_dir():
        return []
    answers = [
        answer
        for path in sorted(folder.glob("*.json"))
        if not path.name.startswith(".") and (answer := read_object(path)) is not None
    ]
    return sorted(answers, key=lambda answer: str(answer.get("id")))


def answered_ids(directory: Path) -> set[str]:
    return {str(answer.get("id")) for answer in read_answers(directory)}
