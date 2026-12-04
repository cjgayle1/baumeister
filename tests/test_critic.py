"""The critic definition, and the one thing it shares with the skill.

`agents/baumeister-critic.md` is a Claude Code subagent definition (P4 D6, D14): the frontmatter
both harnesses' subagent loaders read, `Read` as its only tool so it cannot rebuild or grep its
way to the blueprint, and the same eight-line checklist the skill carries for the OpenCode author
who runs it alone. The rubric table is written in both files on purpose (P4 step 4, P5), and this
test is what keeps the two copies one checklist.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from test_skill_body import EM_DASH, RUBRIC, body, rubric_table
from test_skill_dir import SKILL_FILE, front_matter

REPO_ROOT: Final = Path(__file__).resolve().parent.parent
AGENTS_DIR: Final = REPO_ROOT / "agents"
CRITIC: Final = AGENTS_DIR / "baumeister-critic.md"
FRONT_MATTER_FIELDS: Final = frozenset({"name", "description", "tools"})
ONLY_TOOL: Final = "Read"
RETURN_HEADINGS: Final = ("Scores", "Findings")
FORBIDDEN_FILE: Final = "blueprint.py"


def test_the_critic_is_the_only_file_under_agents() -> None:
    assert CRITIC.is_file()
    assert [path for path in AGENTS_DIR.rglob("*") if path.is_file()] == [CRITIC]


def test_the_frontmatter_is_exactly_name_description_and_tools() -> None:
    fields = front_matter(CRITIC)

    assert set(fields) == FRONT_MATTER_FIELDS
    assert fields["name"] == CRITIC.stem
    assert fields["tools"] == ONLY_TOOL


def test_no_em_dash_anywhere_in_the_file() -> None:
    assert EM_DASH not in body(CRITIC)


def test_the_rubric_table_is_the_skills_table_in_the_same_order() -> None:
    assert rubric_table(CRITIC) == rubric_table(SKILL_FILE) == RUBRIC


def test_the_body_names_the_return_shape_and_the_file_it_never_opens() -> None:
    text = body(CRITIC)

    for heading in RETURN_HEADINGS:
        assert heading in text, heading
    assert FORBIDDEN_FILE in text


def test_the_body_asks_for_no_tool_beyond_read() -> None:
    assert "crop" not in body(CRITIC).lower()
