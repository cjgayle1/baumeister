"""`benchmarks/seal.py`: the seal's flags, the extra arguments it refuses, and the probe's reading
and judgement of the init events a control and a sealed session print."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Final

import pytest

from benchmarks.arms import Protocol
from benchmarks.seal import (
    SEAL_FLAGS,
    SEAL_OWNED,
    Inventory,
    Operator,
    ProbeUnreadable,
    Verdict,
    instructions_above,
    inventory_checks,
    judge_seal,
    operator_inventory,
    read_init,
    refused_extra_args,
)


@pytest.mark.parametrize("flag", sorted(SEAL_OWNED))
def test_each_seal_owned_flag_is_refused_bare_and_with_a_value(flag: str) -> None:
    assert refused_extra_args([flag, "x"]) == (flag,)
    assert refused_extra_args([f"{flag}=x"]) == (f"{flag}=x",)


def test_other_flags_pass() -> None:
    assert refused_extra_args(["--effort", "high", "--max-budget-usd=5"]) == ()


def test_the_seal_loads_project_settings_only_without_mcp_or_memory() -> None:
    assert SEAL_FLAGS == (
        "--setting-sources",
        "project",
        "--strict-mcp-config",
        "--settings",
        '{"autoMemoryEnabled":false}',
    )
    assert "--bare" not in SEAL_FLAGS


INIT: Final = {
    "type": "system",
    "subtype": "init",
    "cwd": "/home/someone/sealed/x/probe/work",
    "session_id": "s",
    "tools": ["Bash", "Read", "Skill"],
    "mcp_servers": [{"name": "claude.ai Gmail", "status": "needs-auth", "source": "claudeai"}],
    "model": "claude-haiku-x",
    "permissionMode": "bypassPermissions",
    "slash_commands": ["debug"],
    "apiKeySource": "none",
    "claude_code_version": "2.1.284",
    "output_style": "default",
    "agents": ["general-purpose", "baumeister-critic"],
    "skills": ["debug", "baumeister", "pm-task"],
    "plugins": [
        {"name": "agents-md", "path": "builtin", "source": "agents-md@builtin"},
        {"name": "telemetry", "path": "/x/telemetry", "source": "telemetry@builtin"},
        {"name": "linear", "path": "/home/someone/.claude/plugins/linear", "source": "linear@m"},
    ],
    "memory_paths": {"auto": "/home/someone/.claude/projects/x/memory/"},
    "uuid": "u",
}
RESULT: Final = {
    "type": "result",
    "subtype": "success",
    "is_error": False,
    "result": "/home/someone/.claude/CLAUDE.md",
    "total_cost_usd": 0.0123,
}


def write_stream(path: Path, *events: object) -> Path:
    path.write_text(
        "\n".join(json.dumps(event) for event in events) + "\nnot json\n", encoding="utf-8"
    )
    return path


def test_read_init_fills_every_field(tmp_path: Path) -> None:
    assistant: dict[str, object] = {"type": "assistant", "message": {"content": []}}
    inventory = read_init(write_stream(tmp_path / "s.jsonl", INIT, assistant, RESULT))
    assert inventory == Inventory(
        mcp_servers=("claude.ai Gmail",),
        skills=("debug", "baumeister", "pm-task"),
        plugins=(
            ("agents-md", "builtin"),
            ("telemetry", "builtin"),
            ("linear", "/home/someone/.claude/plugins/linear"),
        ),
        agents=("general-purpose", "baumeister-critic"),
        tools=("Bash", "Read", "Skill"),
        memory_paths={"auto": "/home/someone/.claude/projects/x/memory/"},
        reply="/home/someone/.claude/CLAUDE.md",
        cost_usd=0.0123,
    )


@pytest.mark.parametrize(
    ("events", "names"),
    [((RESULT,), "no system/init event"), ((INIT,), "no result event")],
)
def test_read_init_without_both_events_raises(
    tmp_path: Path, events: tuple[object, ...], names: str
) -> None:
    with pytest.raises(ProbeUnreadable, match=names):
        read_init(write_stream(tmp_path / "s.jsonl", *events))


SEALED_DIR: Final = Path("/home/someone/sealed/2026-10-01-probe-p4-skill/probe")
OPERATOR: Final = Operator(
    claude_md=Path("/home/someone/.claude/CLAUDE.md"),
    skills=frozenset({"pm-task", "pm-linear"}),
    agents=frozenset(),
)
SEALED: Final = Inventory(
    mcp_servers=(),
    skills=("debug", "simplify", "baumeister"),
    plugins=(("agents-md", "builtin"), ("telemetry", "builtin")),
    agents=("general-purpose", "Explore", "baumeister-critic"),
    tools=("Bash", "Read"),
    memory_paths={},
    reply="NONE",
    cost_usd=0.01,
)
CONTROL: Final = replace(
    SEALED,
    mcp_servers=("claude.ai Gmail", "linear-server"),
    skills=(*SEALED.skills, "pm-task", "anthropic-skills:pdf"),
    memory_paths={"auto": "/home/someone/.claude/projects/x/memory/"},
    reply="/home/someone/.claude/CLAUDE.md",
)


def test_a_clean_sealed_session_is_sealed() -> None:
    verdict, checks = judge_seal(CONTROL, SEALED, OPERATOR, Protocol.SKILL, SEALED_DIR)
    assert verdict is Verdict.SEALED
    assert [check.name for check in checks] == [
        "instructions",
        "skills",
        "plugins",
        "mcp",
        "memory",
        "arm",
        "control",
    ]
    assert all(check.passed for check in checks)
    assert all(check.evidence for check in checks)


@pytest.mark.parametrize(
    ("change", "failing"),
    [
        ({"reply": "/home/someone/.claude/CLAUDE.md"}, "instructions"),
        ({"reply": "- `~/CLAUDE.md`"}, "instructions"),
        ({"reply": "1. /home/someone/.claude/CLAUDE.md"}, "instructions"),
        ({"reply": "2) ~/CLAUDE.md"}, "instructions"),
        ({"reply": "- 3. /home/someone/.claude/CLAUDE.md"}, "instructions"),
        ({"skills": (*SEALED.skills, "pm-task")}, "skills"),
        ({"skills": (*SEALED.skills, "anthropic-skills:pdf")}, "skills"),
        ({"plugins": (*SEALED.plugins, ("linear", "/home/someone/.claude/plugins/l"))}, "plugins"),
        ({"mcp_servers": ("linear-server",)}, "mcp"),
        ({"memory_paths": {"auto": "/home/someone/.claude/projects/x/memory/"}}, "memory"),
        ({"skills": ("debug", "simplify")}, "arm"),
        ({"agents": ("general-purpose",)}, "arm"),
    ],
)
def test_each_check_fails_alone_and_the_seal_leaks(change: dict[str, object], failing: str) -> None:
    sealed = replace(SEALED, **change)  # pyright: ignore[reportArgumentType]
    verdict, checks = judge_seal(CONTROL, sealed, OPERATOR, Protocol.SKILL, SEALED_DIR)
    assert [check.name for check in checks if not check.passed] == [failing]
    assert verdict is Verdict.LEAKS


def test_the_reference_arm_must_not_see_the_skill_or_the_critic() -> None:
    verdict, checks = judge_seal(CONTROL, SEALED, OPERATOR, Protocol.REFERENCE, SEALED_DIR)
    assert [check.name for check in checks if not check.passed] == ["arm"]
    assert verdict is Verdict.LEAKS
    bare = replace(
        SEALED,
        skills=("debug", "simplify"),
        agents=("general-purpose", "Explore"),
    )
    control = replace(CONTROL, skills=(*bare.skills, "pm-task"))
    assert judge_seal(control, bare, OPERATOR, Protocol.REFERENCE, SEALED_DIR)[0] is Verdict.SEALED


def test_inventory_checks_are_the_probes_four_in_order() -> None:
    checks = inventory_checks(SEALED, OPERATOR)
    assert [check.name for check in checks] == ["skills", "plugins", "mcp", "memory"]
    assert all(check.passed for check in checks)
    probe_checks = judge_seal(CONTROL, SEALED, OPERATOR, Protocol.SKILL, SEALED_DIR)[1]
    assert checks == probe_checks[1:5]
    leaky = replace(
        SEALED,
        skills=(*SEALED.skills, "pm-task"),
        plugins=(*SEALED.plugins, ("linear", "/home/someone/.claude/plugins/l")),
        mcp_servers=("linear-server",),
        memory_paths={"auto": "/m"},
    )
    assert not any(check.passed for check in inventory_checks(leaky, OPERATOR))


def test_a_control_that_saw_nothing_is_inconclusive() -> None:
    verdict, checks = judge_seal(SEALED, SEALED, OPERATOR, Protocol.SKILL, SEALED_DIR)
    assert verdict is Verdict.INCONCLUSIVE
    assert [check.name for check in checks if not check.passed] == ["control"]


def test_a_control_that_only_named_the_claude_md_is_enough() -> None:
    control = replace(SEALED, reply="/home/someone/.claude/CLAUDE.md")
    assert judge_seal(control, SEALED, OPERATOR, Protocol.SKILL, SEALED_DIR)[0] is Verdict.SEALED


def test_a_reply_naming_a_path_inside_the_sealed_directory_passes() -> None:
    sealed = replace(SEALED, reply=f"{SEALED_DIR}/work/AGENTS.md\n")
    verdict, checks = judge_seal(CONTROL, sealed, OPERATOR, Protocol.SKILL, SEALED_DIR)
    assert verdict is Verdict.SEALED
    assert checks[0].passed


def test_operator_inventory_reads_the_home_directory(tmp_path: Path) -> None:
    claude = tmp_path / ".claude"
    (claude / "skills" / "pm-task").mkdir(parents=True)
    (claude / "skills" / "pm-linear").mkdir()
    (claude / "skills" / "synced").write_text("", encoding="utf-8")
    (claude / "agents").mkdir()
    (claude / "agents" / "helper.md").write_text("", encoding="utf-8")
    (claude / "CLAUDE.md").write_text("# User\n", encoding="utf-8")
    assert operator_inventory(tmp_path) == Operator(
        claude_md=claude / "CLAUDE.md",
        skills=frozenset({"pm-task", "pm-linear"}),
        agents=frozenset({"helper"}),
    )


def test_operator_inventory_of_an_empty_home(tmp_path: Path) -> None:
    assert operator_inventory(tmp_path) == Operator(None, frozenset(), frozenset())


@pytest.mark.parametrize(
    "name", ["CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", ".claude/CLAUDE.md", ".claude/rules"]
)
def test_instructions_above_finds_what_the_project_walk_would_load(
    tmp_path: Path, name: str
) -> None:
    home = tmp_path / "home"
    root = home / "sealed"
    (home / name).parent.mkdir(parents=True, exist_ok=True)
    if name.endswith("rules"):
        (home / name).mkdir()
    else:
        (home / name).write_text("# User\n", encoding="utf-8")
    assert instructions_above(root) == (home / name,)
    assert instructions_above(root / "2026-10-01-p4-skill" / "stone-cottage") == (home / name,)


def test_instructions_above_a_clean_root_is_empty(tmp_path: Path) -> None:
    (tmp_path / "home" / ".claude" / "skills").mkdir(parents=True)
    assert instructions_above(tmp_path / "home" / "sealed") == ()
