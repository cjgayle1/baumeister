"""The skill directory as a well-formed skill.

What both harnesses require of the directory regardless of what the skill says: the frontmatter
fields come from the allowed set, the name is the directory's name, the description is there and
short, and nothing in the directory is a symlink, because a plugin install copies the directory
and a symlink reaching out of it would not survive the copy. Parsed as key: value lines between
the two fences; no YAML dependency.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from baumeister.reference import SKILL_DIR

SKILL_FILE: Final = SKILL_DIR / "SKILL.md"
ALLOWED_FIELDS: Final = frozenset(
    {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
)


def front_matter(path: Path = SKILL_FILE) -> dict[str, str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "---", f"{path.name} does not open with a front matter fence"
    end = lines.index("---", 1)
    fields: dict[str, str] = {}
    for line in lines[1:end]:
        key, fence, value = line.partition(":")
        assert fence, f"front matter line is not key: value: {line}"
        fields[key.strip()] = value.strip()
    return fields


def test_the_frontmatter_fields_are_from_the_allowed_set() -> None:
    assert set(front_matter()) <= ALLOWED_FIELDS


def test_the_name_is_the_directory_name() -> None:
    assert front_matter()["name"] == SKILL_DIR.name


def test_the_description_is_present_and_short() -> None:
    description = front_matter()["description"]

    assert description
    assert len(description) < 1024


def test_no_path_under_the_skill_directory_is_a_symlink() -> None:
    assert SKILL_DIR.is_dir()

    for path in SKILL_DIR.rglob("*"):
        assert not path.is_symlink(), path
