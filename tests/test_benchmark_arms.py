"""The arm files under `benchmarks/arms/` and the loader that refuses a malformed one."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Final

import pytest
import yaml

from benchmarks.arms import ARMS_DIR, ArmInvalid, HarnessName, Protocol, known_arms, load_arm

RUBRIC_LINES: Final = (
    "Massing and silhouette",
    "Depth and texture",
    "Palette",
    "Roof",
    "Openings",
    "Interior",
    "Fidelity to prompt",
    "Would a builder claim it",
)


def test_known_arms_are_the_two_shipped() -> None:
    assert known_arms() == ("p3-protocol", "p4-skill")


@pytest.mark.parametrize(
    ("name", "protocol"), [("p4-skill", Protocol.SKILL), ("p3-protocol", Protocol.REFERENCE)]
)
def test_shipped_arm_loads(name: str, protocol: Protocol) -> None:
    arm = load_arm(name)
    assert arm.name == name
    assert arm.protocol is protocol
    assert arm.harness is HarnessName.CLAUDE_CODE
    assert arm.ref == "HEAD"
    assert arm.model == "opus"
    assert arm.path == ARMS_DIR / f"{name}.yaml"
    assert arm.sha256 == hashlib.sha256(arm.path.read_bytes()).hexdigest()


def test_skill_arm_gives_the_prompt_verbatim() -> None:
    arm = load_arm("p4-skill")
    assert arm.prompt_for("a hut") == "a hut"
    assert dict(arm.files) == {}


def test_reference_arm_prompt_names_its_files_and_the_finish() -> None:
    arm = load_arm("p3-protocol")
    text = arm.prompt_for("a stone cottage with a mossy roof")
    assert text.count("a stone cottage with a mossy roof") == 1
    assert "{prompt}" not in text
    for named in ("reference.md", "rubric.md", "## Delivered", "final.schem", "blueprints/"):
        assert named in text, named
    for unnamed in ("skill", "style", "critic", "checklist"):
        assert unnamed not in text.lower(), unnamed


def test_reference_arm_prompt_is_not_formatted() -> None:
    assert "{x}" in load_arm("p3-protocol").prompt_for("{x}")


def test_reference_arm_rubric_holds_the_eight_lines() -> None:
    rubric = load_arm("p3-protocol").files["rubric.md"]
    assert list(load_arm("p3-protocol").files) == ["rubric.md"]
    for line in RUBRIC_LINES:
        assert f"- **{line}**:" in rubric, line
    assert rubric.count("\n- **") == len(RUBRIC_LINES)


VALID: Final = {
    "name": "bad",
    "description": "an arm for a test",
    "ref": "HEAD",
    "protocol": "reference",
    "harness": "claude-code",
    "model": "opus",
    "session_prompt": "build {prompt}",
    "files": {"rubric.md": "# The rubric\n"},
}


def write_arm(directory: Path, changes: dict[str, object], stem: str = "bad") -> None:
    fields: dict[str, object] = {**VALID, "name": stem, **changes}
    for key, value in changes.items():
        if value is None:
            del fields[key]
    (directory / f"{stem}.yaml").write_text(yaml.safe_dump(fields), encoding="utf-8")


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"style": "x"}, "unknown: style"),
        ({"files": None}, "missing: files"),
        ({"name": "other"}, "name"),
        ({"protocol": "agent-sdk"}, "protocol"),
        ({"harness": "opencode"}, "harness"),
        ({"model": ""}, "model"),
        ({"ref": 7}, "ref"),
        ({"description": " "}, "description"),
        ({"session_prompt": "build it"}, "session_prompt"),
        ({"session_prompt": "{prompt} and {prompt}"}, "session_prompt"),
        ({"files": ["rubric.md"]}, "files"),
        ({"files": {"rubric.md": "x", "sub/notes.md": "x"}}, "files name 'sub/notes.md'"),
        ({"files": {"rubric.md": "x", ".hidden": "x"}}, "files name '.hidden'"),
        ({"files": {"rubric.md": "x", "reference.md": "x"}}, "files name 'reference.md'"),
        ({"files": {"rubric.md": "x", "AGENTS.md": "x"}}, "files name 'AGENTS.md'"),
        ({"files": {"rubric.md": "x", "CLAUDE.md": "x"}}, "files name 'CLAUDE.md'"),
        ({"files": {"rubric.md": "x", "blueprints": "x"}}, "files name 'blueprints'"),
        ({"files": {"rubric.md": "x", "runs": "x"}}, "files name 'runs'"),
        ({"files": {"rubric.md": 3}}, "files 'rubric.md'"),
        ({"files": {"notes.md": "x"}}, "files must hold rubric.md"),
        ({"protocol": "skill"}, "files must be empty"),
    ],
)
def test_malformed_arm_is_refused_naming_the_file_and_field(
    tmp_path: Path, changes: dict[str, object], field: str
) -> None:
    write_arm(tmp_path, changes)
    with pytest.raises(ArmInvalid) as refused:
        load_arm("bad", tmp_path)
    assert str(tmp_path / "bad.yaml") in str(refused.value)
    assert field in str(refused.value)


def test_valid_arm_in_a_directory_loads(tmp_path: Path) -> None:
    write_arm(tmp_path, {}, "fine")
    assert load_arm("fine", tmp_path).files["rubric.md"] == "# The rubric\n"


def test_not_a_mapping_is_refused(tmp_path: Path) -> None:
    (tmp_path / "bad.yaml").write_text("- one\n", encoding="utf-8")
    with pytest.raises(ArmInvalid, match="expected a mapping"):
        load_arm("bad", tmp_path)


@pytest.mark.parametrize("name", ["nope", "../p4-skill", "P4-Skill"])
def test_unknown_arm_is_refused_with_the_known_names(name: str) -> None:
    with pytest.raises(ArmInvalid, match="known: p3-protocol, p4-skill"):
        load_arm(name)
