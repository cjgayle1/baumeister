"""Run the frozen benchmark set on one arm through sealed headless Claude Code.

The runner of P5 D4 and D5 (as amended). A set runs one arm (`benchmarks/arms/`). For every
prompt in `prompts.yaml` it builds a sealed directory outside any repository (a uv venv holding
the wheel, a copy of the renderer, and `work/` prepared by the arm's protocol), runs `claude -p`
there under the seal of `benchmarks/seal.py`, and collects what the session produced into
`benchmarks/results/<date>-<label>/<id>/` with a schema 2 manifest, the wall clock and the build
count.

    uv run python -m benchmarks.run --arm p4-skill

It scores nothing and never calls a model itself: the model is the `claude` session it starts.
It lives outside `src/` so it never ships in the wheel; `benchmarks/README.md` says how to run it
and how to read what it writes.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from pathlib import Path
from typing import Final, TextIO, cast

import yaml

from baumeister.studio.roots import DATA_DIR_ENV
from benchmarks import judge
from benchmarks.arms import Arm, ArmInvalid, Protocol, known_arms, load_arm
from benchmarks.manifest import ManifestUnreadable, read_set
from benchmarks.seal import (
    PROBE_QUESTION,
    SEAL_FLAGS,
    SEAL_NAME,
    SEALED_ROOT,
    Inventory,
    ProbeUnreadable,
    Verdict,
    judge_seal,
    operator_inventory,
    read_init,
    refused_extra_args,
    sealed_root_refusal,
)
from benchmarks.session import (
    ENCODING,
    clean_env,
    dirty,
    git,
    last_iteration,
    now,
    one_line,
    read_object,
    run_process,
    sha256_of,
    write_json,
)
from benchmarks.session import (
    claude_version as read_claude_version,
)

CHECKOUT: Final = Path(__file__).resolve().parents[1]
PROMPTS_FILE: Final = Path(__file__).with_name("prompts.yaml")
RESULTS_DIR: Final = Path(__file__).with_name("results")
ID_PATTERN: Final = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
LABEL_PATTERN: Final = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
ENTRY_KEYS: Final = frozenset({"id", "prompt"})

MANIFEST_SCHEMA: Final = 2
MARKER: Final = ".baumeister-bench"
MANIFEST_NAME: Final = "manifest.json"
SESSION_JSON: Final = "session.json"
SESSION_ERR: Final = "session.err"
PROVISION_LOG: Final = "provision.log"
COSTS_NAME: Final = "costs.jsonl"
SUMMARY_NAME: Final = "summary.md"
WORK_NAME: Final = "work"
VENV_NAME: Final = ".venv"
RENDERER_NAME: Final = "renderer"
STUDIO_DATA_NAME: Final = "data"
RENDERER_OUT: Final = "out"
NODE_MODULES: Final = "node_modules"
DIST_NAME: Final = "dist"
WHEEL_GLOB: Final = "baumeister-*.whl"
PYTHON_VERSION: Final = "3.12"
RUNS_NAME: Final = "runs"
BLUEPRINTS_NAME: Final = "blueprints"
RUN_COPY_NAME: Final = "run"
SCHEMATIC_NAME: Final = "final.schem"
LINT_NAME: Final = "lint.json"
BLUEPRINT_NAME: Final = "blueprint.py"
NOTES_GLOB: Final = "*.notes.md"
REFERENCE_NAME: Final = "reference.md"

DEFAULT_TIMEOUT_MINUTES: Final = 180.0
DEFAULT_PROBE_MODEL: Final = "haiku"
PROBE_TIMEOUT_SECONDS: Final = 300.0
PROBE_SCHEMA: Final = 1
PROBE_NAME: Final = "probe"
PROBE_JSON: Final = "probe.json"
PROBE_CONTROL: Final = "probe-control"
PROBE_SEALED: Final = "probe-sealed"
COMMAND_TIMEOUT_SECONDS: Final = 900.0
INTERRUPTED_EXIT: Final = 130
USAGE_EXIT: Final = 2
JUDGE_COMMAND: Final = "judge"

RENDERER_ENV: Final = "BAUMEISTER_RENDERER"

DELIVERED_IN_RESULT: Final = re.compile(r"runs/([^/\s`'\"]+)/final\.schem")
RUN_REFERENCE: Final = re.compile(r"runs/([^/\s`'\"]+)")
DELIVERED_HEADING: Final = re.compile(r"(?m)^##\s+Delivered\s*$")
NEXT_HEADING: Final = re.compile(r"(?m)^#{1,2}\s")


class PromptsInvalid(Exception):
    """`prompts.yaml` is not a list of `{id, prompt}` mappings with unique slug ids."""


@dataclass(frozen=True)
class Prompt:
    index: int
    id: str
    text: str


def load_prompts(path: Path = PROMPTS_FILE) -> tuple[Prompt, ...]:
    """The prompts in file order, each with its 1-based position."""
    loaded: object = yaml.safe_load(path.read_text(encoding=ENCODING))
    if not isinstance(loaded, list):
        raise PromptsInvalid(f"{path}: expected a list of {{id, prompt}} entries")
    prompts: list[Prompt] = []
    seen: set[str] = set()
    for index, raw in enumerate(cast(list[object], loaded), start=1):
        where = f"{path}: entry {index}"
        if not isinstance(raw, dict):
            raise PromptsInvalid(f"{where}: expected a mapping with id and prompt")
        entry = cast(dict[object, object], raw)
        if frozenset(entry) != ENTRY_KEYS:
            keys = ", ".join(sorted(str(key) for key in entry))
            raise PromptsInvalid(f"{where}: expected exactly id and prompt, found {keys}")
        prompt_id, text = entry["id"], entry["prompt"]
        if not isinstance(prompt_id, str) or not ID_PATTERN.match(prompt_id):
            raise PromptsInvalid(f"{where}: id {prompt_id!r} is not a lowercase slug")
        if not isinstance(text, str) or not text.strip():
            raise PromptsInvalid(f"{where} ({prompt_id}): prompt must be a non-empty string")
        if prompt_id in seen:
            raise PromptsInvalid(f"{where}: duplicate id {prompt_id}")
        seen.add(prompt_id)
        prompts.append(Prompt(index=index, id=prompt_id, text=text))
    return tuple(prompts)


class Status(StrEnum):
    DELIVERED = "delivered"
    NO_RUN = "no-run"
    SESSION_ERROR = "session-error"
    TIMEOUT = "timeout"
    PROVISION_FAILED = "provision-failed"
    PROVISIONED = "provisioned"
    SKIPPED = "skipped"
    INTERRUPTED = "interrupted"


class ProvisionFailed(Exception):
    """A step of building the sealed directory failed; the message names the command."""


class WheelSource(StrEnum):
    BUILT = "built"
    GIVEN = "given"


@dataclass(frozen=True)
class Config:
    """One invocation's options, as the command line sets them."""

    label: str
    date: str
    wheel: Path
    renderer: Path
    sealed_root: Path
    results_root: Path
    arm: Arm
    claude: str = "claude"
    timeout_seconds: float = DEFAULT_TIMEOUT_MINUTES * 60
    claude_args: tuple[str, ...] = ()
    force: bool = False
    provision_only: bool = False
    allow_dirty: bool = False
    probe: bool = False
    stop_at_usd: float | None = None
    wheel_source: WheelSource = WheelSource.GIVEN
    probe_model: str = DEFAULT_PROBE_MODEL
    checkout: Path = CHECKOUT

    @property
    def set_name(self) -> str:
        return f"{self.date}-{self.label}"

    @property
    def set_dir(self) -> Path:
        return self.results_root / self.set_name

    def sealed_dir(self, prompt: Prompt) -> Path:
        return self.sealed_root / self.set_name / prompt.id


Provisioner = Callable[[Path, Config, TextIO], dict[str, str]]
"""(sealed directory, config, log) -> the session environment; raises ProvisionFailed."""


@dataclass(frozen=True)
class Provenance:
    """What every prompt of one invocation ran against, read once."""

    wheel: str
    wheel_sha256: str
    wheel_source: WheelSource
    commit: str | None
    dirty: bool | None
    claude_version: str | None
    probe: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "wheel": self.wheel,
            "wheel_sha256": self.wheel_sha256,
            "wheel_source": self.wheel_source.value,
            "commit": self.commit,
            "dirty": self.dirty,
        }


@dataclass(frozen=True)
class SessionOutcome:
    argv: tuple[str, ...]
    session_id: str
    exit_code: int | None
    timed_out: bool
    interrupted: bool
    wall_clock_seconds: float
    payload: dict[str, object] | None

    @property
    def cost_usd(self) -> float | None:
        return _number(self.payload.get("total_cost_usd")) if self.payload else None

    @property
    def models_used(self) -> list[str] | None:
        usage = self.payload.get("modelUsage") if self.payload else None
        return (
            sorted(str(key) for key in cast(dict[object, object], usage))
            if isinstance(usage, dict)
            else None
        )

    @property
    def is_error(self) -> bool | None:
        value = self.payload.get("is_error") if self.payload else None
        return value if isinstance(value, bool) else None

    @property
    def subtype(self) -> str | None:
        value = self.payload.get("subtype") if self.payload else None
        return value if isinstance(value, str) else None

    @property
    def final_message(self) -> str:
        value = self.payload.get("result") if self.payload else None
        return value if isinstance(value, str) else ""

    def as_dict(self, build_count: int | None) -> dict[str, object]:
        return {
            "exit_code": self.exit_code,
            "timed_out": self.timed_out,
            "subtype": self.subtype,
            "is_error": self.is_error,
            "cost_usd": self.cost_usd,
            "wall_clock_seconds": round(self.wall_clock_seconds, 3),
            "build_count": build_count,
        }


@dataclass(frozen=True)
class Collected:
    """What collection found. `delivered` is set when the chosen run holds `final.schem`."""

    delivered: dict[str, object] | None
    notes: tuple[str, ...]
    builds: tuple[dict[str, object], ...]


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def _integer(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def sealed_env(base: Mapping[str, str], sealed: Path, checkout: Path) -> dict[str, str]:
    """The environment a sealed session and its `init` run under.

    The invoking environment minus everything that would point a child at the checkout or tell
    it who launched it, with the sealed venv first on PATH and the sealed renderer named. Studio's
    data directory is sealed too, so a session's builds never list their scratch roots in the
    owner's Studio.
    """
    venv = sealed / VENV_NAME
    foreign_bins = {(checkout / VENV_NAME / "bin").resolve()}
    if base.get("VIRTUAL_ENV"):
        foreign_bins.add((Path(base["VIRTUAL_ENV"]) / "bin").resolve())
    env = clean_env(base)
    kept = [
        entry
        for entry in base.get("PATH", "").split(os.pathsep)
        if entry and Path(entry).resolve() not in foreign_bins
    ]
    env["PATH"] = os.pathsep.join([str(venv / "bin"), *kept])
    env["VIRTUAL_ENV"] = str(venv)
    env[RENDERER_ENV] = str(sealed / RENDERER_NAME)
    env[DATA_DIR_ENV] = str(sealed / STUDIO_DATA_NAME)
    return env


def provision(sealed: Path, config: Config, log: TextIO) -> dict[str, str]:
    """Build a sealed directory from nothing and return the environment a session runs under.

    A uv venv on Python 3.12 holding the wheel, a copy of the renderer with its node_modules,
    and `work/` prepared by the arm's protocol. Only a directory this script made (it carries
    MARKER) is ever removed.
    """
    uv = shutil.which("uv")
    if uv is None:
        raise ProvisionFailed("uv is not on PATH")
    if sealed.exists():
        if (sealed / MARKER).exists():
            shutil.rmtree(sealed)
        elif any(sealed.iterdir()):
            raise ProvisionFailed(f"{sealed} is not empty and was not made by this script")
    sealed.mkdir(parents=True, exist_ok=True)
    (sealed / MARKER).write_text(f"{config.set_name}\n", encoding=ENCODING)
    env = sealed_env(os.environ, sealed, config.checkout)
    venv = sealed / VENV_NAME
    _logged(log, [uv, "venv", "--python", PYTHON_VERSION, str(venv)], env=env)
    _logged(
        log,
        [uv, "pip", "install", "--python", str(venv / "bin" / "python"), str(config.wheel)],
        env=env,
    )
    _copy_renderer(config.renderer, sealed / RENDERER_NAME, log)
    work = sealed / WORK_NAME
    work.mkdir()
    baumeister = shutil.which("baumeister", path=env["PATH"])
    if baumeister is None or Path(baumeister) != venv / "bin" / "baumeister":
        raise ProvisionFailed(f"baumeister resolves to {baumeister}, not the sealed venv")
    _logged(log, [baumeister, "--version"], env=env)
    prepare_work(work, config.arm, env, log)
    return env


PREREQUISITES_CHECK: Final = """\
import sys
from baumeister.install import prerequisites
checks = prerequisites()
for check in checks:
    print(f"{check.name}: {check.found}" if check.ready
          else f"{check.name}: {check.problem}; fix: {check.fix}")
missing = [check.name for check in checks if not check.ready]
if missing:
    print(f"not ready to build: {', '.join(missing)}")
    sys.exit(1)
print("ready to build")
"""


def prepare_work(work: Path, arm: Arm, env: Mapping[str, str], log: TextIO) -> None:
    """Make `work/` what the arm's protocol says a session starts from.

    `skill`: `baumeister init --claude`, which writes the skill and the critic and checks the
    three prerequisites. `reference`: the reference the sealed wheel generates, the arm's files
    and `blueprints/`, then the same three checks through the sealed Python, so the skill is
    written nowhere.
    """
    baumeister = shutil.which("baumeister", path=env["PATH"])
    if baumeister is None:
        raise ProvisionFailed("baumeister is not on the sealed PATH")
    if arm.protocol is Protocol.SKILL:
        _logged(log, [baumeister, "init", "--claude"], env=env, cwd=work)
        return
    _logged(log, [baumeister, "reference", "--out", str(work / REFERENCE_NAME)], env=env, cwd=work)
    for name, text in arm.files.items():
        (work / name).write_text(text, encoding=ENCODING)
        log.write(f"wrote {work / name} from {arm.path.name}\n")
    (work / BLUEPRINTS_NAME).mkdir(exist_ok=True)
    log.write(f"made {work / BLUEPRINTS_NAME}/\n\n")
    python = shutil.which("python", path=env["PATH"])
    if python is None:
        raise ProvisionFailed("python is not on the sealed PATH")
    _logged(log, [python, "-c", PREREQUISITES_CHECK], env=env, cwd=work)


def _copy_renderer(renderer: Path, target: Path, log: TextIO) -> None:
    """Copy the renderer, its node_modules as real files even when the source links them.

    A worktree's node_modules is often a symlink into the main checkout; copied as a link it
    would tie the sealed directory back to a repository.
    """
    modules = renderer / NODE_MODULES
    log.write(f"$ copy {renderer} {target} (node_modules from {modules.resolve()}, no out/)\n")
    if not modules.is_dir():
        raise ProvisionFailed(
            f"{modules} is missing; run: npm ci --prefix {renderer}, or pass --renderer"
        )

    def top_level(directory: str, names: list[str]) -> list[str]:
        if Path(directory) != renderer:
            return []
        return [name for name in (RENDERER_OUT, NODE_MODULES) if name in names]

    try:
        shutil.copytree(renderer, target, symlinks=True, ignore=top_level)
        shutil.copytree(modules.resolve(), target / NODE_MODULES, symlinks=True)
    except OSError as failed:
        raise ProvisionFailed(f"copying {renderer} failed: {one_line(failed)}") from failed
    log.write("copied\n\n")
    log.flush()


def _logged(
    log: TextIO, argv: Sequence[str], *, env: Mapping[str, str], cwd: Path | None = None
) -> None:
    """Run one provisioning command, its argv and output appended to the log."""
    log.write(f"$ {' '.join(argv)}\n")
    log.flush()
    try:
        done = subprocess.run(
            list(argv),
            cwd=cwd,
            env=dict(env),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as failed:
        log.write(f"{one_line(failed)}\n\n")
        raise ProvisionFailed(f"{' '.join(argv)}: {one_line(failed)}") from failed
    log.write(done.stdout)
    log.write(f"exit {done.returncode}\n\n")
    log.flush()
    if done.returncode != 0:
        last = done.stdout.strip().splitlines()[-1:] or [""]
        raise ProvisionFailed(f"{' '.join(argv)} exited {done.returncode}: {last[0]}")


def session_argv(
    claude: str,
    text: str,
    *,
    model: str,
    session_id: str,
    output_format: str = "json",
    sealed: bool = True,
    extra: Sequence[str] = (),
) -> list[str]:
    return [
        claude,
        "-p",
        text,
        "--model",
        model,
        "--permission-mode",
        "bypassPermissions",
        "--output-format",
        output_format,
        *(["--verbose"] if output_format == "stream-json" else []),
        "--session-id",
        session_id,
        *(SEAL_FLAGS if sealed else ()),
        *extra,
    ]


def claude_argv(
    config: Config, text: str, session_id: str, *, output_format: str = "json"
) -> list[str]:
    """The sealed session command for one benchmark prompt, the arm's template applied."""
    return session_argv(
        config.claude,
        config.arm.prompt_for(text),
        model=config.arm.model,
        session_id=session_id,
        output_format=output_format,
        extra=config.claude_args,
    )


def run_session(
    work: Path, prompt: Prompt, env: Mapping[str, str], config: Config, result: Path
) -> SessionOutcome:
    """Run the sealed `claude -p` in `work`, stdout and stderr verbatim into the result."""
    session_id = str(uuid.uuid4())
    argv = claude_argv(config, prompt.text, session_id)
    ended = run_process(
        argv,
        cwd=work,
        env=env,
        timeout_seconds=config.timeout_seconds,
        stdout_path=result / SESSION_JSON,
        stderr_path=result / SESSION_ERR,
    )
    finished = not (ended.timed_out or ended.interrupted)
    return SessionOutcome(
        argv=tuple(argv),
        session_id=session_id,
        exit_code=ended.exit_code,
        timed_out=ended.timed_out,
        interrupted=ended.interrupted,
        wall_clock_seconds=ended.wall_clock_seconds,
        payload=read_object(result / SESSION_JSON) if finished else None,
    )


def lint_numbers(run: Path) -> dict[str, object]:
    """The lint counts and the two shares; the carve share is null where lint did not measure it."""
    iteration = last_iteration(run)
    lint = (read_object(iteration / LINT_NAME) if iteration else None) or {}
    return {
        "lint_findings": _integer(lint.get("findings")),
        "lint_clean": _integer(lint.get("clean")),
        "raw_share": _share(lint.get("raw")),
        "carve_share": _share(lint.get("carve")),
    }


def _share(section: object) -> float | None:
    if not isinstance(section, dict):
        return None
    return _number(cast(dict[str, object], section).get("share"))


def named_in_notes(notes: Sequence[Path]) -> str | None:
    """The first `runs/<name>` under a `## Delivered` heading, in the first notes file with one."""
    for path in notes:
        text = path.read_text(encoding=ENCODING, errors="replace")
        heading = DELIVERED_HEADING.search(text)
        if heading is None:
            continue
        section = text[heading.end() :]
        following = NEXT_HEADING.search(section)
        if following:
            section = section[: following.start()]
        reference = RUN_REFERENCE.search(section)
        if reference:
            return reference.group(1)
    return None


def choose_delivered(
    final_message: str, notes: Sequence[Path], runs: Sequence[str]
) -> tuple[str, str] | None:
    """(run name, the rule that chose it): the session's last line, then the notes, then the
    newest run. A named run that does not exist falls through to the next rule."""
    named = DELIVERED_IN_RESULT.findall(final_message)
    if named and named[-1] in runs:
        return named[-1], "session"
    from_notes = named_in_notes(notes)
    if from_notes in runs:
        return cast(str, from_notes), "notes"
    if runs:
        return runs[-1], "latest"
    return None


def collect(work: Path, outcome: SessionOutcome | None, result: Path) -> Collected:
    """Copy the blueprints and the delivered run into `result` and describe every build."""
    runs_dir = work / RUNS_NAME
    runs = (
        sorted(path.name for path in runs_dir.iterdir() if path.is_dir())
        if runs_dir.is_dir()
        else []
    )
    blueprints = work / BLUEPRINTS_NAME
    notes: list[Path] = []
    if blueprints.is_dir():
        shutil.copytree(blueprints, result / BLUEPRINTS_NAME, symlinks=True)
        notes = sorted(blueprints.glob(NOTES_GLOB))
    chosen = choose_delivered(outcome.final_message if outcome else "", notes, runs)
    delivered: dict[str, object] | None = None
    if chosen:
        name, rule = chosen
        copy = result / RUN_COPY_NAME
        shutil.copytree(runs_dir / name, copy, symlinks=True)
        if (copy / SCHEMATIC_NAME).is_file():
            iteration = last_iteration(copy)
            delivered = {
                "run": name,
                "chosen_by": rule,
                "schematic": f"{RUN_COPY_NAME}/{SCHEMATIC_NAME}",
                "lint": _relative(result, iteration / LINT_NAME if iteration else None),
                "blueprint": _relative(result, iteration / BLUEPRINT_NAME if iteration else None),
                **lint_numbers(copy),
            }
    builds = tuple(
        {
            "run": name,
            "collected": chosen is not None and name == chosen[0],
            "final_schem": (runs_dir / name / SCHEMATIC_NAME).is_file(),
            **lint_numbers(runs_dir / name),
        }
        for name in runs
    )
    collected_notes = tuple(
        f"{BLUEPRINTS_NAME}/{path.name}" for path in notes if (result / BLUEPRINTS_NAME).is_dir()
    )
    return Collected(delivered=delivered, notes=collected_notes, builds=builds)


def _relative(result: Path, path: Path | None) -> str | None:
    if path is None or not path.is_file():
        return None
    return path.relative_to(result).as_posix()


def session_status(outcome: SessionOutcome, collected: Collected) -> tuple[Status, str | None]:
    if outcome.interrupted:
        return Status.INTERRUPTED, "interrupted by Ctrl-C; the session was killed"
    if outcome.timed_out:
        return Status.TIMEOUT, "killed at the session timeout; cost unknown"
    if outcome.exit_code != 0:
        return Status.SESSION_ERROR, f"claude exited {outcome.exit_code}"
    if outcome.payload is None:
        return Status.SESSION_ERROR, f"{SESSION_JSON} is not one JSON object"
    if outcome.is_error:
        return Status.SESSION_ERROR, f"claude reported is_error ({outcome.subtype})"
    if collected.delivered is None:
        return Status.NO_RUN, f"no run directory holding {SCHEMATIC_NAME} under {RUNS_NAME}/"
    return Status.DELIVERED, None


def transcript_path(session_id: str) -> str | None:
    projects = Path.home() / ".claude" / "projects"
    found = next(iter(sorted(projects.glob(f"*/{session_id}.jsonl"))), None)
    return str(found) if found else None


def read_provenance(config: Config) -> Provenance:
    claude_version = read_claude_version(config.claude)
    return Provenance(
        wheel=config.wheel.name,
        wheel_sha256=sha256_of(config.wheel),
        wheel_source=config.wheel_source,
        commit=git(config.checkout, "rev-parse", "HEAD"),
        dirty=dirty(config.checkout),
        claude_version=claude_version,
        probe=find_probe(config.results_root, config.arm, claude_version),
    )


def find_probe(results_root: Path, arm: Arm, claude_version: str | None) -> str | None:
    """The newest sealed probe of this arm's hash on this Claude Code version, relative to the
    results root, or None."""
    found: list[tuple[str, str]] = []
    for path in results_root.glob(f"*/{PROBE_JSON}"):
        record = read_object(path) or {}
        recorded_arm = record.get("arm")
        sha256 = (
            cast(dict[str, object], recorded_arm).get("sha256")
            if isinstance(recorded_arm, dict)
            else None
        )
        if (
            record.get("verdict") == Verdict.SEALED.value
            and sha256 == arm.sha256
            and claude_version is not None
            and record.get("claude_version") == claude_version
        ):
            found.append((str(record.get("finished_at") or ""), path.parent.name))
    if not found:
        return None
    return f"{max(found)[1]}/{PROBE_JSON}"


def read_manifest(result: Path) -> dict[str, object] | None:
    return read_object(result / MANIFEST_NAME)


def is_delivered(manifest: Mapping[str, object] | None) -> bool:
    return manifest is not None and manifest.get("status") == Status.DELIVERED.value


def read_costs(set_dir: Path, set_name: str) -> list[dict[str, object]]:
    path = set_dir / COSTS_NAME
    if not path.is_file():
        return []
    lines: list[dict[str, object]] = []
    for line in path.read_text(encoding=ENCODING).splitlines():
        try:
            loaded: object = json.loads(line)
        except ValueError:
            continue
        if isinstance(loaded, dict) and cast(dict[str, object], loaded).get("set") == set_name:
            lines.append(cast(dict[str, object], loaded))
    return lines


def known_spend(set_dir: Path, set_name: str) -> float:
    return sum(
        cost for line in read_costs(set_dir, set_name) if (cost := _number(line.get("cost_usd")))
    )


def append_cost(
    config: Config,
    prompt: Prompt,
    started_at: str,
    status: Status,
    outcome: SessionOutcome,
    collected: Collected | None,
) -> None:
    line = {
        "set": config.set_name,
        "id": prompt.id,
        "arm": config.arm.name,
        "started_at": started_at,
        "status": status.value,
        "cost_usd": outcome.cost_usd,
        "wall_clock_seconds": round(outcome.wall_clock_seconds, 3),
        "build_count": len(collected.builds) if collected else None,
        "session_id": outcome.session_id,
    }
    with (config.set_dir / COSTS_NAME).open("a", encoding=ENCODING) as costs:
        costs.write(json.dumps(line) + "\n")


def build_manifest(
    config: Config,
    prompt: Prompt,
    provenance: Provenance,
    *,
    status: Status,
    error: str | None,
    started_at: str,
    outcome: SessionOutcome | None,
    collected: Collected | None,
) -> dict[str, object]:
    arm = config.arm
    return {
        "schema": MANIFEST_SCHEMA,
        "set": config.set_name,
        "index": prompt.index,
        "id": prompt.id,
        "prompt": prompt.text,
        "session_prompt": arm.prompt_for(prompt.text),
        "status": status.value,
        "error": error,
        "started_at": started_at,
        "finished_at": now(),
        "sealed_dir": str(config.sealed_dir(prompt)),
        "arm": {
            "name": arm.name,
            "sha256": arm.sha256,
            "protocol": arm.protocol.value,
            "ref": arm.ref,
            "commit": provenance.commit,
        },
        "baumeister": provenance.as_dict(),
        "harness": {
            "name": arm.harness.value,
            "claude_version": provenance.claude_version,
            "model": arm.model,
            "models_used": outcome.models_used if outcome else None,
            "argv": list(outcome.argv) if outcome else None,
            "extra_args": list(config.claude_args),
            "timeout_seconds": config.timeout_seconds,
            "session_id": outcome.session_id if outcome else None,
            "transcript": transcript_path(outcome.session_id) if outcome else None,
        },
        "seal": {"name": SEAL_NAME, "flags": list(SEAL_FLAGS), "probe": provenance.probe},
        "session": (
            outcome.as_dict(len(collected.builds) if collected else None) if outcome else None
        ),
        "delivered": collected.delivered if collected and status is Status.DELIVERED else None,
        "notes": list(collected.notes) if collected else [],
        "builds": list(collected.builds) if collected else [],
    }


def run_prompt(
    prompt: Prompt, config: Config, provenance: Provenance, provisioner: Provisioner
) -> Status:
    """Provision, run and collect one prompt, recording it whatever happens."""
    result = config.set_dir / prompt.id
    if result.exists():
        shutil.rmtree(result)
    result.mkdir(parents=True)
    started_at = now()
    sealed = config.sealed_dir(prompt)
    outcome: SessionOutcome | None = None
    collected: Collected | None = None
    error: str | None = None
    try:
        with (result / PROVISION_LOG).open("w", encoding=ENCODING) as log:
            env = provisioner(sealed, config, log)
        if config.provision_only:
            status = Status.PROVISIONED
        else:
            outcome = run_session(sealed / WORK_NAME, prompt, env, config, result)
            collected = collect(sealed / WORK_NAME, outcome, result)
            status, error = session_status(outcome, collected)
    except ProvisionFailed as failed:
        status, error = Status.PROVISION_FAILED, one_line(failed)
    except KeyboardInterrupt:
        status, error = Status.INTERRUPTED, "interrupted by Ctrl-C"
    except Exception as failed:
        status, error = Status.SESSION_ERROR, one_line(failed)
    manifest = build_manifest(
        config,
        prompt,
        provenance,
        status=status,
        error=error,
        started_at=started_at,
        outcome=outcome,
        collected=collected,
    )
    write_json(result / MANIFEST_NAME, manifest)
    if outcome is not None:
        append_cost(config, prompt, started_at, status, outcome, collected)
    return status


def write_skipped(prompt: Prompt, config: Config, provenance: Provenance, reason: str) -> None:
    result = config.set_dir / prompt.id
    result.mkdir(parents=True, exist_ok=True)
    started_at = now()
    manifest = build_manifest(
        config,
        prompt,
        provenance,
        status=Status.SKIPPED,
        error=reason,
        started_at=started_at,
        outcome=None,
        collected=None,
    )
    write_json(result / MANIFEST_NAME, manifest)


def _money(value: float | None) -> str:
    return "-" if value is None else f"${value:.2f}"


def _minutes(seconds: float | None) -> str:
    return "-" if seconds is None else f"{seconds / 60:.1f}"


def _percent(share: float | None) -> str:
    return "-" if share is None else f"{share:.1%}"


def _cell(value: object) -> str:
    return "-" if value is None else str(value)


def write_summary(config: Config, provenance: Provenance) -> None:
    """Rebuild `summary.md` from every manifest in the set and from `costs.jsonl`."""
    results = read_set(config.set_dir)
    rows = [
        "| # | id | status | cost | minutes | builds | delivered run | lint findings "
        "| raw share | carve share |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    latest_cost = 0.0
    latest_known = 0
    for result in results:
        if result.cost_usd is not None:
            latest_cost += result.cost_usd
            latest_known += 1
        delivered = result.delivered
        rows.append(
            "| "
            + " | ".join(
                [
                    str(result.index),
                    result.id,
                    result.status,
                    _money(result.cost_usd),
                    _minutes(result.wall_clock_seconds),
                    _cell(result.build_count),
                    _cell(delivered.run if delivered else None),
                    _cell(delivered.lint_findings if delivered else None),
                    _percent(delivered.raw_share if delivered else None),
                    _percent(delivered.carve_share if delivered else None),
                ]
            )
            + " |"
        )
    costs = read_costs(config.set_dir, config.set_name)
    all_known = [cost for line in costs if (cost := _number(line.get("cost_usd"))) is not None]
    unknown = len(costs) - len(all_known)
    arm = config.arm
    commit = f"`{provenance.commit or 'unknown'}`" + (" (dirty)" if provenance.dirty else "")
    extra = " ".join(config.claude_args) or "none"
    lines = [
        f"# Benchmark set {config.set_name}",
        "",
        f"- Arm: `{arm.name}` (sha256 `{arm.sha256[:12]}`)",
        f"- Commit: {commit}",
        f"- Model: `{arm.model}`",
        f"- Seal: `{SEAL_NAME}`, probe {f'`{provenance.probe}`' if provenance.probe else 'none'}",
        f"- Extra args: {extra}",
        "",
        f"Written {now()}. One row per prompt with a result, the latest attempt of each; "
        f"`{COSTS_NAME}` holds every attempt. Costs are the list-price figures Claude Code "
        "reports. Minutes are the runner's wall clock around the session.",
        "",
        *rows,
        "",
        f"- Latest attempts: {_money(latest_cost)} over {latest_known} sessions with a known cost",
        f"- All attempts: {_money(sum(all_known))} over {len(costs)} sessions ({COSTS_NAME})",
        f"- Attempts with unknown cost: {unknown}",
        "",
    ]
    (config.set_dir / SUMMARY_NAME).write_text("\n".join(lines), encoding=ENCODING)


def _progress(prompt: Prompt, status: Status, finished: Mapping[str, object]) -> str:
    session = cast(dict[str, object], finished.get("session") or {})
    builds = _integer(session.get("build_count"))
    return (
        f"{prompt.id}: {status.value}, cost {_money(_number(session.get('cost_usd')))}, "
        f"{_minutes(_number(session.get('wall_clock_seconds')))} minutes, "
        f"{_cell(builds)} build{'' if builds == 1 else 's'}"
        + (f", {finished['error']}" if finished.get("error") else "")
    )


def run_set(prompts: Sequence[Prompt], config: Config, provisioner: Provisioner = provision) -> int:
    """Run each prompt in turn, record each whatever happens, and keep the summary current."""
    config.set_dir.mkdir(parents=True, exist_ok=True)
    provenance = read_provenance(config)
    count = f"{len(prompts)} prompt{'' if len(prompts) == 1 else 's'}"
    print(f"set {config.set_name} on arm {config.arm.name}: {count}, results in {config.set_dir}")
    if provenance.probe is None:
        print(
            f"warning: no sealed probe of arm {config.arm.name} at this hash on "
            f"{provenance.claude_version or 'an unknown claude version'} in {config.results_root}; "
            f"run: uv run python -m benchmarks.run --arm {config.arm.name} --probe",
            flush=True,
        )
    ok = Status.PROVISIONED if config.provision_only else Status.DELIVERED
    attempted: list[Status] = []
    try:
        for position, prompt in enumerate(prompts):
            existing = read_manifest(config.set_dir / prompt.id)
            spent = known_spend(config.set_dir, config.set_name)
            if config.stop_at_usd is not None and spent >= config.stop_at_usd:
                reason = (
                    f"--stop-at-usd {config.stop_at_usd:.2f} reached: the set has recorded "
                    f"{_money(spent)}"
                )
                for later in prompts[position:]:
                    later_manifest = read_manifest(config.set_dir / later.id)
                    if later_manifest is None or later_manifest.get("status") == Status.SKIPPED:
                        write_skipped(later, config, provenance, reason)
                        print(f"{later.id}: skipped, {reason}")
                    else:
                        print(f"{later.id}: not started, {reason}; its last result is kept")
                break
            if is_delivered(existing) and not config.force:
                print(f"{prompt.id}: already delivered, skipped (--force re-runs it)")
                continue
            print(f"{prompt.id}: started {now()}", flush=True)
            status = run_prompt(prompt, config, provenance, provisioner)
            attempted.append(status)
            finished = read_manifest(config.set_dir / prompt.id) or {}
            print(_progress(prompt, status, finished), flush=True)
            write_summary(config, provenance)
            if status is Status.INTERRUPTED:
                return INTERRUPTED_EXIT
    except KeyboardInterrupt:
        write_summary(config, provenance)
        return INTERRUPTED_EXIT
    write_summary(config, provenance)
    print(f"summary: {config.set_dir / SUMMARY_NAME}")
    return 0 if all(status is ok for status in attempted) else 1


def probe(config: Config, provisioner: Provisioner = provision) -> int:
    """Prove the seal for the config's arm: a control and a sealed session in one sealed directory.

    Both ask PROBE_QUESTION on the probe model with stream-json output; the control runs without
    the seal flags. Their streams, the provisioning log and `probe.json` go into the set
    directory. Exits 0 only when the verdict is sealed.
    """
    set_dir = config.set_dir
    set_dir.mkdir(parents=True, exist_ok=True)
    sealed = config.sealed_root / config.set_name / PROBE_NAME
    started_at = now()
    claude_version = read_claude_version(config.claude)
    print(f"probe of arm {config.arm.name} on {claude_version}: results in {set_dir}", flush=True)
    try:
        with (set_dir / PROVISION_LOG).open("w", encoding=ENCODING) as log:
            env = provisioner(sealed, config, log)
    except ProvisionFailed as failed:
        print(f"probe: provision-failed, {one_line(failed)}", file=sys.stderr)
        return 1
    argvs: dict[str, list[str]] = {}
    inventories: dict[str, Inventory] = {}
    error: str | None = None
    for name, stem, seal in (("control", PROBE_CONTROL, False), ("sealed", PROBE_SEALED, True)):
        argv = session_argv(
            config.claude,
            PROBE_QUESTION,
            model=config.probe_model,
            session_id=str(uuid.uuid4()),
            output_format="stream-json",
            sealed=seal,
        )
        argvs[name] = argv
        ended = run_process(
            argv,
            cwd=sealed / WORK_NAME,
            env=env,
            timeout_seconds=PROBE_TIMEOUT_SECONDS,
            stdout_path=set_dir / f"{stem}.jsonl",
            stderr_path=set_dir / f"{stem}.err",
        )
        if ended.interrupted:
            return INTERRUPTED_EXIT
        try:
            inventories[name] = read_init(set_dir / f"{stem}.jsonl")
        except ProbeUnreadable as unreadable:
            error = f"{name} session (exit {ended.exit_code}): {one_line(unreadable)}"
            break
    operator = operator_inventory(Path.home())
    control, sealed_inventory = inventories.get("control"), inventories.get("sealed")
    if control is not None and sealed_inventory is not None:
        verdict, checks = judge_seal(
            control, sealed_inventory, operator, config.arm.protocol, sealed
        )
    else:
        verdict, checks = Verdict.INCONCLUSIVE, ()
    costs = [
        inventory.cost_usd for inventory in inventories.values() if inventory.cost_usd is not None
    ]
    cost = sum(costs) if costs else None
    record = {
        "schema": PROBE_SCHEMA,
        "arm": {
            "name": config.arm.name,
            "sha256": config.arm.sha256,
            "protocol": config.arm.protocol.value,
        },
        "claude_version": claude_version,
        "probe_model": config.probe_model,
        "seal": {"name": SEAL_NAME, "flags": list(SEAL_FLAGS)},
        "sealed_dir": str(sealed),
        "started_at": started_at,
        "finished_at": now(),
        "question": PROBE_QUESTION,
        "argv": argvs,
        "operator": operator.as_dict(),
        "control": control.as_dict() if control else None,
        "sealed": sealed_inventory.as_dict() if sealed_inventory else None,
        "checks": [check.as_dict() for check in checks],
        "verdict": verdict.value,
        "error": error,
        "cost_usd": cost,
    }
    write_json(set_dir / PROBE_JSON, record)
    for check in checks:
        print(f"{check.name}: {'pass' if check.passed else 'FAIL'}, {check.evidence}")
    if error:
        print(f"error: {error}")
    print(f"verdict: {verdict.value}, cost {_money(cost)}")
    print(f"probe: {set_dir / PROBE_JSON}")
    return 0 if verdict is Verdict.SEALED else 1


def build_wheel(checkout: Path, out_dir: Path) -> Path:
    """Build the wheel fresh into an emptied `out_dir` and return it.

    Fresh because the wheel carries the skill: a stale one would benchmark an old SKILL.md. One
    directory per set, so two sets started side by side never pick up each other's wheel.
    """
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    print(f"building the wheel into {out_dir}", flush=True)
    try:
        subprocess.run(
            ["uv", "build", "--wheel", "--out-dir", str(out_dir)],
            cwd=checkout,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=True,
        )
    except subprocess.CalledProcessError as failed:
        raise ProvisionFailed(f"uv build --wheel failed:\n{failed.stderr}") from failed
    except (OSError, subprocess.TimeoutExpired) as failed:
        raise ProvisionFailed(f"uv build --wheel failed: {one_line(failed)}") from failed
    wheels = sorted(out_dir.glob(WHEEL_GLOB))
    if len(wheels) != 1:
        raise ProvisionFailed(f"uv build --wheel left {len(wheels)} {WHEEL_GLOB} in {out_dir}")
    return wheels[0]


def ref_refusal(arm: Arm, checkout: Path) -> str | None:
    """Why the arm cannot run from this checkout: its ref must be the checkout's HEAD."""
    head = git(checkout, "rev-parse", "HEAD")
    if head is None:
        return f"{checkout} is not a git checkout with a HEAD"
    commit = git(checkout, "rev-parse", "--verify", "--quiet", f"{arm.ref}^{{commit}}")
    if commit != head:
        return (
            f"arm {arm.name} names ref {arm.ref!r}, which is {commit or 'not a commit here'}, "
            f"but {checkout} is at {head}; run from a worktree checked out at that ref"
        )
    return None


def set_refusal(set_dir: Path, arm: Arm, commit: str | None) -> str | None:
    """Why this run cannot join the set: a set holds one arm, at one hash, at one commit."""
    try:
        results = read_set(set_dir)
    except ManifestUnreadable as unreadable:
        return f"{unreadable}; a set this runner joins holds only its own manifests"
    for result in results:
        where = f"{set_dir} already holds {result.id}"
        if result.schema != MANIFEST_SCHEMA:
            return f"{where} as schema {result.schema}; start a new set with --label or --date"
        if (result.arm, result.arm_sha256) != (arm.name, arm.sha256):
            return (
                f"{where} from arm {result.arm} ({(result.arm_sha256 or '')[:12]}), not "
                f"{arm.name} ({arm.sha256[:12]}); a set holds one arm, so use another --label"
            )
        if result.commit != commit:
            return (
                f"{where} built at {result.commit}, not {commit}; a set holds one commit, so "
                "use another --label or --date"
            )
    return None


def guard(
    arm: Arm,
    checkout: Path,
    set_dir: Path,
    claude_args: Sequence[str],
    *,
    require_clean: bool,
) -> str | None:
    """The first reason this invocation must not start, checked before anything is built."""
    refused = refused_extra_args(claude_args)
    if refused:
        return f"--claude-arg {' '.join(refused)}: the seal or the arm owns this flag"
    refusal = ref_refusal(arm, checkout)
    if refusal:
        return refusal
    if require_clean and dirty(checkout):
        return (
            f"{checkout} has uncommitted changes outside benchmarks/results/, so the commit "
            "would not say what the wheel holds; commit them, or pass --allow-dirty"
        )
    return set_refusal(set_dir, arm, git(checkout, "rev-parse", "HEAD"))


def select(prompts: Sequence[Prompt], only: str | None) -> tuple[Prompt, ...] | str:
    """The prompts `--only` names, in file order, or the message naming the unknown ids."""
    if not only:
        return tuple(prompts)
    wanted = [name.strip() for name in only.split(",") if name.strip()]
    known = {prompt.id for prompt in prompts}
    unknown = [name for name in wanted if name not in known]
    if unknown:
        return f"--only names unknown ids: {', '.join(unknown)}; known: {', '.join(sorted(known))}"
    return tuple(prompt for prompt in prompts if prompt.id in wanted)


DESCRIPTION: Final = (
    "Run the frozen benchmark prompts on one arm through sealed headless Claude Code, one sealed "
    "directory each: uv run python -m benchmarks.run --arm p4-skill"
)


def parse_arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("--arm", required=True, choices=known_arms(), help="the arm the set runs")
    parser.add_argument(
        "--label", default=None, help="the set's name: <date>-<label>; the arm, or probe-<arm>"
    )
    parser.add_argument(
        "--probe",
        action="store_true",
        help="prove the seal for the arm with a control and a sealed session, and stop",
    )
    parser.add_argument(
        "--probe-model", default=DEFAULT_PROBE_MODEL, help="the model the probe's sessions use"
    )
    parser.add_argument("--date", default=None, help="the set's date, YYYY-MM-DD; today")
    parser.add_argument("--only", default=None, help="comma-separated prompt ids; all")
    parser.add_argument("--force", action="store_true", help="re-run delivered prompts too")
    parser.add_argument(
        "--provision-only", action="store_true", help="build the sealed directories and stop"
    )
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="run from a checkout with uncommitted changes; the manifest says dirty",
    )
    parser.add_argument(
        "--timeout-minutes", type=float, default=DEFAULT_TIMEOUT_MINUTES, help="per session"
    )
    parser.add_argument(
        "--stop-at-usd",
        type=float,
        default=None,
        help="start no prompt once the set's recorded spend reaches this",
    )
    parser.add_argument(
        "--claude-arg",
        action="append",
        default=[],
        help="appended to the claude argv; repeatable; never a flag the seal or arm owns",
    )
    parser.add_argument("--claude", default="claude", help="the claude executable")
    parser.add_argument("--wheel", type=Path, default=None, help="use this wheel; build fresh")
    parser.add_argument(
        "--renderer",
        type=Path,
        default=CHECKOUT / RENDERER_NAME,
        help="the renderer copied into each sealed directory, node_modules included",
    )
    parser.add_argument(
        "--sealed-root", type=Path, default=SEALED_ROOT, help="where sealed directories go"
    )
    parser.add_argument(
        "--results-root", type=Path, default=RESULTS_DIR, help="where the set directory goes"
    )
    return parser.parse_args(argv)


def usage(message: str) -> int:
    print(message, file=sys.stderr)
    return USAGE_EXIT


def main(argv: list[str]) -> int:
    if argv[:1] == [JUDGE_COMMAND]:
        return judge.main(argv[1:])
    arguments = parse_arguments(argv)
    try:
        arm = load_arm(arguments.arm)
    except ArmInvalid as invalid:
        return usage(str(invalid))
    try:
        prompts = select(load_prompts(), arguments.only)
    except PromptsInvalid as invalid:
        return usage(str(invalid))
    if isinstance(prompts, str):
        return usage(prompts)
    label = arguments.label or (f"{PROBE_NAME}-{arm.name}" if arguments.probe else arm.name)
    if not LABEL_PATTERN.match(label):
        return usage(f"--label {label!r} must be letters, digits, '.', '_' or '-'")
    try:
        set_date = date.fromisoformat(arguments.date) if arguments.date else date.today()
    except ValueError:
        return usage(f"--date {arguments.date!r} is not YYYY-MM-DD")
    sealed_root = arguments.sealed_root.expanduser().resolve()
    refusal = sealed_root_refusal(sealed_root)
    if refusal:
        return usage(refusal)
    results_root = arguments.results_root.expanduser().resolve()
    set_name = f"{set_date.isoformat()}-{label}"
    refusal = guard(
        arm,
        CHECKOUT,
        results_root / set_name,
        arguments.claude_arg,
        require_clean=not (arguments.allow_dirty or arguments.provision_only or arguments.probe),
    )
    if refusal:
        return usage(refusal)
    if arguments.wheel is not None:
        wheel = arguments.wheel.expanduser().resolve()
        if not wheel.is_file():
            return usage(f"--wheel {wheel} is not a file")
        source = WheelSource.GIVEN
    else:
        try:
            wheel = build_wheel(CHECKOUT, sealed_root / set_name / DIST_NAME)
        except ProvisionFailed as failed:
            print(failed, file=sys.stderr)
            return 1
        source = WheelSource.BUILT
    config = Config(
        label=label,
        date=set_date.isoformat(),
        wheel=wheel,
        renderer=arguments.renderer.expanduser().resolve(),
        sealed_root=sealed_root,
        results_root=results_root,
        arm=arm,
        claude=arguments.claude,
        timeout_seconds=arguments.timeout_minutes * 60,
        claude_args=tuple(arguments.claude_arg),
        force=arguments.force,
        provision_only=arguments.provision_only,
        allow_dirty=arguments.allow_dirty,
        stop_at_usd=arguments.stop_at_usd,
        wheel_source=source,
        probe=arguments.probe,
        probe_model=arguments.probe_model,
    )
    if config.probe:
        return probe(config)
    return run_set(prompts, config)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
