"""The skill body, held to the code under it.

A hand-written skill drifts from the code in one way: it names a command, a flag, a view or a
style key that no longer exists. These tests read every code span in `SKILL.md` and resolve each
one against the seam it claims: the CLI through `CliRunner`, the view grammar through
`parse_view`, the style file through the loader. The rubric table and the named things the work
order asks for are held by grep, since nothing in the code can vouch for prose.
"""

from __future__ import annotations

import re
from dataclasses import fields
from pathlib import Path
from typing import Final

from typer.testing import CliRunner

from baumeister.cli import app
from baumeister.reference import SKILL_DIR
from baumeister.style import Part, Proportions, default_style
from baumeister.views import parse_view
from conftest import PLAIN_HELP_ENV, help_text
from test_skill_dir import SKILL_FILE, front_matter

REPO_ROOT: Final = Path(__file__).resolve().parent.parent
CRITIC_FILE: Final = REPO_ROOT / "agents" / "baumeister-critic.md"
LINE_LIMIT: Final = 500
EM_DASH: Final = "\u2014"
FRONT_MATTER_FIELDS: Final = frozenset({"name", "description", "compatibility"})
RUBRIC: Final = (
    "massing",
    "depth",
    "palette",
    "roof",
    "openings",
    "interior",
    "fidelity",
    "builder",
)
NAMED: Final = ("iso_090", "iso_180", "origin", "blueprints/", "runs/", "final.schem")

CODE_SPAN: Final = re.compile(r"`([^`\n]+)`")
COMMAND_WORD: Final = re.compile(r"^[a-z]+$")
FLAG: Final = re.compile(r"^--[a-z-]+$")
VIEW: Final = re.compile(r"^(?:iso_\d{3}|top|cut_y\d+|sec_[xz]\d+_[nsew])$")
STYLE_KEY: Final = re.compile(
    r"^(prose|parts|alternates|techniques|proportions)\.([a-z_]+)(?:\.([a-z_]+))?$"
)
VIEW_SEPARATOR: Final = ","
TABLE_ROW: Final = "|"
HEADER_ROWS: Final = 2
WIDE_HELP_ENV: Final = {**PLAIN_HELP_ENV, "COLUMNS": "200"}
"""Wide enough that the options panel never wraps a flag away from its own line."""
RETIRED_COUNT: Final = "five to fifteen"
PALETTE_COUNT: Final = "at most four choices a part"
AGENT_READ: Final = (
    SKILL_FILE,
    SKILL_DIR / "reference" / "api.md",
    SKILL_DIR / "styles" / "rustic-medieval.toml",
    CRITIC_FILE,
)


def body(path: Path = SKILL_FILE) -> str:
    return path.read_text(encoding="utf-8")


def code_spans(path: Path = SKILL_FILE) -> list[str]:
    return CODE_SPAN.findall(body(path))


def commands(path: Path = SKILL_FILE) -> list[tuple[list[str], list[str]]]:
    """Every `baumeister ...` span as (the command words, the flags it names)."""
    found: list[tuple[list[str], list[str]]] = []
    for span in code_spans(path):
        tokens = span.split()
        if not tokens or tokens[0] != "baumeister":
            continue
        words: list[str] = []
        for token in tokens[1:]:
            if not COMMAND_WORD.match(token):
                break
            words.append(token)
        flags = [token for token in tokens[1:] if FLAG.match(token)]
        found.append((words, flags))
    return found


def first_columns(path: Path) -> list[tuple[str, ...]]:
    """The first column of every markdown table in the file, header and separator dropped."""
    tables: list[tuple[str, ...]] = []
    rows: list[str] = []
    for line in (*body(path).splitlines(), ""):
        if line.startswith(TABLE_ROW):
            rows.append(line)
            continue
        if rows:
            tables.append(tuple(_first_cell(row) for row in rows[HEADER_ROWS:]))
            rows = []
    return tables


def rubric_table(path: Path) -> tuple[str, ...]:
    """The one table whose first column is the rubric's eight names, in the file's order."""
    matching = [column for column in first_columns(path) if set(column) == set(RUBRIC)]
    assert len(matching) == 1, f"{path.name} carries {len(matching)} rubric tables, not one"
    return matching[0]


def _first_cell(row: str) -> str:
    return row.strip().strip(TABLE_ROW).split(TABLE_ROW)[0].strip().strip("`")


def test_the_body_is_under_the_line_limit() -> None:
    assert len(body().splitlines()) < LINE_LIMIT


def test_the_frontmatter_is_exactly_name_description_and_compatibility() -> None:
    assert set(front_matter()) == FRONT_MATTER_FIELDS


def test_no_em_dash_anywhere_in_the_file() -> None:
    assert EM_DASH not in body()


def test_every_command_the_skill_names_resolves_against_the_cli() -> None:
    named = commands()
    assert named, "the skill names no baumeister command"

    for words, flags in named:
        result = CliRunner().invoke(app, [*words, "--help"], env=WIDE_HELP_ENV)
        assert result.exit_code == 0, f"baumeister {' '.join(words)} --help: {result.output}"
        text = help_text(result.stdout)
        for flag in flags:
            assert flag in text, f"baumeister {' '.join(words)} has no {flag}"


def test_every_view_name_the_skill_names_parses() -> None:
    names = [
        part.strip()
        for span in code_spans()
        for part in span.split(VIEW_SEPARATOR)
        if VIEW.match(part.strip())
    ]
    assert {"iso_090", "iso_180", "top"} <= set(names)

    for name in names:
        parse_view(name)


def test_every_style_key_the_skill_cites_loads() -> None:
    style = default_style()
    proportion_keys = {field.name for field in fields(Proportions)}
    cited = [match for span in code_spans() if (match := STYLE_KEY.match(span))]
    assert cited, "the skill cites no style key"

    for match in cited:
        table, key, name = match.groups()
        if table == "prose":
            assert key in style.prose, match.group(0)
        elif table == "parts":
            style.materials(Part(key))
        elif table == "alternates":
            assert name is not None, match.group(0)
            style.materials(Part(key), alternate=name)
        elif table == "techniques":
            assert key in style.techniques, match.group(0)
        else:
            assert key in proportion_keys, match.group(0)


def test_the_rubric_lines_are_one_table_in_the_evaluation_order() -> None:
    assert rubric_table(SKILL_FILE) == RUBRIC


def test_the_body_names_what_the_work_order_and_the_notes_name() -> None:
    text = body()

    for name in NAMED:
        assert name in text, name


def test_the_palette_count_is_stated_once_in_the_reference() -> None:
    texts = {path: " ".join(path.read_text(encoding="utf-8").split()) for path in AGENT_READ}

    for path, text in texts.items():
        assert RETIRED_COUNT not in text, path

    stated = [path for path, text in texts.items() if PALETTE_COUNT in text]
    assert stated == [SKILL_DIR / "reference" / "api.md"]
