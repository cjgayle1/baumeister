import json
from pathlib import Path

import pytest

from baumeister.studio import LineScore, ResultUnreadable, SetResult
from baumeister.studio.sets import is_result, read_line_scores, read_result
from studio_tree import LINES, SCORES, judgement_payload

SET = "2026-10-01-alpha"


def write(path: Path, payload: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(payload if isinstance(payload, str) else json.dumps(payload), "utf-8")
    return path


def schema_2(prompt_id: str = "stone-cottage", **extra: object) -> dict[str, object]:
    return {
        "schema": 2,
        "set": SET,
        "index": 1,
        "id": prompt_id,
        "prompt": "a stone cottage",
        "status": "delivered",
        "started_at": "2026-10-01T16:42:46-05:00",
        "finished_at": "2026-10-01T17:18:24-05:00",
        "arm": {"name": "p4-skill", "sha256": "0ef3"},
        "delivered": {"run": "20261001-170942-stone-cottage"},
        **extra,
    }


def test_both_schemas_read_into_one_shape(tmp_path: Path) -> None:
    two = write(tmp_path / "two" / "manifest.json", schema_2()).parent
    one = write(
        tmp_path / "one" / "manifest.json",
        {
            "schema": 1,
            "set": "2026-09-24-p4-baseline",
            "index": 4,
            "id": "blacksmith",
            "prompt": "a blacksmith's workshop",
            "status": "delivered",
            "started_at": "2026-09-24T14:45:42-05:00",
            "finished_at": "2026-09-24T15:18:45-05:00",
            "arm": {"name": "not read under schema 1"},
            "delivered": {"run": "20260924-150000-blacksmith"},
        },
    ).parent

    assert read_result(two) == SetResult(
        directory=two,
        schema=2,
        set=SET,
        index=1,
        id="stone-cottage",
        prompt="a stone cottage",
        status="delivered",
        arm="p4-skill",
        started_at="2026-10-01T16:42:46-05:00",
        finished_at="2026-10-01T17:18:24-05:00",
        delivered_run="20261001-170942-stone-cottage",
    )
    read = read_result(one)
    assert read is not None
    assert (read.schema, read.set, read.index, read.id, read.arm) == (
        1,
        "2026-09-24-p4-baseline",
        4,
        "blacksmith",
        None,
    )
    assert read.delivered_run == "20260924-150000-blacksmith"
    assert read.run_path == one / "run"


def test_optional_fields_of_the_wrong_type_are_none(tmp_path: Path) -> None:
    directory = write(
        tmp_path / "r" / "manifest.json",
        schema_2(arm="p4-skill", delivered={"run": 7}, started_at=None, finished_at=3),
    ).parent
    read = read_result(directory)
    assert read is not None
    assert (read.arm, read.delivered_run, read.started_at, read.finished_at) == (
        None,
        None,
        None,
        None,
    )


def test_a_run_manifest_is_not_a_result(tmp_path: Path) -> None:
    directory = write(
        tmp_path / "run" / "manifest.json",
        {"schema": 1, "prompt": "hut.py", "seed": 1, "iterations": []},
    ).parent
    assert read_result(directory) is None
    assert not is_result(directory)


def test_a_directory_with_no_manifest_is_not_a_result(tmp_path: Path) -> None:
    assert read_result(tmp_path) is None
    assert not is_result(tmp_path)


def test_unreadable_json_is_not_a_result_to_the_classifier(tmp_path: Path) -> None:
    directory = write(tmp_path / "r" / "manifest.json", "{not json").parent
    assert not is_result(directory)
    with pytest.raises(ResultUnreadable, match="not readable JSON"):
        read_result(directory)


def test_a_result_that_is_not_utf8_is_unreadable_by_name(tmp_path: Path) -> None:
    path = tmp_path / "manifest.json"
    path.write_bytes(b'{"schema": 2, "prompt": "caf\xe9"}')

    assert not is_result(tmp_path)
    with pytest.raises(ResultUnreadable, match=str(path)):
        read_result(tmp_path)


@pytest.mark.parametrize(
    "change",
    [
        {"schema": 3},
        {"schema": None},
        {"schema": True},
        {"index": "1"},
        {"index": True},
        {"prompt": None},
        {"status": 1},
    ],
)
def test_a_result_with_a_required_key_off_is_unreadable(
    tmp_path: Path, change: dict[str, object]
) -> None:
    path = write(tmp_path / "r" / "manifest.json", {**schema_2(), **change})
    with pytest.raises(ResultUnreadable, match=str(path)):
        read_result(path.parent)


def result_in(set_dir: Path) -> SetResult:
    directory = write(set_dir / "stone-cottage" / "manifest.json", schema_2()).parent
    result = read_result(directory)
    assert result is not None
    return result


def judgement_at(set_dir: Path, label: str, payload: object) -> Path:
    return write(set_dir / "judge" / label / "stone-cottage" / "judgement.json", payload)


def test_line_scores_come_back_in_stored_order_with_repeats_as_their_own_label(
    tmp_path: Path,
) -> None:
    result = result_in(tmp_path)
    delivered = "20261001-170942-stone-cottage"
    judgement_at(tmp_path, "p5-opus-repeat-1", judgement_payload(delivered))
    judgement_at(tmp_path, "p5-opus", judgement_payload(delivered))

    scores, problems = read_line_scores(tmp_path, result)

    assert problems == ()
    expected = [
        LineScore(label, position, line, score, f"the {line} line, scored {score}")
        for label in ("p5-opus", "p5-opus-repeat-1")
        for position, (line, score) in enumerate(zip(LINES, SCORES, strict=True))
    ]
    assert list(scores) == expected


def test_a_set_with_no_judge_directory_has_no_scores(tmp_path: Path) -> None:
    assert read_line_scores(tmp_path, result_in(tmp_path)) == ((), ())


def test_a_judgement_of_another_build_is_a_problem_and_no_scores(tmp_path: Path) -> None:
    result = result_in(tmp_path)
    path = judgement_at(tmp_path, "p5-opus", judgement_payload("20261001-164510-stone-cottage"))

    scores, problems = read_line_scores(tmp_path, result)

    assert scores == ()
    assert [problem.path for problem in problems] == [path]
    assert "20261001-164510-stone-cottage" in problems[0].reason


@pytest.mark.parametrize(
    ("kind", "status"), [("score", "failed"), ("score", "pending"), ("pairwise", "scored")]
)
def test_only_a_scored_judgement_of_the_score_kind_is_read(
    tmp_path: Path, kind: str, status: str
) -> None:
    result = result_in(tmp_path)
    judgement_at(
        tmp_path,
        "p5-opus",
        judgement_payload("20261001-170942-stone-cottage", kind=kind, status=status),
    )
    assert read_line_scores(tmp_path, result) == ((), ())


@pytest.mark.parametrize(
    "payload",
    ["{not json", "[]", {"kind": "score", "status": "scored", "scores": {"massing": 4}}],
)
def test_an_unusable_judgement_is_a_problem(tmp_path: Path, payload: object) -> None:
    result = result_in(tmp_path)
    path = judgement_at(tmp_path, "p5-opus", payload)

    scores, problems = read_line_scores(tmp_path, result)

    assert scores == ()
    assert [problem.path for problem in problems] == [path]
