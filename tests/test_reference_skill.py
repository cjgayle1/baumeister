"""The skill directory, as the generator computes it and as the repository commits it.

The seam is `skill_copy` and `check_skill`: the mechanism is proved against a temporary styles
directory holding files the package does not ship, and the committed tree is its own golden
through `check_skill()` with no arguments. What the CLI does with the copy is
`tests/test_cli_reference.py`'s.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath
from typing import Final

import pytest

import baumeister.api as api
from baumeister.reference import (
    REFERENCE_FILE,
    REGENERATE,
    SKILL_DIR,
    STYLES_DIR,
    ReferenceStale,
    check_skill,
    skill_copy,
    skill_drift,
)

DOCS: Final = Path("docs")


def _under(path: PurePosixPath, directory: PurePosixPath) -> bool:
    return path.parts[: len(directory.parts)] == directory.parts


def _written(tmp_path: Path) -> Path:
    """A directory on disk holding exactly what the package generates, plus nothing."""
    root = tmp_path / "skill"
    for path, body in skill_copy().files.items():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
    return root


def test_the_committed_skill_directory_is_what_the_code_makes() -> None:
    made = check_skill()

    assert made.reference.entries == len(api.catalog())


def test_every_package_style_file_is_committed_byte_identical() -> None:
    copy = skill_copy()
    mirrored = {path: body for path, body in copy.files.items() if _under(path, STYLES_DIR)}

    assert mirrored
    for path, body in mirrored.items():
        assert (SKILL_DIR / path).read_bytes() == body


def test_the_committed_styles_directory_holds_no_other_file() -> None:
    copy = skill_copy()
    committed = {
        PurePosixPath(path.relative_to(SKILL_DIR))
        for path in (SKILL_DIR / STYLES_DIR).rglob("*")
        if path.is_file()
    }
    mirrored = {path for path in copy.files if _under(path, STYLES_DIR)}

    assert committed == mirrored


def test_the_styles_mirror_is_a_mechanism_over_the_directory(tmp_path: Path) -> None:
    source = tmp_path / "styles"
    (source / "nested").mkdir(parents=True)
    (source / "one.toml").write_bytes(b"one")
    (source / "two.toml").write_bytes(b"two")
    (source / "nested" / "three.toml").write_bytes(b"three")
    (source / ".hidden.toml").write_bytes(b"no")
    (source / "__pycache__").mkdir()
    (source / "__pycache__" / "junk.toml").write_bytes(b"no")

    copy = skill_copy(styles=source)

    carried = {path for path in copy.files if _under(path, STYLES_DIR)}
    assert carried == {
        STYLES_DIR / "one.toml",
        STYLES_DIR / "two.toml",
        STYLES_DIR / "nested" / "three.toml",
    }
    for path in carried:
        assert (source / path.relative_to(STYLES_DIR)).read_bytes() == copy.files[path]


def test_skill_drift_on_a_written_copy_is_clean(tmp_path: Path) -> None:
    root = _written(tmp_path)

    drift = skill_drift(root, skill_copy())

    assert drift.clean


def test_skill_drift_names_a_changed_file_a_deleted_one_and_an_extra_one(
    tmp_path: Path,
) -> None:
    copy = skill_copy()
    root = _written(tmp_path)
    style = next(path for path in copy.files if _under(path, STYLES_DIR))
    (root / REFERENCE_FILE).write_bytes(b"mutated\n")
    (root / style).unlink()
    (root / STYLES_DIR / "extra.toml").write_bytes(b"stray\n")
    (root / "reference" / "notes.md").write_bytes(b"hand-written\n")

    drift = skill_drift(root, copy)

    assert drift.missing == (style,)
    assert drift.differs == (REFERENCE_FILE,)
    assert drift.stray == (STYLES_DIR / "extra.toml",)
    assert not drift.clean


def test_check_skill_raises_one_line_naming_each_drifted_path_and_the_command(
    tmp_path: Path,
) -> None:
    root = _written(tmp_path)
    style = next(path for path in skill_copy().files if _under(path, STYLES_DIR))
    (root / REFERENCE_FILE).write_bytes(b"mutated\n")
    (root / style).unlink()

    with pytest.raises(ReferenceStale) as refusal:
        check_skill(root)

    said = str(refusal.value)
    assert "\n" not in said
    assert REFERENCE_FILE.as_posix() in said
    assert style.as_posix() in said
    assert REGENERATE in said


def test_no_markdown_under_docs_is_generated() -> None:
    generated = [
        path
        for path in sorted(DOCS.rglob("*.md"))
        if any(
            line.strip() == "generated: true"
            for line in path.read_text(encoding="utf-8").splitlines()
        )
    ]

    assert generated == []


def test_the_pointer_names_where_the_reference_went() -> None:
    pointer = (DOCS / "api-reference.md").read_text(encoding="utf-8")

    assert "skills/baumeister/reference/api.md" in pointer
    assert "uv run baumeister reference --write" in pointer
