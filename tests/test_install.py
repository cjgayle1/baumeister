"""The bundle and the install plan.

The seam is `load_bundle` and `plan_install`: where the hand-written half comes from in a wheel
and in a checkout, how the installed skill is composed, and what a directory needs to become an
installed one. The verb that drives them is `tests/test_cli_init.py`'s and the three
prerequisites are `tests/test_install_prerequisites.py`'s.
"""

from __future__ import annotations

import json
import shutil
import tomllib
from pathlib import Path, PurePosixPath
from typing import Final

import pytest

from baumeister.install import (
    BUNDLE_PATH,
    SKILL_SOURCE,
    Action,
    Harness,
    InitRefused,
    apply_install,
    load_bundle,
    plan_install,
)
from baumeister.reference import REFERENCE_FILE, SKILL_DIR, STYLES_DIR, skill_copy

SCHEMA: Final = "https://opencode.ai/config.json"
PATTERN: Final = "baumeister *"
SNIPPET: Final = '{"permission": {"bash": {"baumeister *": "allow"}}}'
SKILL_PATHS: Final = {
    Harness.CLAUDE: PurePosixPath(".claude/skills/baumeister"),
    Harness.OPENCODE: PurePosixPath(".opencode/skills/baumeister"),
}


def make_source(tmp_path: Path) -> Path:
    """A fake bundle root: one hand-written skill file the generator does not own, a stale
    reference, a stray style, and one agent."""
    root = tmp_path / "source"
    skill = root / Path(SKILL_SOURCE.as_posix())
    (skill / "reference").mkdir(parents=True)
    (skill / "styles").mkdir()
    (skill / "notes").mkdir()
    (skill / "SKILL.md").write_bytes(b"hand written\n")
    (skill / "reference" / "api.md").write_bytes(b"stale\n")
    (skill / "styles" / "old.toml").write_bytes(b"stray\n")
    (skill / "notes" / "extra.md").write_bytes(b"hand written notes\n")
    (root / "agents").mkdir()
    (root / "agents" / "critic.md").write_bytes(b"critic\n")
    return root


def snapshot(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def test_a_bundle_composes_the_hand_written_half_with_the_generated_one(tmp_path: Path) -> None:
    bundle = load_bundle(make_source(tmp_path))
    copy = skill_copy()

    assert bundle.skill[PurePosixPath("SKILL.md")] == b"hand written\n"
    assert bundle.skill[PurePosixPath("notes/extra.md")] == b"hand written notes\n"
    assert bundle.skill[REFERENCE_FILE] == copy.files[REFERENCE_FILE]
    styles = {p: b for p, b in bundle.skill.items() if p == STYLES_DIR or _under(p, STYLES_DIR)}
    mirrored = {p: b for p, b in copy.files.items() if p == STYLES_DIR or _under(p, STYLES_DIR)}
    assert styles == mirrored
    assert PurePosixPath("styles/old.toml") not in bundle.skill
    assert bundle.agents == {PurePosixPath("critic.md"): b"critic\n"}
    assert bundle.origin is None


def test_a_bundle_without_agents_carries_none(tmp_path: Path) -> None:
    root = make_source(tmp_path)
    shutil.rmtree(root / "agents")

    assert load_bundle(root).agents == {}


def test_the_checkout_bundle_holds_the_committed_skill_tree() -> None:
    bundle = load_bundle()

    assert bundle.origin is not None
    assert (bundle.origin / SKILL_DIR).is_dir()
    for path, body in bundle.skill.items():
        assert (SKILL_DIR / path).read_bytes() == body


@pytest.mark.parametrize("harness", list(Harness))
def test_the_plan_on_an_empty_directory_names_exactly_the_table(
    tmp_path: Path, harness: Harness
) -> None:
    bundle = load_bundle(make_source(tmp_path))
    root = tmp_path / harness.value

    plan = plan_install(root, harness, bundle)

    skill = SKILL_PATHS[harness]
    expected = {skill / path for path in bundle.skill} | {
        PurePosixPath("blueprints"),
        PurePosixPath(".gitignore"),
        PurePosixPath("AGENTS.md"),
    }
    if harness is Harness.CLAUDE:
        expected |= {PurePosixPath(".claude/agents/critic.md")}
    else:
        expected |= {PurePosixPath("opencode.json")}
    assert {change.path for change in plan.changes} == expected
    made = {change.path for change in plan.changes if change.action is Action.MAKE_DIR}
    assert made == {PurePosixPath("blueprints")}

    apply_install(root, plan)
    second = plan_install(root, harness, bundle)
    assert second.empty
    before = snapshot(root)
    apply_install(root, second)
    assert snapshot(root) == before


def test_a_stray_skill_file_is_removed_and_a_user_agent_is_kept(tmp_path: Path) -> None:
    bundle = load_bundle(make_source(tmp_path))
    root = tmp_path / "project"
    apply_install(root, plan_install(root, Harness.CLAUDE, bundle))
    stray = root / ".claude" / "skills" / "baumeister" / "styles" / "extra.toml"
    stray.write_bytes(b"stray\n")
    mine = root / ".claude" / "agents" / "mine.md"
    mine.write_bytes(b"mine\n")

    plan = plan_install(root, Harness.CLAUDE, bundle)
    apply_install(root, plan)

    removed = [change.path for change in plan.changes if change.action is Action.REMOVE]
    assert removed == [PurePosixPath(".claude/skills/baumeister/styles/extra.toml")]
    assert not stray.exists()
    assert mine.read_bytes() == b"mine\n"


@pytest.mark.parametrize("spelling", ["runs", "runs/", "/runs", "/runs/"])
def test_a_gitignore_that_already_ignores_runs_is_left_alone(tmp_path: Path, spelling: str) -> None:
    root = tmp_path / "project"
    root.mkdir()
    (root / ".gitignore").write_text(f"node_modules\n{spelling}\n", encoding="utf-8")

    plan = plan_install(root, Harness.CLAUDE, load_bundle(make_source(tmp_path)))

    assert all(change.path != PurePosixPath(".gitignore") for change in plan.changes)


def test_a_gitignore_without_a_trailing_newline_gains_one(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    (root / ".gitignore").write_text("node_modules", encoding="utf-8")

    plan = plan_install(root, Harness.CLAUDE, load_bundle(make_source(tmp_path)))
    apply_install(root, plan)

    assert (root / ".gitignore").read_bytes() == b"node_modules\nruns/\n"


def test_agents_md_keeps_its_content_and_gains_the_line_once(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    (root / "AGENTS.md").write_text("existing\n", encoding="utf-8")

    plan = plan_install(root, Harness.CLAUDE, load_bundle(make_source(tmp_path)))
    apply_install(root, plan)
    content = (root / "AGENTS.md").read_text(encoding="utf-8")

    assert content.startswith("existing\n")
    assert content.count(".claude/skills/baumeister/SKILL.md") == 1
    assert "blueprints/" in content
    assert "runs/" in content


def test_opencode_json_with_other_keys_is_merged_in_order(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    before = {
        "$schema": SCHEMA,
        "model": "zai-coding-plan/glm-5.3-flash",
        "permission": {"bash": {"rm *": "ask"}},
    }
    (root / "opencode.json").write_text(json.dumps(before, indent=2) + "\n", encoding="utf-8")

    plan = plan_install(root, Harness.OPENCODE, load_bundle(make_source(tmp_path)))
    apply_install(root, plan)

    config = json.loads((root / "opencode.json").read_text(encoding="utf-8"))
    assert list(config) == ["$schema", "model", "permission"]
    bash = config["permission"]["bash"]
    assert list(bash) == ["rm *", PATTERN]
    assert bash[PATTERN] == "allow"


def test_opencode_json_without_a_permission_key_gains_one(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    before = {"$schema": SCHEMA, "model": "x"}
    (root / "opencode.json").write_text(json.dumps(before) + "\n", encoding="utf-8")

    plan = plan_install(root, Harness.OPENCODE, load_bundle(make_source(tmp_path)))
    apply_install(root, plan)

    config = json.loads((root / "opencode.json").read_text(encoding="utf-8"))
    assert list(config) == ["$schema", "model", "permission"]
    assert config["permission"] == {"bash": {PATTERN: "allow"}}
    assert plan.notes == ()


def test_opencode_json_with_a_permission_but_no_bash_gains_one(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    before = {"permission": {"edit": "ask"}}
    (root / "opencode.json").write_text(json.dumps(before) + "\n", encoding="utf-8")

    plan = plan_install(root, Harness.OPENCODE, load_bundle(make_source(tmp_path)))
    apply_install(root, plan)

    config = json.loads((root / "opencode.json").read_text(encoding="utf-8"))
    assert config["permission"] == {"edit": "ask", "bash": {PATTERN: "allow"}}


def test_a_permission_in_a_form_that_cannot_be_merged_is_left_with_a_note(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    text = json.dumps({"permission": {"bash": "ask"}}) + "\n"
    (root / "opencode.json").write_text(text, encoding="utf-8")

    plan = plan_install(root, Harness.OPENCODE, load_bundle(make_source(tmp_path)))
    apply_install(root, plan)

    assert all(change.path != PurePosixPath("opencode.json") for change in plan.changes)
    assert len(plan.notes) == 1
    assert "permission.bash" in plan.notes[0]
    assert (root / "opencode.json").read_text(encoding="utf-8") == text


def test_an_existing_baumeister_pattern_is_left_and_reported(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    before = {"permission": {"bash": {PATTERN: "ask"}}}
    text = json.dumps(before, indent=2) + "\n"
    (root / "opencode.json").write_text(text, encoding="utf-8")

    plan = plan_install(root, Harness.OPENCODE, load_bundle(make_source(tmp_path)))
    apply_install(root, plan)

    assert all(change.path != PurePosixPath("opencode.json") for change in plan.changes)
    assert len(plan.notes) == 1
    assert PATTERN in plan.notes[0]
    assert (root / "opencode.json").read_text(encoding="utf-8") == text
    assert json.loads(text)["permission"]["bash"][PATTERN] == "ask"


def test_an_unparseable_opencode_json_is_never_written(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    (root / "opencode.json").write_text("{not json", encoding="utf-8")

    plan = plan_install(root, Harness.OPENCODE, load_bundle(make_source(tmp_path)))
    apply_install(root, plan)

    assert all(change.path != PurePosixPath("opencode.json") for change in plan.changes)
    assert any(SNIPPET in note for note in plan.notes)
    assert (root / "opencode.json").read_text(encoding="utf-8") == "{not json"


def test_only_a_jsonc_is_a_note_and_no_opencode_json_is_planned(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    (root / "opencode.jsonc").write_text("{}\n", encoding="utf-8")

    plan = plan_install(root, Harness.OPENCODE, load_bundle(make_source(tmp_path)))
    apply_install(root, plan)

    assert all(change.path != PurePosixPath("opencode.json") for change in plan.changes)
    assert any(SNIPPET in note for note in plan.notes)
    assert not (root / "opencode.json").exists()


def test_blueprints_as_a_file_refuses_and_touches_nothing(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    (root / "blueprints").write_text("not a directory\n", encoding="utf-8")

    with pytest.raises(InitRefused) as refusal:
        plan_install(root, Harness.CLAUDE, load_bundle(make_source(tmp_path)))

    assert "blueprints" in str(refusal.value)
    assert (root / "blueprints").read_text(encoding="utf-8") == "not a directory\n"
    assert not (root / ".claude").exists()


def test_a_gitignore_and_agents_md_keep_their_bytes_when_a_line_is_added(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    (root / ".gitignore").write_bytes(b"node_modules\r\n*.pyc\r\n")
    (root / "AGENTS.md").write_bytes(b"# caf\xe9 notes\n")
    bundle = load_bundle(make_source(tmp_path))

    apply_install(root, plan_install(root, Harness.CLAUDE, bundle))

    assert (root / ".gitignore").read_bytes() == b"node_modules\r\n*.pyc\r\nruns/\n"
    assert (root / "AGENTS.md").read_bytes().startswith(b"# caf\xe9 notes\nMinecraft builds")


@pytest.mark.parametrize("name", [".gitignore", "AGENTS.md"])
def test_a_directory_where_a_scaffold_file_belongs_refuses_and_touches_nothing(
    tmp_path: Path, name: str
) -> None:
    root = tmp_path / "project"
    (root / name).mkdir(parents=True)
    bundle = load_bundle(make_source(tmp_path))

    with pytest.raises(InitRefused, match=name):
        plan_install(root, Harness.CLAUDE, bundle)

    assert snapshot(root) == {}


def test_a_directory_named_opencode_json_refuses(tmp_path: Path) -> None:
    root = tmp_path / "project"
    (root / "opencode.json").mkdir(parents=True)
    bundle = load_bundle(make_source(tmp_path))

    with pytest.raises(InitRefused, match=r"opencode\.json"):
        plan_install(root, Harness.OPENCODE, bundle)


def test_the_checkout_itself_refuses() -> None:
    bundle = load_bundle()

    assert bundle.origin is not None
    with pytest.raises(InitRefused):
        plan_install(bundle.origin, Harness.CLAUDE, bundle)


def test_the_wheel_sources_agree_with_the_bundle_constant() -> None:
    data = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    wheel = data["tool"]["hatch"]["build"]["targets"]["wheel"]
    base = "/".join(("baumeister", *BUNDLE_PATH))

    assert wheel["sources"]["skills/baumeister"] == f"{base}/skills/baumeister"
    assert wheel["sources"]["agents"] == f"{base}/agents"
    assert "skills/baumeister" in wheel["only-include"]
    assert "agents" in wheel["only-include"]


def _under(path: PurePosixPath, directory: PurePosixPath) -> bool:
    return path.parts[: len(directory.parts)] == directory.parts
