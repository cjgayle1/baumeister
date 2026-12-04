"""The `init` verb as a person drives it.

The wiring and nothing else: which channel carries what, which exit code, and that a second run
changes nothing. What the plan computes is `tests/test_install.py`'s and the three checks are
`tests/test_install_prerequisites.py`'s.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

import pytest
from typer.testing import CliRunner, Result

from baumeister.assets import AssetCache, AssetCounts, fetch_assets
from baumeister.cli import app
from baumeister.install import Harness, load_bundle
from tests.test_install_prerequisites import make_renderer, make_tools

PATTERN: Final = "baumeister *"


@pytest.fixture
def project(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    temp_cache: AssetCache,
    synthetic_jar: tuple[Path, AssetCounts],
    offline_manifest: None,
) -> Path:
    """A temporary working directory whose three prerequisites are all ready."""
    jar, _ = synthetic_jar
    fetch_assets(temp_cache, jar=jar)
    monkeypatch.setenv("PATH", str(make_tools(tmp_path)))
    monkeypatch.setenv("BAUMEISTER_RENDERER", str(make_renderer(tmp_path)))
    root = tmp_path / "project"
    root.mkdir()
    monkeypatch.chdir(root)
    return root


def snapshot(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def invoke(*arguments: str) -> Result:
    return CliRunner().invoke(app, ["init", *arguments])


def expected_stdout(harness: Harness) -> set[str]:
    skill = f".{harness.value}/skills/baumeister"
    wrote = {f"wrote {skill}/{path}" for path in load_bundle().skill}
    wrote |= {"wrote .gitignore", "wrote AGENTS.md", "made blueprints/"}
    if harness is Harness.OPENCODE:
        wrote |= {"wrote opencode.json"}
    else:
        wrote |= {f"wrote .claude/agents/{path}" for path in load_bundle_agents()}
    return wrote


def load_bundle_agents() -> list[Path]:
    return [Path(path.as_posix()) for path in load_bundle().agents]


def test_init_claude_in_an_empty_directory(project: Path) -> None:
    result = invoke("--claude")

    assert result.exit_code == 0, result.output
    assert set(result.stdout.splitlines()) == expected_stdout(Harness.CLAUDE)
    assert "ready to build" in result.stderr
    assert (project / ".gitignore").read_text(encoding="utf-8").splitlines() == ["runs/"]
    agents_md = (project / "AGENTS.md").read_text(encoding="utf-8")
    assert ".claude/skills/baumeister/SKILL.md" in agents_md
    assert "blueprints/" in agents_md
    assert "runs/" in agents_md


def test_a_second_claude_init_writes_nothing_and_says_so(project: Path) -> None:
    assert invoke("--claude").exit_code == 0
    before = snapshot(project)

    result = invoke("--claude")

    assert result.exit_code == 0
    assert result.stdout == ""
    assert "nothing to write" in result.stderr
    assert f"already holds the baumeister skill for {Harness.CLAUDE.label}" in result.stderr
    assert snapshot(project) == before


def test_init_opencode_in_an_empty_directory(project: Path) -> None:
    result = invoke("--opencode")

    assert result.exit_code == 0, result.output
    assert set(result.stdout.splitlines()) == expected_stdout(Harness.OPENCODE)
    config = json.loads((project / "opencode.json").read_text(encoding="utf-8"))
    assert config["permission"]["bash"][PATTERN] == "allow"
    assert not (project / ".claude").exists()
    agents_md = (project / "AGENTS.md").read_text(encoding="utf-8")
    assert ".opencode/skills/baumeister/SKILL.md" in agents_md


def test_a_second_opencode_init_writes_nothing_and_says_so(project: Path) -> None:
    assert invoke("--opencode").exit_code == 0
    before = snapshot(project)

    result = invoke("--opencode")

    assert result.exit_code == 0
    assert result.stdout == ""
    assert "nothing to write" in result.stderr
    assert f"already holds the baumeister skill for {Harness.OPENCODE.label}" in result.stderr
    assert snapshot(project) == before


@pytest.mark.parametrize("arguments", [(), ("--claude", "--opencode")])
def test_other_than_exactly_one_harness_is_a_usage_error(
    project: Path, arguments: tuple[str, ...]
) -> None:
    result = invoke(*arguments)

    assert result.exit_code == 2
    assert snapshot(project) == {}


@pytest.mark.parametrize(
    ("case", "name"),
    [
        ("no-node", "Node"),
        ("no-renderer", "the renderer's node_modules"),
        ("no-cache", "the asset cache"),
    ],
)
def test_a_missing_prerequisite_is_named_with_its_fix_after_writing(
    project: Path, monkeypatch: pytest.MonkeyPatch, case: str, name: str
) -> None:
    if case == "no-node":
        empty = project.parent / "empty-tools"
        empty.mkdir(exist_ok=True)
        monkeypatch.setenv("PATH", str(empty))
    elif case == "no-renderer":
        monkeypatch.setenv("BAUMEISTER_RENDERER", str(project.parent / "nowhere"))
    else:
        monkeypatch.setenv("BAUMEISTER_CACHE_DIR", str(project.parent / "empty-cache"))

    result = invoke("--claude")

    assert result.exit_code == 1
    assert "not ready to build" in result.stderr
    assert name in result.stderr
    assert (project / ".claude" / "skills" / "baumeister" / "SKILL.md").is_file()
    assert (project / "blueprints").is_dir()


def test_the_verb_is_listed_in_the_top_level_help() -> None:
    result = CliRunner().invoke(app, ["--help"])

    assert "init" in result.stdout
