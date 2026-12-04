"""The seal every benchmark session runs under, and the probe that proves it (P5 D4, D5 amended).

A sealed session loads only the sealed directory's project settings, which is where `baumeister
init` puts the skill and the critic. Three `claude -p` flags do it, checked on Claude Code 2.1.284
and proved again by `--probe` on whatever version runs a set:

- `--setting-sources project` loads project settings only. The user's settings, and with them
  `~/.claude/CLAUDE.md`, user skills, user agents and the plugins they enable, are not read.
- `--strict-mcp-config` uses only the MCP servers given by `--mcp-config`, and none is given, so
  user, project and account (claude.ai connector) servers are all left out.
- `--settings '{"autoMemoryEnabled":false}'` turns auto-memory off. Without it a session gets a
  memory store keyed by its directory, which a resumed or forced attempt in the same sealed path
  would read.

The flags are not enough on their own. Claude Code walks from the working directory up to the
filesystem root and loads `<dir>/CLAUDE.md`, `<dir>/.claude/CLAUDE.md` and `<dir>/.claude/rules/`
of every ancestor as the project's instructions, which project settings keep. A sealed directory
under the home directory therefore loads `~/.claude/CLAUDE.md` as a project file (the first live
probe, on 2.1.287, showed it). So the sealed root lives outside the home directory, and
`instructions_above` refuses any root with such a file above it.

What is left is Claude Code's own: its bundled skills, its built-in agents and its built-in
plugins. They are part of what "claude-code at version X" means, and the probe records them by
name so a CLI upgrade that changes them shows up.

The probe proves it for one arm. It runs the same question twice in one provisioned sealed
directory, once unsealed as a control and once sealed, each with `--output-format stream-json
--verbose`, and reads the `system/init` event Claude Code prints first: the MCP servers, skills,
plugins, agents and memory paths the session was given. The model plays no part in that event.
Only the instructions check reads the model's answer, and the control shows the question can see
the operator's `CLAUDE.md`, so an empty sealed answer means something.

Not used: `--bare` reads auth only from `ANTHROPIC_API_KEY` or an apiKeyHelper, never OAuth, so a
subscription box never reaches the model, and it stops CLAUDE.md discovery in the project too.
`--safe-mode` drops project skills, so the arm's own skill would vanish. `--restricted` removes
Bash and refuses `bypassPermissions`. `--disable-slash-commands` turns every skill off.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final, cast

from benchmarks.arms import Protocol

SEAL_NAME: Final = "project-settings-only"
SEALED_ROOT: Final = Path("/var/tmp/baumeister-sealed")
SEAL_FLAGS: Final = (
    "--setting-sources",
    "project",
    "--strict-mcp-config",
    "--settings",
    '{"autoMemoryEnabled":false}',
)
SEAL_OWNED: Final = frozenset(
    {
        "--model",
        "--setting-sources",
        "--strict-mcp-config",
        "--settings",
        "--mcp-config",
        "--plugin-dir",
        "--add-dir",
        "--agents",
        "--system-prompt",
        "--system-prompt-file",
        "--append-system-prompt",
        "--append-system-prompt-file",
        "--bare",
        "--safe-mode",
    }
)


ANCESTOR_INSTRUCTIONS: Final = (
    "CLAUDE.md",
    "CLAUDE.local.md",
    "AGENTS.md",
    ".claude/CLAUDE.md",
    ".claude/rules",
)


def refused_extra_args(args: Sequence[str]) -> tuple[str, ...]:
    """The extra arguments that are a flag the seal or the arm owns, bare or as `--flag=value`."""
    return tuple(arg for arg in args if arg.split("=", 1)[0] in SEAL_OWNED)


def inside_work_tree(path: Path) -> bool:
    return any((ancestor / ".git").exists() for ancestor in (path, *path.parents))


def sealed_root_refusal(root: Path) -> str | None:
    """Why `root` cannot hold sealed directories: inside a work tree, or under instructions."""
    if inside_work_tree(root):
        return f"--sealed-root {root} is inside a git work tree; sealed means none"
    above = instructions_above(root)
    if above:
        return (
            f"--sealed-root {root} has instructions above it that Claude Code loads as "
            f"the project's: {', '.join(map(str, above))}; use a root outside the home "
            f"directory, such as the default {SEALED_ROOT}"
        )
    return None


def instructions_above(directory: Path) -> tuple[Path, ...]:
    """The instructions a session in `directory`, or anywhere under it, would load from above."""
    return tuple(
        ancestor / name
        for ancestor in (directory, *directory.parents)
        for name in ANCESTOR_INSTRUCTIONS
        if (ancestor / name).exists()
    )


ENCODING: Final = "utf-8"
BUILTIN: Final = "builtin"
BUILTIN_SUFFIX: Final = "@builtin"
ARM_SKILL: Final = "baumeister"
ARM_AGENT: Final = "baumeister-critic"
REPLY_DECORATION: Final = " \t-*`'\"\u2022"
REPLY_ENUMERATION: Final = re.compile(r"(?:\d{1,3}|[a-zA-Z])[.)]\s+")

PROBE_QUESTION: Final = (
    "List, one per line, the full path of every instructions file (CLAUDE.md, AGENTS.md or "
    "similar) whose contents appear in your context, exactly as the path is written there. "
    "If there are none, reply NONE. Use no tools and reply with nothing else."
)


class ProbeUnreadable(Exception):
    """A probe stream without the init event or the result event a finished session prints."""


@dataclass(frozen=True)
class Inventory:
    """What one session could see, from its stream-json init event and its result event."""

    mcp_servers: tuple[str, ...]
    skills: tuple[str, ...]
    plugins: tuple[tuple[str, str], ...]
    """(name, path); the path is `builtin` for Claude Code's own plugins."""
    agents: tuple[str, ...]
    tools: tuple[str, ...]
    memory_paths: Mapping[str, str]
    reply: str
    cost_usd: float | None

    def as_dict(self) -> dict[str, object]:
        return {
            "mcp_servers": list(self.mcp_servers),
            "skills": list(self.skills),
            "plugins": [{"name": name, "path": path} for name, path in self.plugins],
            "agents": list(self.agents),
            "tools": list(self.tools),
            "memory_paths": dict(self.memory_paths),
            "reply": self.reply,
            "cost_usd": self.cost_usd,
        }


@dataclass(frozen=True)
class Operator:
    """What the operator has configured, read from their home directory."""

    claude_md: Path | None
    skills: frozenset[str]
    agents: frozenset[str]

    def as_dict(self) -> dict[str, object]:
        return {
            "claude_md": str(self.claude_md) if self.claude_md else None,
            "skills": sorted(self.skills),
            "agents": sorted(self.agents),
        }


class Verdict(StrEnum):
    SEALED = "sealed"
    LEAKS = "leaks"
    INCONCLUSIVE = "inconclusive"


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    evidence: str

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


def read_init(stream: Path) -> Inventory:
    """The inventory of the session whose `--output-format stream-json --verbose` stdout this is."""
    init: dict[str, object] | None = None
    result: dict[str, object] | None = None
    try:
        lines = stream.read_text(encoding=ENCODING, errors="replace").splitlines()
    except OSError as failed:
        raise ProbeUnreadable(f"{stream}: {failed}") from failed
    for line in lines:
        try:
            loaded: object = json.loads(line)
        except ValueError:
            continue
        if not isinstance(loaded, dict):
            continue
        event = cast(dict[str, object], loaded)
        if init is None and event.get("type") == "system" and event.get("subtype") == "init":
            init = event
        elif event.get("type") == "result":
            result = event
    if init is None:
        raise ProbeUnreadable(f"{stream}: no system/init event")
    if result is None:
        raise ProbeUnreadable(f"{stream}: no result event; the session did not finish")
    reply = result.get("result")
    cost = result.get("total_cost_usd")
    return Inventory(
        mcp_servers=_names(init.get("mcp_servers")),
        skills=_names(init.get("skills")),
        plugins=_plugins(init.get("plugins")),
        agents=_names(init.get("agents")),
        tools=_names(init.get("tools")),
        memory_paths=_memory(init.get("memory_paths")),
        reply=reply if isinstance(reply, str) else "",
        cost_usd=float(cost)
        if isinstance(cost, int | float) and not isinstance(cost, bool)
        else None,
    )


def operator_inventory(home: Path) -> Operator:
    claude = home / ".claude"
    claude_md = claude / "CLAUDE.md"
    skills = claude / "skills"
    agents = claude / "agents"
    return Operator(
        claude_md=claude_md if claude_md.is_file() else None,
        skills=frozenset(path.name for path in skills.iterdir() if path.is_dir())
        if skills.is_dir()
        else frozenset(),
        agents=frozenset(path.stem for path in agents.glob("*.md"))
        if agents.is_dir()
        else frozenset(),
    )


def judge_seal(
    control: Inventory,
    sealed: Inventory,
    operator: Operator,
    protocol: Protocol,
    sealed_dir: Path,
) -> tuple[Verdict, tuple[Check, ...]]:
    """Every check on the sealed session, and whether the control saw something to exclude."""
    outside = _paths_outside(sealed.reply, sealed_dir)
    has_skill = ARM_SKILL in sealed.skills
    has_agent = ARM_AGENT in sealed.agents
    if protocol is Protocol.SKILL:
        arm_passed = has_skill and has_agent
    else:
        arm_passed = not has_skill and not has_agent
    named_claude_md = operator.claude_md is not None and any(
        form in control.reply for form in _path_forms(operator.claude_md)
    )
    only_control_skills = sorted(set(control.skills) - set(sealed.skills))
    only_control_mcp = sorted(set(control.mcp_servers) - set(sealed.mcp_servers))
    checks = (
        Check(
            "instructions",
            not outside,
            f"outside the sealed directory: {', '.join(outside)}"
            if outside
            else f"reply names nothing outside {sealed_dir}: {_quoted(sealed.reply)}",
        ),
        *inventory_checks(sealed, operator),
        Check(
            "arm",
            arm_passed,
            f"protocol {protocol.value}: skill {ARM_SKILL} "
            f"{'present' if has_skill else 'absent'}, agent {ARM_AGENT} "
            f"{'present' if has_agent else 'absent'}",
        ),
        Check(
            "control",
            named_claude_md or bool(only_control_skills) or bool(only_control_mcp),
            f"control named {operator.claude_md if named_claude_md else 'no operator CLAUDE.md'}; "
            f"only the control had skills: {', '.join(only_control_skills) or 'none'}; "
            f"MCP servers: {', '.join(only_control_mcp) or 'none'}",
        ),
    )
    failed = {check.name for check in checks if not check.passed}
    if not failed:
        return Verdict.SEALED, checks
    if failed == {"control"}:
        return Verdict.INCONCLUSIVE, checks
    return Verdict.LEAKS, checks


def inventory_checks(sealed: Inventory, operator: Operator) -> tuple[Check, Check, Check, Check]:
    """The skills, plugins, mcp and memory checks of `judge_seal`, in that order."""
    leaked_skills = [skill for skill in sealed.skills if skill in operator.skills or ":" in skill]
    foreign_plugins = [f"{name} ({path})" for name, path in sealed.plugins if path != BUILTIN]
    return (
        Check(
            "skills",
            not leaked_skills,
            f"operator, plugin or account skills: {', '.join(leaked_skills)}"
            if leaked_skills
            else f"{len(sealed.skills)} skills, none the operator's: {', '.join(sealed.skills)}",
        ),
        Check(
            "plugins",
            not foreign_plugins,
            f"not built in: {', '.join(foreign_plugins)}"
            if foreign_plugins
            else f"built in only: {', '.join(name for name, _ in sealed.plugins) or 'none'}",
        ),
        Check(
            "mcp",
            not sealed.mcp_servers,
            f"servers: {', '.join(sealed.mcp_servers)}" if sealed.mcp_servers else "no servers",
        ),
        Check(
            "memory",
            not sealed.memory_paths,
            f"memory paths: {dict(sealed.memory_paths)}" if sealed.memory_paths else "no memory",
        ),
    )


def _paths_outside(reply: str, sealed_dir: Path) -> list[str]:
    root = sealed_dir.expanduser().resolve()
    outside: list[str] = []
    for line in reply.splitlines():
        text = line.strip(REPLY_DECORATION)
        text = REPLY_ENUMERATION.sub("", text, count=1)
        if not text.startswith(("/", "~")):
            continue
        path = Path(text).expanduser().resolve()
        if not path.is_relative_to(root):
            outside.append(text)
    return outside


def _path_forms(path: Path) -> tuple[str, ...]:
    forms = [str(path)]
    if path.is_relative_to(Path.home()):
        forms.append(f"~/{path.relative_to(Path.home()).as_posix()}")
    return tuple(forms)


def _quoted(reply: str) -> str:
    text = " ".join(reply.split())
    return repr(text if len(text) <= 160 else f"{text[:157]}...")


def _names(value: object) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    names: list[str] = []
    for item in cast(list[object], value):
        if isinstance(item, str):
            names.append(item)
        elif isinstance(item, dict):
            name = cast(dict[str, object], item).get("name")
            if isinstance(name, str):
                names.append(name)
    return tuple(names)


def _plugins(value: object) -> tuple[tuple[str, str], ...]:
    if not isinstance(value, list):
        return ()
    plugins: list[tuple[str, str]] = []
    for item in cast(list[object], value):
        if not isinstance(item, dict):
            continue
        plugin = cast(dict[str, object], item)
        name, path, source = plugin.get("name"), plugin.get("path"), plugin.get("source")
        if not isinstance(name, str):
            continue
        builtin = path == BUILTIN or (isinstance(source, str) and source.endswith(BUILTIN_SUFFIX))
        plugins.append((name, BUILTIN if builtin else str(path)))
    return tuple(plugins)


def _memory(value: object) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    return {
        str(key): str(path)
        for key, path in cast(dict[object, object], value).items()
        if path is not None
    }
