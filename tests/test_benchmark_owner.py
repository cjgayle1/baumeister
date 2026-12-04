"""The owner's records in `benchmarks/owner.py`: the sitting, its key and the answers."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any, Final

import pytest

from benchmarks import judge
from benchmarks.owner import (
    NOTE_LIMIT,
    OWNER_DIR,
    SITTING_FILE,
    Sitting,
    SittingBuild,
    SittingExists,
    SittingItem,
    SittingUnreadable,
    pairwise_sitting_dir,
    parse_pair_form,
    parse_score_form,
    read_answers,
    read_sitting,
    same_sitting,
    score_sitting_dir,
    write_answer,
    write_sitting,
)

SET_A: Final = "2026-09-24-p4-baseline"
SET_B: Final = "2026-10-01-p4-skill"
KEYS: Final = [key for key, _ in judge.LINES]


def build(set_name: str, prompt_id: str) -> SittingBuild:
    return SittingBuild(
        set=set_name,
        id=prompt_id,
        run=f"20260924-104501-{prompt_id}",
        schematic_sha256=f"{set_name}-{prompt_id}".encode().hex()[:64].ljust(64, "0"),
    )


def score_sitting(root: Path) -> Sitting:
    return Sitting(
        kind="score",
        name="calibration",
        token="a" * 32,
        sets=(SET_A,),
        anchors_source="docs/09-evaluation.md",
        anchors_sha256="0af5" + "0" * 60,
        seed=None,
        items=tuple(
            SittingItem(
                item=number,
                id=prompt_id,
                prompt=f"a {prompt_id}",
                builds={"build": build(SET_A, prompt_id)},
                left=None,
            )
            for number, prompt_id in enumerate(["stone-cottage", "chapel"], start=1)
        ),
        skipped=(),
        directory=score_sitting_dir(root, SET_A, "calibration"),
    )


def pair_sitting(root: Path) -> Sitting:
    return Sitting(
        kind="pairwise",
        name="gate",
        token="b" * 32,
        sets=(SET_A, SET_B),
        anchors_source="docs/09-evaluation.md",
        anchors_sha256="0af5" + "0" * 60,
        seed=7,
        items=(
            SittingItem(
                item=1,
                id="stone-cottage",
                prompt="a stone cottage",
                builds={
                    "first": build(SET_A, "stone-cottage"),
                    "second": build(SET_B, "stone-cottage"),
                },
                left="second",
            ),
        ),
        skipped=(("chapel", "the second set did not deliver chapel"),),
        directory=pairwise_sitting_dir(root, SET_A, SET_B, "gate"),
    )


def test_the_sitting_directories_sit_beside_the_judges(tmp_path: Path) -> None:
    assert score_sitting_dir(tmp_path, SET_A, "s") == tmp_path / SET_A / "owner" / "s"
    assert pairwise_sitting_dir(tmp_path, SET_A, SET_B, "s") == (
        tmp_path / "pairwise" / f"{SET_A}--{SET_B}" / "owner" / "s"
    )


def test_the_owner_directory_is_a_label_the_judge_refuses() -> None:
    assert OWNER_DIR in judge.RESERVED_LABELS


MAKERS: Final[list[Callable[[Path], Sitting]]] = [score_sitting, pair_sitting]


@pytest.mark.parametrize("make", MAKERS)
def test_a_sitting_round_trips_field_for_field(
    tmp_path: Path, make: Callable[[Path], Sitting]
) -> None:
    sitting = make(tmp_path)
    write_sitting(sitting)
    assert read_sitting(sitting.directory) == sitting
    record = json.loads((sitting.directory / SITTING_FILE).read_text(encoding="utf-8"))
    assert "written_at" in record
    assert "commit" in record
    with pytest.raises(SittingExists):
        write_sitting(sitting)


def test_a_pairwise_pick_resolves_through_the_key(tmp_path: Path) -> None:
    item = pair_sitting(tmp_path).items[0]
    assert item.on("left").set == SET_B
    assert item.on("right").set == SET_A
    assert replace(item, left="first").on("left").set == SET_A


def test_same_sitting_names_what_changed_and_ignores_the_token(tmp_path: Path) -> None:
    sitting = pair_sitting(tmp_path)
    assert same_sitting(sitting, replace(sitting, token="c" * 32)) is None
    assert "sets" in str(same_sitting(sitting, replace(sitting, sets=(SET_B, SET_A))))
    assert "ids" in str(same_sitting(sitting, replace(sitting, items=())))
    assert "seed" in str(same_sitting(sitting, replace(sitting, seed=8)))
    assert "anchors" in str(same_sitting(sitting, replace(sitting, anchors_sha256="1" * 64)))
    flipped = replace(sitting, items=(replace(sitting.items[0], left="first"),))
    assert "left" in str(same_sitting(sitting, flipped))
    other = replace(
        sitting.items[0], builds={**sitting.items[0].builds, "first": build(SET_A, "x")}
    )
    assert "build changed" in str(same_sitting(sitting, replace(sitting, items=(other,))))


CHANGES: Final[list[tuple[Callable[[dict[str, Any]], object], str]]] = [
    (lambda record: record.pop("token"), "token"),
    (lambda record: record.update(kind="vote"), "kind"),
    (lambda record: record["items"][0].pop("prompt"), "prompt"),
    (lambda record: record["items"][0].update(left="middle"), "left"),
    (lambda record: record.update(seed="7"), "seed"),
    (lambda record: record["anchors"].pop("sha256"), "sha256"),
]


@pytest.mark.parametrize(("change", "names"), CHANGES)
def test_read_sitting_names_a_bad_field(
    tmp_path: Path, change: Callable[[dict[str, Any]], object], names: str
) -> None:
    sitting = pair_sitting(tmp_path)
    write_sitting(sitting)
    path = sitting.directory / SITTING_FILE
    record = json.loads(path.read_text(encoding="utf-8"))
    change(record)
    path.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(SittingUnreadable, match=names):
        read_sitting(sitting.directory)


def test_read_sitting_on_a_missing_record_says_so(tmp_path: Path) -> None:
    with pytest.raises(SittingUnreadable, match="does not exist"):
        read_sitting(tmp_path)


def form(**overrides: list[str]) -> dict[str, list[str]]:
    fields = {key: [str(number % 5 + 1)] for number, key in enumerate(KEYS)}
    fields.update(overrides)
    return {key: value for key, value in fields.items() if value != ["-"]}


def test_eight_scores_without_notes_parse() -> None:
    parsed = parse_score_form(form())
    assert parsed == {
        "scores": {key: {"score": number % 5 + 1, "note": None} for number, key in enumerate(KEYS)},
        "comment": None,
    }


def test_notes_and_a_comment_are_kept_stripped_and_empty_ones_are_null() -> None:
    parsed = parse_score_form(
        form(**{"roof-note": ["  too flat  "], "massing-note": [""], "comment": [" good "]})
    )
    assert isinstance(parsed, dict)
    scores = parsed["scores"]
    assert isinstance(scores, dict)
    assert scores["roof"] == {"score": 4, "note": "too flat"}
    assert scores["massing"] == {"score": 1, "note": None}
    assert parsed["comment"] == "good"


def test_every_missing_line_is_named() -> None:
    problems = parse_score_form({"massing": ["3"]})
    assert isinstance(problems, list)
    assert len(problems) == 7
    for _, title in judge.LINES[1:]:
        assert f"{title}: choose a score from 1 to 5" in problems


@pytest.mark.parametrize("value", [["0"], ["6"], ["3.5"], [""], ["three"]])
def test_a_score_outside_the_scale_is_refused(value: list[str]) -> None:
    assert parse_score_form(form(roof=value)) == ["Roof: choose a score from 1 to 5"]


def test_two_values_for_one_line_an_unknown_field_and_a_long_note_are_named() -> None:
    problems = parse_score_form(
        form(roof=["3", "4"], extra=["x"], **{"palette-note": ["x" * (NOTE_LIMIT + 1)]})
    )
    assert problems == [
        "extra is not a field of this form",
        f"the note for Palette is over {NOTE_LIMIT} characters",
        "roof was sent 2 times",
    ]
    assert parse_score_form(form(comment=["x" * (NOTE_LIMIT + 1)])) == [
        f"the comment is over {NOTE_LIMIT} characters"
    ]


def test_a_pair_form_takes_left_or_right_and_nothing_else() -> None:
    assert parse_pair_form({"pick": ["left"]}) == {"pick": "left", "note": None}
    assert parse_pair_form({"pick": ["right"], "note": [" closer "]}) == {
        "pick": "right",
        "note": "closer",
    }
    assert parse_pair_form({}) == ["choose left or right"]
    assert parse_pair_form({"pick": ["first"]}) == ["choose left or right"]
    assert parse_pair_form({"pick": ["tie"]}) == ["choose left or right"]
    assert parse_pair_form({"pick": ["left", "right"]}) == ["pick was sent 2 times"]
    assert parse_pair_form({"pick": ["left"], "set": ["x"]}) == ["set is not a field of this form"]


def test_a_score_answer_is_written_whole_and_replaced_by_a_second(tmp_path: Path) -> None:
    sitting = score_sitting(tmp_path)
    write_sitting(sitting)
    parsed = parse_score_form(form())
    assert isinstance(parsed, dict)
    path = write_answer(sitting, sitting.items[0], parsed)
    assert path == sitting.directory / "answers" / "stone-cottage.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    assert list(record) == [
        "schema",
        "kind",
        "sitting",
        "item",
        "set",
        "id",
        "prompt",
        "build",
        "anchors",
        "scores",
        "comment",
        "submitted_at",
    ]
    assert (record["schema"], record["kind"], record["sitting"], record["item"]) == (
        1,
        "score",
        "calibration",
        1,
    )
    assert (record["set"], record["id"], record["prompt"]) == (
        SET_A,
        "stone-cottage",
        "a stone-cottage",
    )
    assert record["build"] == {
        "run": "20260924-104501-stone-cottage",
        "schematic_sha256": sitting.items[0].builds["build"].schematic_sha256,
    }
    assert record["anchors"] == {"source": "docs/09-evaluation.md", "sha256": "0af5" + "0" * 60}
    assert list(record["scores"]) == KEYS
    again = parse_score_form(form(massing=["5"]))
    assert isinstance(again, dict)
    write_answer(sitting, sitting.items[0], again)
    assert json.loads(path.read_text(encoding="utf-8"))["scores"]["massing"]["score"] == 5
    assert sorted(item.name for item in path.parent.iterdir()) == ["stone-cottage.json"]


def test_a_pair_answer_records_the_pick_and_no_set(tmp_path: Path) -> None:
    sitting = pair_sitting(tmp_path)
    write_answer(sitting, sitting.items[0], {"pick": "left", "note": None})
    path = sitting.directory / "answers" / "stone-cottage.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["pick"] == "left"
    assert list(record) == [
        "schema",
        "kind",
        "sitting",
        "item",
        "id",
        "prompt",
        "pick",
        "note",
        "submitted_at",
    ]
    text = path.read_text(encoding="utf-8")
    assert SET_A not in text
    assert SET_B not in text


def test_read_answers_sorts_by_id_and_skips_what_is_not_json(tmp_path: Path) -> None:
    sitting = score_sitting(tmp_path)
    parsed = parse_score_form(form())
    assert isinstance(parsed, dict)
    write_answer(sitting, sitting.items[0], parsed)
    write_answer(sitting, sitting.items[1], parsed)
    (sitting.directory / "answers" / "broken.json").write_text("{", encoding="utf-8")
    assert [answer["id"] for answer in read_answers(sitting.directory)] == [
        "chapel",
        "stone-cottage",
    ]
    assert read_answers(tmp_path / "nowhere") == []
