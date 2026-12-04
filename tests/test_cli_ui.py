"""The Studio CLI's help, import and rebuild commands."""

import shutil
import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from baumeister import cli
from baumeister.run import MANIFEST_NAME
from baumeister.studio import INDEX_NAME, ROOTS_NAME
from conftest import PLAIN_HELP_ENV, help_text
from studio_tree import StudioTree


def invoke(*arguments: str) -> Result:
    return CliRunner().invoke(cli.app, ["ui", *arguments], env=PLAIN_HELP_ENV)


def listed(studio_data: Path) -> list[str]:
    return (studio_data / ROOTS_NAME).read_text(encoding="utf-8").splitlines()


def test_importing_each_kind_of_root_names_it_and_lists_it_once(
    studio_tree: StudioTree, studio_data: Path
) -> None:
    said = {
        studio_tree.plain_a: "a runs root with 2 runs",
        studio_tree.alpha: "a benchmark set with 2 runs",
        studio_tree.results: "a results tree with 2 sets and 3 runs",
    }
    for directory, kind in said.items():
        result = invoke("import", str(directory))
        assert result.exit_code == 0, result.output
        assert result.stdout.splitlines() == [
            f"listed {directory}: {kind}",
            "run `baumeister ui rebuild` to index it",
        ]

    assert listed(studio_data) == [str(directory) for directory in said]


def test_a_second_import_says_already_listed_and_writes_nothing(
    studio_tree: StudioTree, studio_data: Path
) -> None:
    assert invoke("import", str(studio_tree.plain_a)).exit_code == 0
    before = (studio_data / ROOTS_NAME).read_bytes()

    result = invoke("import", str(studio_tree.plain_a))

    assert result.exit_code == 0
    assert result.stdout.strip() == f"already listed {studio_tree.plain_a}"
    assert (studio_data / ROOTS_NAME).read_bytes() == before


def test_an_import_by_a_relative_path_lists_it_resolved(
    studio_tree: StudioTree, studio_data: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(studio_tree.root)
    assert invoke("import", "plain_a").exit_code == 0
    assert listed(studio_data) == [str(studio_tree.plain_a)]


def test_a_folder_holding_nothing_is_refused(tmp_path: Path, studio_data: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()

    result = invoke("import", str(empty))

    assert result.exit_code == 1
    assert result.stderr.strip() == (
        f"{empty} holds no run directory and no benchmark set; a run is a directory holding a "
        "manifest.json"
    )
    assert "Traceback" not in result.output
    assert not (studio_data / ROOTS_NAME).exists()


def test_a_folder_that_is_not_there_exits_2(tmp_path: Path, studio_data: Path) -> None:
    result = invoke("import", str(tmp_path / "nowhere"))
    assert result.exit_code == 2
    assert not (studio_data / ROOTS_NAME).exists()


def test_problems_found_while_importing_go_to_stderr_and_do_not_stop_it(
    studio_tree: StudioTree, studio_data: Path
) -> None:
    (studio_tree.cottage / MANIFEST_NAME).write_text("{not json", encoding="utf-8")

    result = invoke("import", str(studio_tree.plain_a))

    assert result.exit_code == 0
    assert f"listed {studio_tree.plain_a}: a runs root with 1 run" in result.stdout
    assert str(studio_tree.cottage) in result.stderr
    assert listed(studio_data) == [str(studio_tree.plain_a)]


def test_rebuild_after_the_imports_prints_the_count_line(
    studio_tree: StudioTree, studio_data: Path
) -> None:
    for directory in studio_tree.roots:
        assert invoke("import", str(directory)).exit_code == 0

    result = invoke("rebuild")

    index = studio_data / INDEX_NAME
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == (
        f"indexed {studio_tree.run_count} runs in 2 collections from 3 roots into {index}"
    )
    assert result.stderr == ""
    connection = sqlite3.connect(index)
    try:
        assert connection.execute("SELECT count(*) FROM runs").fetchone() == (
            studio_tree.run_count,
        )
    finally:
        connection.close()


def test_rebuild_reports_each_problem_on_stderr_and_still_exits_0(
    studio_tree: StudioTree, studio_data: Path
) -> None:
    for directory in studio_tree.roots:
        assert invoke("import", str(directory)).exit_code == 0
    gone = studio_tree.plain_b
    shutil.rmtree(gone)

    result = invoke("rebuild")

    assert result.exit_code == 0
    assert result.stdout.startswith(f"indexed {studio_tree.run_count - 2} runs")
    assert result.stderr.splitlines() == [
        f"{gone}: the listed root is gone, so nothing under it is indexed"
    ]


def test_rebuild_with_nothing_listed_writes_an_empty_index(studio_data: Path) -> None:
    result = invoke("rebuild")
    assert result.exit_code == 0
    assert result.stdout.strip() == (
        f"indexed 0 runs in 0 collections from 0 roots into {studio_data / INDEX_NAME}"
    )


def test_an_index_that_cannot_be_written_exits_1_with_one_line(studio_data: Path) -> None:
    studio_data.write_text("in the way", encoding="utf-8")

    result = invoke("rebuild")

    assert result.exit_code == 1
    assert len(result.stderr.strip().splitlines()) == 1
    assert "Traceback" not in result.output


def test_the_help_names_the_three_commands() -> None:
    result = invoke("--help")
    assert result.exit_code == 0
    text = help_text(result.stdout)
    assert "Browse and review builds in Studio." in text
    assert "import" in text
    assert "rebuild" in text
    assert "serve" in text


@pytest.mark.parametrize("arguments", [(), ("serve",)], ids=["bare", "serve"])
def test_serving_help_shows_default_binding(arguments: tuple[str, ...]) -> None:
    result = invoke(*arguments, "--help")
    assert result.exit_code == 0
    text = help_text(result.stdout)
    assert "--host" in text and "127.0.0.1" in text
    assert "--port" in text and "8765" in text
    assert "--allow-host" in text


def test_bare_ui_and_serve_share_server_options(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, int, list[str] | None]] = []

    def serve(host: str, port: int, allow_hosts: list[str] | None) -> None:
        calls.append((host, port, allow_hosts))

    monkeypatch.setattr(cli, "_serve_studio", serve)
    options = [
        "--host",
        "::1",
        "--port",
        "0",
        "--allow-host",
        "one.example",
        "--allow-host",
        "two.example",
    ]
    for arguments in ([], options, ["serve", *options]):
        result = invoke(*arguments)
        assert result.exit_code == 0, result.exception
    assert calls == [
        ("127.0.0.1", 8765, None),
        ("::1", 0, ["one.example", "two.example"]),
        ("::1", 0, ["one.example", "two.example"]),
    ]
