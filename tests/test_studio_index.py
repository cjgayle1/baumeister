import json
import os
import shutil
import sqlite3
from pathlib import Path

import pytest

from baumeister.lint import LINT_NAME
from baumeister.run import MANIFEST_NAME
from baumeister.studio import (
    INDEX_SCHEMA,
    IndexUnwritable,
    Marks,
    RootKind,
    dump,
    index_path,
    rebuild,
    survey,
    write_marks,
)
from baumeister.studio.marks import MARKS_NAME
from studio_tree import (
    ALPHA,
    ALPHA_ARM,
    ALPHA_IDS,
    BETA_ID,
    HUT_MARKS,
    StudioTree,
    judgement_payload,
)


def rows(index: Path, sql: str, *parameters: object) -> list[tuple[object, ...]]:
    connection = sqlite3.connect(index)
    try:
        return connection.execute(sql, parameters).fetchall()
    finally:
        connection.close()


def run_row(index: Path, run: Path) -> dict[str, object]:
    connection = sqlite3.connect(index)
    connection.row_factory = sqlite3.Row
    try:
        found = connection.execute("SELECT * FROM runs WHERE path = ?", (str(run),)).fetchone()
    finally:
        connection.close()
    assert found is not None, f"{run} is not indexed"
    return dict(found)


def tags(index: Path, run: Path) -> list[object]:
    return [
        tag
        for (tag,) in rows(
            index, "SELECT tag FROM run_tags WHERE run = ? ORDER BY position", str(run)
        )
    ]


@pytest.fixture
def index(studio_data: Path) -> Path:
    return studio_data / "index.sqlite"


def test_the_index_lives_in_the_data_directory(studio_data: Path) -> None:
    assert index_path() == studio_data / "index.sqlite"


@pytest.mark.parametrize("source", ["manifest", "marks"])
def test_a_run_with_text_sqlite_cannot_encode_is_left_out(
    source: str, studio_tree: StudioTree, index: Path
) -> None:
    bad = studio_tree.hut
    if source == "manifest":
        path = bad / MANIFEST_NAME
        data = json.loads(path.read_bytes())
        data["prompt"] = "an unpaired surrogate: \ud800"
    else:
        path = bad / MARKS_NAME
        data = {**HUT_MARKS.as_dict(), "tags": ["roof", "\ud800"]}
    path.write_text(json.dumps(data), encoding="utf-8")

    report = rebuild(studio_tree.roots, index)
    assert report.runs == studio_tree.run_count - 1
    (problem,) = report.problems
    assert problem.path == bad
    assert "contains text the index cannot store" in problem.reason
    assert rows(index, "SELECT path FROM runs WHERE path = ?", str(bad)) == []
    assert tags(index, bad) == []
    assert run_row(index, studio_tree.cottage)["path"] == str(studio_tree.cottage)


def test_every_run_under_every_root_is_indexed(studio_tree: StudioTree, index: Path) -> None:
    report = rebuild(studio_tree.roots, index)

    assert (report.roots, report.runs, report.collections) == (3, studio_tree.run_count, 2)
    assert report.problems == ()
    assert rows(index, "SELECT value FROM meta WHERE key = 'schema'") == [(str(INDEX_SCHEMA),)]
    assert rows(index, "SELECT path, kind FROM roots ORDER BY path") == [
        (str(studio_tree.plain_a), "runs"),
        (str(studio_tree.plain_b), "runs"),
        (str(studio_tree.results), "results"),
    ]


def test_two_rebuilds_and_either_order_of_roots_give_the_same_index(
    studio_tree: StudioTree, tmp_path: Path
) -> None:
    first, second, reversed_ = tmp_path / "a.sqlite", tmp_path / "b.sqlite", tmp_path / "c.sqlite"
    rebuild(studio_tree.roots, first)
    rebuild(studio_tree.roots, second)
    rebuild(tuple(reversed(studio_tree.roots)), reversed_)

    assert dump(first) == dump(second)
    assert dump(first) == dump(reversed_)
    assert "INSERT INTO" in dump(first)


def test_the_marks_are_indexed_and_survive_deleting_the_index(
    studio_tree: StudioTree, index: Path
) -> None:
    rebuild(studio_tree.roots, index)
    before = dump(index)
    index.unlink()
    rebuild(studio_tree.roots, index)

    row = run_row(index, studio_tree.hut)
    assert (row["favorite"], row["note"]) == (1, HUT_MARKS.note)
    assert tags(index, studio_tree.hut) == list(HUT_MARKS.tags)
    assert dump(index) == before
    other = run_row(index, studio_tree.cottage)
    assert (other["favorite"], other["note"]) == (0, "")
    assert tags(index, studio_tree.cottage) == []


def test_a_plain_run_carries_its_manifest_lint_and_no_set_fields(
    studio_tree: StudioTree, index: Path
) -> None:
    rebuild(studio_tree.roots, index)
    row = run_row(index, studio_tree.hut)
    lint = json.loads((studio_tree.hut / "iter_01" / LINT_NAME).read_text(encoding="utf-8"))
    manifest = json.loads((studio_tree.hut / MANIFEST_NAME).read_text(encoding="utf-8"))

    assert row["root"] == str(studio_tree.plain_a)
    assert row["name"] == studio_tree.hut.name
    assert row["prompt"] == "hut.py"
    assert row["seed"] == manifest["seed"]
    assert row["drop_name"] == manifest["drop"]
    assert row["created_at"] == manifest["created_at"]
    assert row["parent"] is None
    assert (row["iteration_count"], row["latest_iteration"], row["has_schematic"]) == (
        1,
        "iter_01",
        1,
    )
    assert (row["lint_clean"], row["lint_findings"]) == (lint["clean"], lint["findings"])
    assert row["lint_total"] == len(lint["checks"])
    assert row["lint_raw_share"] == lint["raw"]["share"]
    assert row["lint_carve_share"] == lint["carve"]["share"]
    for key in ("collection", "result_schema", "prompt_id", "prompt_index", "arm", "result_status"):
        assert row[key] is None


def test_lint_schema_1_leaves_the_carve_share_null_and_no_lint_leaves_all_four(
    studio_tree: StudioTree, index: Path
) -> None:
    path = studio_tree.hut / "iter_01" / LINT_NAME
    lint = json.loads(path.read_text(encoding="utf-8"))
    del lint["carve"]
    lint["schema"] = 1
    path.write_text(json.dumps(lint), encoding="utf-8")
    (studio_tree.cottage / "iter_01" / LINT_NAME).unlink()

    rebuild(studio_tree.roots, index)

    hut = run_row(index, studio_tree.hut)
    assert hut["lint_carve_share"] is None
    assert hut["lint_raw_share"] == lint["raw"]["share"]
    cottage = run_row(index, studio_tree.cottage)
    assert [
        cottage[key] for key in ("lint_clean", "lint_total", "lint_findings", "lint_raw_share")
    ] == [
        None,
        None,
        None,
        None,
    ]


def test_an_unreadable_lint_sidecar_is_a_problem_and_null_lint(
    studio_tree: StudioTree, index: Path
) -> None:
    path = studio_tree.hut / "iter_01" / LINT_NAME
    path.write_text("{not json", encoding="utf-8")

    report = rebuild(studio_tree.roots, index)

    assert [problem.path for problem in report.problems] == [path]
    assert run_row(index, studio_tree.hut)["lint_clean"] is None


def test_a_seed_beyond_what_the_index_stores_is_a_problem_and_the_run_is_left_out(
    studio_tree: StudioTree, index: Path
) -> None:
    manifest = studio_tree.hut / MANIFEST_NAME
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    payload["seed"] = 10**20
    manifest.write_text(json.dumps(payload), encoding="utf-8")

    report = rebuild(studio_tree.roots, index)

    assert [problem.path for problem in report.problems] == [studio_tree.hut]
    assert "left out" in report.problems[0].reason
    assert rows(index, "SELECT count(*) FROM runs WHERE path = ?", str(studio_tree.hut)) == [(0,)]
    assert (report.runs, report.collections) == (studio_tree.run_count - 1, 2)
    assert run_row(index, studio_tree.cottage)["seed"] == 1


def test_an_unreadable_run_directory_is_a_problem_and_the_rest_is_indexed(
    studio_tree: StudioTree, index: Path
) -> None:
    os.chmod(studio_tree.cottage, 0o000)
    try:
        report = rebuild(studio_tree.roots, index)
    finally:
        os.chmod(studio_tree.cottage, 0o755)

    assert [problem.path for problem in report.problems] == [studio_tree.cottage]
    assert "cannot be read" in report.problems[0].reason
    assert (report.runs, report.collections) == (studio_tree.run_count - 1, 2)
    assert run_row(index, studio_tree.hut)["seed"] == 1


def test_an_unreadable_listed_root_is_reported_and_the_rest_is_indexed(
    studio_tree: StudioTree, index: Path
) -> None:
    os.chmod(studio_tree.plain_b, 0o000)
    try:
        report = rebuild(studio_tree.roots, index)
    finally:
        os.chmod(studio_tree.plain_b, 0o755)

    assert [problem.path for problem in report.problems] == [studio_tree.plain_b]
    assert "cannot be read" in report.problems[0].reason
    assert (report.roots, report.runs) == (3, studio_tree.run_count - 2)
    assert run_row(index, studio_tree.hut)["seed"] == 1


def test_an_unreadable_judge_directory_is_a_problem_and_the_runs_stand(
    studio_tree: StudioTree, index: Path
) -> None:
    judge = studio_tree.alpha / "judge"
    os.chmod(judge, 0o000)
    try:
        report = rebuild(studio_tree.roots, index)
    finally:
        os.chmod(judge, 0o755)

    assert report.problems
    assert all(str(judge) in problem.reason for problem in report.problems)
    assert rows(index, "SELECT count(*) FROM judge_scores") == [(0,)]
    assert report.runs == studio_tree.run_count


def test_a_set_whose_every_result_is_broken_is_named_and_not_a_collection(
    studio_tree: StudioTree, index: Path
) -> None:
    for prompt_id in ALPHA_IDS:
        (studio_tree.alpha / prompt_id / "manifest.json").write_text("{not json", encoding="utf-8")

    report = rebuild(studio_tree.roots, index)

    assert [problem.path.name for problem in report.problems] == list(ALPHA_IDS)
    assert (report.runs, report.collections) == (studio_tree.run_count - 2, 1)
    assert rows(index, "SELECT count(*) FROM collections WHERE path = ?", str(studio_tree.alpha))[
        0
    ] == (0,)
    assert run_row(index, studio_tree.beta_run)["prompt_id"] == BETA_ID


def test_a_set_with_one_broken_result_keeps_the_rest_and_names_the_broken_one(
    studio_tree: StudioTree, index: Path
) -> None:
    broken = studio_tree.alpha / ALPHA_IDS[1] / "manifest.json"
    broken.write_text("{not json", encoding="utf-8")

    report = rebuild(studio_tree.roots, index)

    assert [problem.path for problem in report.problems] == [broken.parent]
    assert str(broken) in report.problems[0].reason
    assert (report.runs, report.collections) == (studio_tree.run_count - 1, 2)
    assert run_row(index, studio_tree.judged)["prompt_id"] == ALPHA_IDS[0]
    assert rows(index, "SELECT count(*) FROM judge_scores") == [(8,)]


@pytest.mark.parametrize("broken_ids", [ALPHA_IDS[1:], ALPHA_IDS], ids=["one", "every"])
def test_a_result_manifest_that_is_not_utf8_is_a_problem_and_the_rest_is_indexed(
    studio_tree: StudioTree, index: Path, broken_ids: tuple[str, ...]
) -> None:
    for prompt_id in broken_ids:
        path = studio_tree.alpha / prompt_id / "manifest.json"
        path.write_bytes(b'{"schema": 2, "prompt": "caf\xe9"}')

    report = rebuild(studio_tree.roots, index)

    assert [problem.path.name for problem in report.problems] == list(broken_ids)
    assert all("not UTF-8" in problem.reason for problem in report.problems)
    assert report.runs == studio_tree.run_count - len(broken_ids)
    assert run_row(index, studio_tree.beta_run)["prompt_id"] == BETA_ID


@pytest.mark.parametrize("deny_directory", [False, True], ids=["file-read", "directory-search"])
def test_result_manifest_permission_errors_are_reported(
    studio_tree: StudioTree, index: Path, deny_directory: bool
) -> None:
    member = studio_tree.alpha / ALPHA_IDS[1]
    manifest = member / MANIFEST_NAME
    denied = member if deny_directory else manifest
    original_mode = denied.stat().st_mode
    denied.chmod(0o600 if deny_directory else 0)
    try:
        report = rebuild(studio_tree.roots, index)
    finally:
        denied.chmod(original_mode)

    assert [problem.path for problem in report.problems] == [member]
    assert f"the result manifest {manifest} cannot be read" in report.problems[0].reason
    assert "Permission denied" in report.problems[0].reason
    assert report.runs == studio_tree.run_count - 1


def test_result_manifest_symlinks_are_skipped(
    studio_tree: StudioTree, index: Path, tmp_path: Path
) -> None:
    manifest = studio_tree.alpha / ALPHA_IDS[1] / MANIFEST_NAME
    external = tmp_path / "external-result.json"
    manifest.rename(external)
    manifest.symlink_to(external)

    report = rebuild(studio_tree.roots, index)

    assert report.problems == ()
    assert report.runs == studio_tree.run_count - 1


def test_a_manifest_two_levels_down_that_is_not_utf8_never_stops_the_rebuild(
    studio_tree: StudioTree, index: Path
) -> None:
    nested = studio_tree.plain_a / "archive" / "old"
    nested.mkdir(parents=True)
    (nested / MANIFEST_NAME).write_bytes(b'{"schema": 1, "prompt": "caf\xc3')

    report = rebuild(studio_tree.roots, index)

    assert [problem.path for problem in report.problems] == [nested]
    assert report.runs == studio_tree.run_count


def test_the_sets_are_collections_with_arm_and_prompt_id(
    studio_tree: StudioTree, index: Path
) -> None:
    rebuild(studio_tree.roots, index)

    assert rows(index, "SELECT path, root, name FROM collections ORDER BY path") == [
        (str(studio_tree.beta), str(studio_tree.results), studio_tree.beta.name),
        (str(studio_tree.alpha), str(studio_tree.results), ALPHA),
    ]
    for position, run in enumerate(studio_tree.alpha_runs, start=1):
        row = run_row(index, run)
        assert row["collection"] == str(studio_tree.alpha)
        assert row["arm"] == ALPHA_ARM
        assert row["prompt_id"] == ALPHA_IDS[position - 1]
        assert row["prompt_index"] == position
        assert row["result_schema"] == 2
        assert row["result_status"] == "delivered"
        assert row["started_at"] == f"2026-10-01T1{position}:00:00-05:00"
        assert str(row["name"]).endswith(ALPHA_IDS[position - 1])
        assert row["name"] != "run"
    beta = run_row(index, studio_tree.beta_run)
    assert (beta["result_schema"], beta["arm"], beta["prompt_id"]) == (1, None, BETA_ID)
    assert beta["collection"] == str(studio_tree.beta)


def test_the_judged_run_holds_the_judgement_as_stored(studio_tree: StudioTree, index: Path) -> None:
    rebuild(studio_tree.roots, index)
    stored = json.loads(studio_tree.judgement.read_text(encoding="utf-8"))["scores"]

    found = rows(
        index,
        "SELECT label, position, line, score, reason FROM judge_scores WHERE run = ? "
        "ORDER BY position",
        str(studio_tree.judged),
    )

    assert len(found) == 8
    assert found == [
        ("p5-test", position, line, entry["score"], entry["reason"])
        for position, (line, entry) in enumerate(stored.items())
    ]
    assert rows(
        index, "SELECT count(*) FROM judge_scores WHERE run != ?", str(studio_tree.judged)
    ) == [(0,)]


def test_a_deleted_run_and_its_tags_are_gone_and_nothing_else_moves(
    studio_tree: StudioTree, index: Path
) -> None:
    doomed, kept = studio_tree.plain_b_runs
    write_marks(doomed, Marks(tags=("gone",)))
    rebuild(studio_tree.roots, index)
    others = rows(index, "SELECT * FROM runs WHERE path != ? ORDER BY path", str(doomed))
    other_tags = rows(index, "SELECT * FROM run_tags WHERE run != ? ORDER BY run", str(doomed))
    assert tags(index, doomed) == ["gone"]

    shutil.rmtree(doomed)
    report = rebuild(studio_tree.roots, index)

    assert report.problems == ()
    assert rows(index, "SELECT count(*) FROM runs WHERE path = ?", str(doomed)) == [(0,)]
    assert tags(index, doomed) == []
    assert rows(index, "SELECT * FROM runs ORDER BY path") == others
    assert rows(index, "SELECT * FROM run_tags ORDER BY run") == other_tags
    assert run_row(index, kept)["root"] == str(studio_tree.plain_b)


def test_a_deleted_root_is_reported_gone_and_the_rest_is_indexed(
    studio_tree: StudioTree, index: Path
) -> None:
    shutil.rmtree(studio_tree.plain_b)

    report = rebuild(studio_tree.roots, index)

    assert [(problem.path, problem.reason) for problem in report.problems] == [
        (studio_tree.plain_b, "the listed root is gone, so nothing under it is indexed")
    ]
    assert (report.roots, report.runs) == (2, studio_tree.run_count - 2)
    assert rows(index, "SELECT count(*) FROM roots WHERE path = ?", str(studio_tree.plain_b)) == [
        (0,)
    ]


def test_a_run_with_an_unreadable_manifest_is_a_problem_and_absent(
    studio_tree: StudioTree, index: Path
) -> None:
    (studio_tree.cottage / MANIFEST_NAME).write_text('{"schema": 9}', encoding="utf-8")

    report = rebuild(studio_tree.roots, index)

    assert [problem.path for problem in report.problems] == [studio_tree.cottage]
    assert "schema 9" in report.problems[0].reason
    assert rows(index, "SELECT count(*) FROM runs WHERE path = ?", str(studio_tree.cottage)) == [
        (0,)
    ]
    assert report.runs == studio_tree.run_count - 1


def test_a_run_with_an_unreadable_marks_file_is_indexed_without_marks(
    studio_tree: StudioTree, index: Path
) -> None:
    sidecar = studio_tree.hut / MARKS_NAME
    sidecar.write_text('{"schema": 1, "tags": "x"}', encoding="utf-8")

    report = rebuild(studio_tree.roots, index)

    assert len(report.problems) == 1
    assert str(sidecar) in report.problems[0].reason
    row = run_row(index, studio_tree.hut)
    assert (row["favorite"], row["note"]) == (0, "")
    assert tags(index, studio_tree.hut) == []


def test_a_stale_judgement_gives_no_scores_and_one_problem(
    studio_tree: StudioTree, index: Path
) -> None:
    studio_tree.judgement.write_text(
        json.dumps(judgement_payload("20261001-000000-another-build")), encoding="utf-8"
    )

    report = rebuild(studio_tree.roots, index)

    assert [problem.path for problem in report.problems] == [studio_tree.judgement]
    assert rows(index, "SELECT count(*) FROM judge_scores") == [(0,)]
    assert run_row(index, studio_tree.judged)["arm"] == ALPHA_ARM


def test_compare_and_the_probe_contribute_nothing(studio_tree: StudioTree, index: Path) -> None:
    rebuild(studio_tree.roots, index)
    for directory in (studio_tree.compare, studio_tree.probe):
        prefix = f"{directory}%"
        assert rows(index, "SELECT count(*) FROM runs WHERE path LIKE ?", prefix) == [(0,)]
        assert rows(index, "SELECT count(*) FROM collections WHERE path LIKE ?", prefix) == [(0,)]


def test_a_failed_prompt_is_in_the_set_but_is_not_a_run(
    studio_tree: StudioTree, index: Path
) -> None:
    shutil.rmtree(studio_tree.alpha_runs[1])

    report = rebuild(studio_tree.roots, index)

    assert report.problems == ()
    assert report.collections == 2
    assert report.runs == studio_tree.run_count - 1


def test_what_each_kind_of_root_holds(studio_tree: StudioTree) -> None:
    plain = survey(studio_tree.plain_a)
    assert (plain.kind, len(plain.runs), plain.sets) == (RootKind.RUNS, 2, ())
    assert [run.path for run in plain.runs] == sorted((studio_tree.hut, studio_tree.cottage))

    one_set = survey(studio_tree.alpha)
    assert (one_set.kind, len(one_set.runs)) == (RootKind.SET, 2)
    assert [entry.path for entry in one_set.sets] == [studio_tree.alpha]
    assert {run.collection for run in one_set.runs} == {studio_tree.alpha}

    tree = survey(studio_tree.results)
    assert (tree.kind, len(tree.runs)) == (RootKind.RESULTS, 3)
    assert [entry.name for entry in tree.sets] == sorted((ALPHA, studio_tree.beta.name))

    empty = studio_tree.root / "empty"
    empty.mkdir()
    nothing = survey(empty)
    assert (nothing.kind, nothing.found, nothing.problems) == (RootKind.RUNS, False, ())


def test_survey_writes_nothing(studio_tree: StudioTree, studio_data: Path) -> None:
    survey(studio_tree.results)
    assert not studio_data.exists()


def test_nested_roots_index_a_run_once_under_the_outer_root(
    studio_tree: StudioTree, index: Path
) -> None:
    report = rebuild((studio_tree.alpha, *studio_tree.roots), index)

    assert (report.roots, report.runs, report.collections) == (4, studio_tree.run_count, 2)
    assert run_row(index, studio_tree.judged)["root"] == str(studio_tree.results)
    assert rows(index, "SELECT root FROM collections WHERE path = ?", str(studio_tree.alpha)) == [
        (str(studio_tree.results),)
    ]
    assert rows(index, "SELECT count(*) FROM judge_scores") == [(8,)]


def test_a_rebuild_replaces_the_old_index_and_leaves_no_temporary_file(
    studio_tree: StudioTree, index: Path
) -> None:
    index.parent.mkdir(parents=True)
    index.write_text("not an index", encoding="utf-8")

    rebuild(studio_tree.roots, index)

    assert rows(index, "SELECT count(*) FROM runs") == [(studio_tree.run_count,)]
    assert {path.name for path in index.parent.iterdir()} == {index.name, f"{index.name}.lock"}


def test_an_index_that_cannot_be_written_raises(studio_tree: StudioTree, tmp_path: Path) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")
    with pytest.raises(IndexUnwritable, match="blocker"):
        rebuild(studio_tree.roots, blocker / "index.sqlite")


def test_no_roots_is_an_empty_index(index: Path) -> None:
    report = rebuild((), index)
    assert (report.roots, report.runs, report.collections, report.problems) == (0, 0, 0, ())
    assert rows(index, "SELECT count(*) FROM runs") == [(0,)]
