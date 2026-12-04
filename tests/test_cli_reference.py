"""The `reference` verb as a person and a CI job drive it.

The wiring and nothing else: which channel the artifact goes to and which one the size line goes
to, what `--write` puts on disk and what it takes away, and that `--check` exits 1 with one line
naming the command that fixes it. What the files say is `tests/test_reference.py`'s and
`tests/test_reference_skill.py`'s.
"""

import shutil
from pathlib import Path

from typer.testing import CliRunner, Result

import baumeister.api as api
from baumeister.cli import app
from baumeister.reference import (
    BUDGET_TOKENS,
    REFERENCE_FILE,
    REGENERATE,
    SKILL_DIR,
    STYLES_DIR,
    skill_copy,
)


def invoke(*arguments: str) -> Result:
    return CliRunner().invoke(app, ["reference", *arguments])


def committed(tmp_path: Path) -> Path:
    copy = tmp_path / "skill"
    shutil.copytree(SKILL_DIR, copy)
    return copy


def test_stdout_carries_the_markdown_and_stderr_the_size_line() -> None:
    result = invoke()

    assert result.exit_code == 0, result.output
    assert result.stdout == skill_copy().reference.markdown
    assert result.stdout.startswith("---\ntype: reference\n")
    assert result.stderr.strip() == skill_copy().reference.summary


def test_the_size_line_reports_the_catalog_and_the_budget() -> None:
    result = invoke()

    assert f"{len(api.catalog())} entries" in result.stderr
    assert f"{BUDGET_TOKENS:,} budget" in result.stderr


def test_out_writes_the_file_and_prints_only_its_path(tmp_path: Path) -> None:
    written = tmp_path / "api-reference.md"

    result = invoke("--out", str(written))

    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == str(written)
    assert written.read_bytes() == skill_copy().files[REFERENCE_FILE]


def test_check_passes_against_the_committed_directory() -> None:
    result = invoke("--check")

    assert result.exit_code == 0, result.output
    assert result.stdout == ""
    assert str(SKILL_DIR) in result.stderr


def test_check_refuses_a_mutated_directory_with_one_red_line(tmp_path: Path) -> None:
    copy = committed(tmp_path)
    reference = copy / REFERENCE_FILE
    reference.write_bytes(reference.read_bytes() + b"stray\n")

    result = invoke("--check", "--skill", str(copy))

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "Traceback" not in result.stderr
    said = result.stderr.strip().splitlines()
    assert len(said) == 1, said
    assert REGENERATE in said[0]


def test_check_writes_nothing(tmp_path: Path) -> None:
    copy = committed(tmp_path)
    reference = copy / REFERENCE_FILE
    reference.write_bytes(b"stale\n")

    invoke("--check", "--skill", str(copy))

    assert reference.read_bytes() == b"stale\n"


def test_write_makes_an_empty_directory_what_the_code_makes(tmp_path: Path) -> None:
    root = tmp_path / "skill"
    copy = skill_copy()

    result = invoke("--write", "--skill", str(root))

    assert result.exit_code == 0, result.output
    assert result.stdout.splitlines() == [str(root / path) for path in sorted(copy.files)]
    for path, body in copy.files.items():
        assert (root / path).read_bytes() == body
    assert f"{len(api.catalog())} entries" in result.stderr


def test_write_on_a_clean_tree_prints_nothing_and_says_so(tmp_path: Path) -> None:
    root = tmp_path / "skill"

    invoke("--write", "--skill", str(root))
    result = invoke("--write", "--skill", str(root))

    assert result.exit_code == 0, result.output
    assert result.stdout == ""
    assert f"{root} is already what the code makes" in result.stderr


def test_write_removes_a_stray_styles_file_and_prints_it(tmp_path: Path) -> None:
    copy = committed(tmp_path)
    stray = copy / STYLES_DIR / "extra.toml"
    stray.write_bytes(b"stray\n")

    result = invoke("--write", "--skill", str(copy))

    assert result.exit_code == 0, result.output
    assert not stray.exists()
    assert result.stdout.splitlines() == [str(stray)]


def test_check_and_write_refuse_each_other() -> None:
    result = invoke("--check", "--write")

    assert result.exit_code == 2


def test_out_takes_neither_check_nor_write(tmp_path: Path) -> None:
    with_check = invoke("--check", "--out", str(tmp_path / "x.md"))
    with_write = invoke("--write", "--out", str(tmp_path / "x.md"))

    assert with_check.exit_code == 2
    assert with_write.exit_code == 2


def test_the_verb_is_listed_in_the_top_level_help() -> None:
    result = CliRunner().invoke(app, ["--help"])

    assert "reference" in result.stdout
