import json
from pathlib import Path

import pytest

from baumeister.studio import MARKS_NAME, Marks, MarksInvalid, read_marks, write_marks


@pytest.fixture
def run(tmp_path: Path) -> Path:
    path = tmp_path / "20261129-120000-hut"
    path.mkdir()
    return path


def test_a_run_with_no_sidecar_has_no_marks(run: Path) -> None:
    assert read_marks(run) == Marks()
    assert read_marks(run) == Marks(favorite=False, tags=(), note="")


def test_written_marks_read_back(run: Path) -> None:
    marks = Marks(favorite=True, tags=("roof", "moss", "keeper"), note="Dächer, schön steil")

    path = write_marks(run, marks)

    assert path == run / MARKS_NAME
    assert read_marks(run) == marks
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "schema": 1,
        "favorite": True,
        "tags": ["roof", "moss", "keeper"],
        "note": "Dächer, schön steil",
    }


def test_tags_are_trimmed_and_emptied_and_repeats_dropped_on_write(run: Path) -> None:
    write_marks(run, Marks(tags=(" roof ", "", "moss", "roof", "  ")))
    assert read_marks(run).tags == ("roof", "moss")


def test_the_write_leaves_no_temporary_file(run: Path) -> None:
    write_marks(run, Marks(favorite=True))
    write_marks(run, Marks(note="again"))
    assert [path.name for path in run.iterdir()] == [MARKS_NAME]
    assert read_marks(run) == Marks(note="again")


def test_unknown_keys_are_ignored(run: Path) -> None:
    (run / MARKS_NAME).write_text(
        json.dumps({"schema": 1, "favorite": True, "tags": [], "note": "", "colour": "red"}),
        encoding="utf-8",
    )
    assert read_marks(run) == Marks(favorite=True)


def test_a_sidecar_that_is_not_utf8_is_refused_by_name(run: Path) -> None:
    (run / MARKS_NAME).write_bytes(b'{"schema": 1, "note": "D\xe4cher"}')

    with pytest.raises(MarksInvalid, match=str(run / MARKS_NAME)):
        read_marks(run)


@pytest.mark.parametrize(
    "text",
    [
        json.dumps({"schema": 2, "favorite": True, "tags": [], "note": ""}),
        json.dumps({"schema": 1.0, "favorite": True, "tags": [], "note": ""}),
        json.dumps({"favorite": True, "tags": [], "note": ""}),
        json.dumps({"schema": True, "favorite": True, "tags": [], "note": ""}),
        json.dumps(["schema", 1]),
        json.dumps({"schema": 1, "tags": "x"}),
        json.dumps({"schema": 1, "tags": ["a", 2]}),
        json.dumps({"schema": 1, "favorite": "yes"}),
        json.dumps({"schema": 1, "note": None}),
        "{not json",
    ],
)
def test_a_sidecar_that_is_not_schema_1_is_refused_by_name(run: Path, text: str) -> None:
    (run / MARKS_NAME).write_text(text, encoding="utf-8")
    with pytest.raises(MarksInvalid, match=str(run / MARKS_NAME)):
        read_marks(run)
