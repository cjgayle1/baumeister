"""The model judge of P5 D9: score stored builds against the rubric's anchors under the seal.

For any stored set, each delivered build goes to a fresh sealed `claude -p` session (D5 as
amended). The session gets one message: the instructions, the prompt, the rubric and its anchors
from `docs/09-evaluation.md`, `query stats`, `query plan` for every level, lint's nine checks and
every render of the build's last iteration. It never gets the blueprint, the author's notes, the
style file, or which set, arm or phase built the build, and it has no tool but StructuredOutput,
so what it saw is exactly what the runner sent and recorded.

    uv run python -m benchmarks.run judge score benchmarks/results/<set> [--only ids]

`benchmarks/README.md`, "The judge", says how to run it and read what it writes.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import sys
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from enum import StrEnum
from pathlib import Path
from typing import Final, Literal, cast

from baumeister.lint import lint_build, lint_text
from baumeister.query import QueryError, UnknownLevel, plan_answer, read_run, stats_answer
from benchmarks.manifest import ManifestUnreadable, Result, read_set
from benchmarks.seal import (
    SEAL_FLAGS,
    SEAL_NAME,
    SEALED_ROOT,
    Check,
    Operator,
    ProbeUnreadable,
    inventory_checks,
    operator_inventory,
    read_init,
    sealed_root_refusal,
)
from benchmarks.session import (
    ENCODING,
    claude_version,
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

CHECKOUT: Final = Path(__file__).resolve().parents[1]
EVALUATION_DOC: Final = CHECKOUT / "docs" / "09-evaluation.md"
EVALUATION_SOURCE: Final = "docs/09-evaluation.md"
ANCHORS_START: Final = "## The rubric"
ANCHORS_END: Final = "### Worked examples"
NEXT_SECTION: Final = "## "
REQUIRED_HEADINGS: Final = ("### The scale", "### Anchors")
LINES: Final = (
    ("massing", "Massing and silhouette"),
    ("depth", "Depth and texture"),
    ("palette", "Palette"),
    ("roof", "Roof"),
    ("openings", "Openings"),
    ("interior", "Interior"),
    ("fidelity", "Fidelity to prompt"),
    ("claim", "Would a builder claim it"),
)

USAGE_EXIT: Final = 2
DELIVERED: Final = "delivered"
RUN_DIR: Final = "run"
SCHEMATIC: Final = "final.schem"
RENDERS: Final = "renders"
PNG_GLOB: Final = "*.png"
PROMPT_FILE: Final = "prompt.txt"
ANCHORS_FILE: Final = "anchors.md"
STATS_FILE: Final = "stats.txt"
LINT_FILE: Final = "lint.txt"
PLAN_FILE: Final = "plan-level-{level}.txt"
JUDGE_DIR: Final = "judge"
JUDGE_MARKER: Final = ".baumeister-judge"
SCORE_INSTRUCTIONS: Final = CHECKOUT / "benchmarks" / "judge-score.md"
PAIRWISE_INSTRUCTIONS: Final = CHECKOUT / "benchmarks" / "judge-pairwise.md"
PNG_MEDIA_TYPE: Final = "image/png"
GITIGNORE_NOTE: Final = (
    "renders are gitignored (benchmarks/results/**/renders/), so they exist only in the checkout "
    "that ran the set; judge from there"
)


class AnchorsMissing(Exception):
    """The evaluation doc lacks a heading the judge needs; the message names it."""


@dataclass(frozen=True)
class Anchors:
    text: str
    """From the ANCHORS_START line up to, not including, the ANCHORS_END line; newline-ended."""
    sha256: str
    source: str


def extract_anchors(doc: str, source: str = EVALUATION_SOURCE) -> Anchors:
    """The rubric, the scale and the anchors the judge reads, without the worked examples (DV4).

    The extract runs to the next `## ` heading when ANCHORS_END is absent. Raises AnchorsMissing
    naming the first heading the extract lacks.
    """
    lines = doc.splitlines()
    if ANCHORS_START not in lines:
        raise AnchorsMissing(f"{source} has no {ANCHORS_START!r} heading")
    start = lines.index(ANCHORS_START)
    end = next(
        (
            index
            for index in range(start + 1, len(lines))
            if lines[index] == ANCHORS_END or lines[index].startswith(NEXT_SECTION)
        ),
        len(lines),
    )
    extract = lines[start:end]
    wanted = [*REQUIRED_HEADINGS, *(f"#### {title}" for _, title in LINES)]
    missing = [heading for heading in wanted if heading not in extract]
    if missing:
        raise AnchorsMissing(
            f"{source} has no {missing[0]!r} heading between {ANCHORS_START!r} and {ANCHORS_END!r}"
        )
    text = "\n".join(extract).strip() + "\n"
    return Anchors(
        text=text, sha256=hashlib.sha256(text.encode(ENCODING)).hexdigest(), source=source
    )


def read_anchors(path: Path = EVALUATION_DOC) -> Anchors:
    return extract_anchors(path.read_text(encoding=ENCODING))


@dataclass(frozen=True)
class Build:
    """One delivered build as the judge reads it; never shown to the session."""

    set: str
    id: str
    prompt: str
    result_dir: Path
    run: str
    schematic_sha256: str

    def as_dict(self) -> dict[str, object]:
        return {
            "set": self.set,
            "result_dir": self.result_dir.name,
            "run": self.run,
            "schematic_sha256": self.schematic_sha256,
        }


@dataclass(frozen=True)
class Evidence:
    build: Build
    texts: tuple[tuple[str, str], ...]
    """(file name, text), in message order: stats, the plans by level, lint."""
    renders: tuple[Path, ...]
    """The PNGs of the last iteration, sorted by name."""


@dataclass(frozen=True)
class NoEvidence:
    status: Literal["no-build", "no-evidence"]
    reason: str


def gather(result: Result) -> Evidence | NoEvidence:
    """The text evidence regenerated from the delivered `final.schem`, and the last renders.

    Nothing the author saved is read: no packet text, no `lint.json`, no `job.json` or
    `views.json` (DV6). Only the PNGs come from the run.
    """
    run = result.directory / RUN_DIR
    if result.status != DELIVERED or result.delivered is None:
        return NoEvidence("no-build", f"the result is {result.status}, not {DELIVERED}")
    schematic = run / SCHEMATIC
    if not schematic.is_file():
        return NoEvidence("no-build", f"{RUN_DIR}/{SCHEMATIC} is missing")
    iteration = last_iteration(run)
    renders = tuple(sorted((iteration / RENDERS).glob(PNG_GLOB))) if iteration else ()
    if not renders:
        where = f"{RUN_DIR}/{iteration.name}/{RENDERS}" if iteration else f"{RUN_DIR}/iter_NN"
        return NoEvidence("no-evidence", f"{where} holds no PNG; {GITIGNORE_NOTE}")
    source = read_run(run)
    texts = [(STATS_FILE, stats_answer(source.grid, origin=source.origin).text)]
    level = 1
    while True:
        try:
            answer = plan_answer(source.grid, level=level)
        except UnknownLevel as unknown:
            if level == 1:
                texts.append((PLAN_FILE.format(level=level), str(unknown)))
            break
        except QueryError as failed:
            texts.append((PLAN_FILE.format(level=level), str(failed)))
            break
        context = [line for line in answer.context if "/" not in line]
        heading = "\n".join(context) + "\n\n" if context else ""
        texts.append((PLAN_FILE.format(level=level), heading + answer.text))
        level += 1
    report = lint_build(source.grid, events=None, origin=source.origin)
    texts.append((LINT_FILE, lint_text(report, shares=False)))
    build = Build(
        set=result.set,
        id=result.id,
        prompt=result.prompt,
        result_dir=result.directory,
        run=result.delivered.run,
        schematic_sha256=sha256_of(schematic),
    )
    return Evidence(build=build, texts=tuple(texts), renders=renders)


Side = tuple[str, Evidence]
"""(name, evidence): the name is "" for a lone build, "A" or "B" for a pair."""


class SealedRootRefused(Exception):
    """The sealed root is inside a work tree or under an instructions file."""


def _within(side: str, name: str) -> str:
    return f"{side}/{name}" if side else name


def staged_files(
    anchors: Anchors, prompt: str, sides: Sequence[Side]
) -> list[tuple[str, bytes | Path]]:
    """Every file a judge directory holds, by relative name, in message order."""
    files: list[tuple[str, bytes | Path]] = [
        (PROMPT_FILE, (prompt + "\n").encode(ENCODING)),
        (ANCHORS_FILE, anchors.text.encode(ENCODING)),
    ]
    for side, evidence in sides:
        files += [
            (_within(side, name), (text + "\n").encode(ENCODING)) for name, text in evidence.texts
        ]
        files += [
            (_within(side, f"{RENDERS}/{render.name}"), render) for render in evidence.renders
        ]
    return files


def evidence_hashes(anchors: Anchors, prompt: str, sides: Sequence[Side]) -> list[dict[str, str]]:
    return [
        {
            "file": name,
            "sha256": sha256_of(content)
            if isinstance(content, Path)
            else hashlib.sha256(content).hexdigest(),
        }
        for name, content in staged_files(anchors, prompt, sides)
    ]


def stage(sealed_root: Path, anchors: Anchors, prompt: str, sides: Sequence[Side]) -> Path:
    """Write `<sealed_root>/judge/<uuid>/`: the marker and exactly the files the message names.

    The path is opaque on purpose: Claude Code's system prompt names the working directory, so it
    never carries a set, an arm, a prompt id or a run name (DV3).
    """
    refusal = sealed_root_refusal(sealed_root)
    if refusal:
        raise SealedRootRefused(refusal)
    directory = sealed_root / JUDGE_DIR / uuid.uuid4().hex
    directory.mkdir(parents=True)
    (directory / JUDGE_MARKER).write_text("", encoding=ENCODING)
    for name, content in staged_files(anchors, prompt, sides):
        target = directory / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content.read_bytes() if isinstance(content, Path) else content)
    return directory


def _heading(name: str) -> str:
    if name == STATS_FILE:
        return "## query stats"
    if name == LINT_FILE:
        return "## lint"
    level = name.removeprefix("plan-level-").removesuffix(".txt")
    return f"## query plan, level {level}"


def message_line(
    instructions: str, anchors: Anchors, prompt: str, sides: Sequence[Side]
) -> tuple[str, list[dict[str, object]]]:
    """One stream-json user message line, and its record with every image replaced by
    {"type": "image", "file": <name>, "sha256": <hex>}."""
    blocks: list[dict[str, object]] = []
    record: list[dict[str, object]] = []

    def text(value: str) -> None:
        block: dict[str, object] = {"type": "text", "text": value}
        blocks.append(block)
        record.append(block)

    text(instructions.strip())
    text(f"## The prompt\n\n{prompt}")
    text(f"## The rubric and its anchors\n\n{anchors.text}")
    for side, evidence in sides:
        if side:
            text(f"# Build {side}")
        for name, body in evidence.texts:
            text(f"{_heading(name)}\n\n```text\n{body}\n```")
        for render in evidence.renders:
            data = render.read_bytes()
            text(f"View {render.name}")
            blocks.append(
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": PNG_MEDIA_TYPE,
                        "data": base64.b64encode(data).decode("ascii"),
                    },
                }
            )
            record.append(
                {
                    "type": "image",
                    "file": _within(side, f"{RENDERS}/{render.name}"),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
            )
    message = {"type": "user", "message": {"role": "user", "content": blocks}}
    return json.dumps(message), record


DEFAULT_MODEL: Final = "opus"
DEFAULT_SESSION_BUDGET_USD: Final = 3.0
DEFAULT_TIMEOUT_MINUTES: Final = 20.0
ATTEMPTS: Final = 2
JUDGE_SCHEMA: Final = 1
REASON_LIMIT: Final = 500
SCORE_MIN: Final = 1
SCORE_MAX: Final = 5
STRUCTURED_OUTPUT: Final = "StructuredOutput"
OWN_FLAGS: Final = ("--tools", "", "--permission-mode", "dontAsk", "--no-session-persistence")
INTERRUPTED_EXIT: Final = 130
RESULTS_DIR: Final = CHECKOUT / "benchmarks" / "results"
JUDGEMENT_NAME: Final = "judgement.json"
MESSAGE_NAME: Final = "message.json"
MESSAGE_TMP: Final = "message.jsonl.tmp"
COSTS_NAME: Final = "costs.jsonl"
SUMMARY_NAME: Final = "summary.md"
LABEL_PATTERN: Final = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
REPEAT_SUFFIX: Final = "-repeat-"
RESERVED_LABELS: Final = frozenset({"owner"})
"""Names beside the judge's labels that hold the owner's sittings (`owner.OWNER_DIR`)."""

REASON_SCHEMA: Final[dict[str, object]] = {
    "type": "string",
    "minLength": 1,
    "maxLength": REASON_LIMIT,
}
SCORE_SCHEMA: Final[dict[str, object]] = {
    "type": "object",
    "properties": {
        key: {
            "type": "object",
            "description": title,
            "properties": {
                "score": {"type": "integer", "minimum": SCORE_MIN, "maximum": SCORE_MAX},
                "reason": REASON_SCHEMA,
            },
            "required": ["score", "reason"],
            "additionalProperties": False,
        }
        for key, title in LINES
    },
    "required": [key for key, _ in LINES],
    "additionalProperties": False,
}
PAIRWISE_SCHEMA: Final[dict[str, object]] = {
    "type": "object",
    "properties": {
        "preferred": {"type": "string", "enum": ["A", "B"]},
        "reason": REASON_SCHEMA,
    },
    "required": ["preferred", "reason"],
    "additionalProperties": False,
}


def canonical(schema: Mapping[str, object]) -> str:
    return json.dumps(schema, sort_keys=True, separators=(",", ":"))


class AnswerInvalid(Exception):
    """structured_output that is not the schema's shape; the message names the first bad field."""


def _exact_keys(value: object, keys: Sequence[str], where: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise AnswerInvalid(f"{where} is {type(value).__name__}, not an object")
    found = cast(dict[str, object], value)
    missing = [key for key in keys if key not in found]
    if missing:
        raise AnswerInvalid(f"{where}{missing[0]} is missing")
    extra = sorted(str(key) for key in found if key not in keys)
    if extra:
        raise AnswerInvalid(f"{where}{extra[0]} is not a key of the schema")
    return found


def _reason(value: object, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AnswerInvalid(f"{where} must be a non-empty string")
    if len(value) > REASON_LIMIT:
        raise AnswerInvalid(f"{where} is {len(value)} characters, over {REASON_LIMIT}")
    if "\n" in value or "\r" in value:
        raise AnswerInvalid(f"{where} has a line break")
    return value


def validate_scores(answer: object) -> dict[str, dict[str, object]]:
    """The eight lines, each exactly {score: 1..5, reason}, in rubric order."""
    found = _exact_keys(answer, [key for key, _ in LINES], "")
    scores: dict[str, dict[str, object]] = {}
    for key, _ in LINES:
        line = _exact_keys(found[key], ("score", "reason"), f"{key}.")
        score = line["score"]
        if isinstance(score, bool) or not isinstance(score, int):
            raise AnswerInvalid(f"{key}.score is {score!r}, not a whole number")
        if not SCORE_MIN <= score <= SCORE_MAX:
            raise AnswerInvalid(f"{key}.score is {score}, outside {SCORE_MIN} to {SCORE_MAX}")
        scores[key] = {"score": score, "reason": _reason(line["reason"], f"{key}.reason")}
    return scores


def validate_preference(answer: object) -> dict[str, str]:
    """Exactly {preferred: "A" | "B", reason}."""
    found = _exact_keys(answer, ("preferred", "reason"), "")
    preferred = found["preferred"]
    if preferred not in ("A", "B"):
        raise AnswerInvalid(f"preferred is {preferred!r}, not A or B")
    return {"preferred": cast(str, preferred), "reason": _reason(found["reason"], "reason")}


@dataclass(frozen=True)
class Kind:
    """One kind of judgement: its instructions, its schema and the check of its answer."""

    name: Literal["score", "pairwise"]
    instructions: Path
    schema: Mapping[str, object]
    validate: Callable[[object], Mapping[str, object]]

    @property
    def instructions_text(self) -> str:
        return self.instructions.read_text(encoding=ENCODING)

    @property
    def instructions_sha256(self) -> str:
        return sha256_of(self.instructions)

    @property
    def schema_sha256(self) -> str:
        return hashlib.sha256(canonical(self.schema).encode(ENCODING)).hexdigest()


SCORE: Final = Kind("score", SCORE_INSTRUCTIONS, SCORE_SCHEMA, validate_scores)
PAIRWISE: Final = Kind("pairwise", PAIRWISE_INSTRUCTIONS, PAIRWISE_SCHEMA, validate_preference)


def judge_argv(
    claude: str,
    model: str,
    schema: Mapping[str, object],
    session_id: str,
    budget_usd: float,
) -> list[str]:
    """The sealed judge session: the seal of `seal.py` and the judge's three narrowings (DV2)."""
    return [
        claude,
        "-p",
        "--model",
        model,
        "--input-format",
        "stream-json",
        "--output-format",
        "stream-json",
        "--verbose",
        "--session-id",
        session_id,
        "--json-schema",
        canonical(schema),
        "--max-budget-usd",
        f"{budget_usd:g}",
        *OWN_FLAGS,
        *SEAL_FLAGS,
    ]


class Failure(StrEnum):
    TIMEOUT = "timeout"
    EXIT = "exit"
    UNREADABLE = "unreadable"
    ERROR = "error"
    NO_ANSWER = "no-answer"
    INVALID = "invalid"
    SEAL = "seal"
    INTERRUPTED = "interrupted"


FINAL: Final = frozenset({Failure.SEAL, Failure.INTERRUPTED})
"""Failures that are never retried and stop the whole judge run."""


@dataclass(frozen=True)
class Attempt:
    number: int
    session_id: str
    exit_code: int | None
    wall_clock_seconds: float
    cost_usd: float | None
    subtype: str | None
    models_used: list[str] | None
    inventory: dict[str, object] | None
    seal_checks: list[dict[str, object]]
    answer: dict[str, object] | None
    failure: Failure | None
    detail: str | None

    def as_dict(self) -> dict[str, object]:
        return {
            "number": self.number,
            "session_id": self.session_id,
            "exit_code": self.exit_code,
            "wall_clock_seconds": round(self.wall_clock_seconds, 3),
            "cost_usd": self.cost_usd,
            "subtype": self.subtype,
            "models_used": self.models_used,
            "inventory": self.inventory,
            "seal_checks": self.seal_checks,
            "answer": self.answer,
            "failure": self.failure.value if self.failure else None,
            "detail": self.detail,
        }


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def result_event(stream: Path) -> dict[str, object] | None:
    """The last `result` event of a stream-json stdout, or None."""
    try:
        lines = stream.read_text(encoding=ENCODING, errors="replace").splitlines()
    except OSError:
        return None
    found: dict[str, object] | None = None
    for line in lines:
        try:
            loaded: object = json.loads(line)
        except ValueError:
            continue
        if isinstance(loaded, dict) and cast(dict[str, object], loaded).get("type") == "result":
            found = cast(dict[str, object], loaded)
    return found


@dataclass(frozen=True)
class JudgeConfig:
    """One invocation's options, as the command line sets them."""

    label: str | None = None
    model: str = DEFAULT_MODEL
    claude: str = "claude"
    sealed_root: Path = SEALED_ROOT
    results_root: Path = RESULTS_DIR
    budget_usd: float = DEFAULT_SESSION_BUDGET_USD
    timeout_seconds: float = DEFAULT_TIMEOUT_MINUTES * 60
    force: bool = False
    stop_at_usd: float | None = None
    allow_dirty: bool = False
    checkout: Path = CHECKOUT
    evaluation_doc: Path = EVALUATION_DOC


@dataclass(frozen=True)
class Context:
    """What every judgement of one invocation runs against, read once."""

    config: JudgeConfig
    kind: Kind
    label: str
    label_dir: Path
    anchors: Anchors
    commit: str | None
    dirty: bool | None
    claude_version: str | None
    operator: Operator
    instructions_text: str = field(repr=False)
    repeat_of: str | None = None

    def judge_section(self, attempts: Sequence[Attempt]) -> dict[str, object]:
        used = sorted({model for attempt in attempts for model in attempt.models_used or []})
        return {
            "model": self.config.model,
            "models_used": used,
            "claude_version": self.claude_version,
            "seal": {"name": SEAL_NAME, "flags": list(SEAL_FLAGS)},
            "own_flags": list(OWN_FLAGS),
            "budget_usd": self.config.budget_usd,
            "timeout_seconds": self.config.timeout_seconds,
            "instructions": {
                "file": self.kind.instructions.relative_to(CHECKOUT).as_posix(),
                "sha256": self.kind.instructions_sha256,
            },
            "schema_sha256": self.kind.schema_sha256,
            "commit": self.commit,
            "dirty": self.dirty,
        }

    def anchors_section(self) -> dict[str, object]:
        return {"source": self.anchors.source, "sha256": self.anchors.sha256, "end": ANCHORS_END}


def attempt(
    number: int, context: Context, staged: Path, line: str, out_dir: Path, stem: str
) -> Attempt:
    """Run one sealed judge session on the message and classify how it ended."""
    config = context.config
    session_id = str(uuid.uuid4())
    message = out_dir / MESSAGE_TMP
    message.write_text(line + "\n", encoding=ENCODING)
    stdout = out_dir / f"{stem}-{number}.jsonl"
    try:
        ended = run_process(
            judge_argv(
                config.claude, config.model, context.kind.schema, session_id, config.budget_usd
            ),
            cwd=staged,
            env=clean_env(os.environ),
            timeout_seconds=config.timeout_seconds,
            stdout_path=stdout,
            stderr_path=out_dir / f"{stem}-{number}.err",
            stdin_path=message,
        )
    finally:
        message.unlink(missing_ok=True)
    result = result_event(stdout) or {}
    usage = result.get("modelUsage")
    subtype = result.get("subtype")
    inventory: dict[str, object] | None = None
    seal_checks: list[dict[str, object]] = []

    def ended_with(
        failure: Failure | None, detail: str | None, answer: dict[str, object] | None = None
    ) -> Attempt:
        return Attempt(
            number=number,
            session_id=session_id,
            exit_code=ended.exit_code,
            wall_clock_seconds=ended.wall_clock_seconds,
            cost_usd=_number(result.get("total_cost_usd")),
            subtype=subtype if isinstance(subtype, str) else None,
            models_used=sorted(str(key) for key in cast(dict[object, object], usage))
            if isinstance(usage, dict)
            else None,
            inventory=inventory,
            seal_checks=seal_checks,
            answer=answer,
            failure=failure,
            detail=detail,
        )

    if ended.interrupted:
        return ended_with(Failure.INTERRUPTED, "interrupted by Ctrl-C; the session was killed")
    if ended.timed_out:
        return ended_with(
            Failure.TIMEOUT, f"killed at the {config.timeout_seconds:g}-second session timeout"
        )
    try:
        sealed = read_init(stdout)
    except ProbeUnreadable as unreadable:
        if ended.exit_code != 0:
            return ended_with(Failure.EXIT, f"claude exited {ended.exit_code}")
        return ended_with(Failure.UNREADABLE, one_line(unreadable))
    inventory = sealed.as_dict()
    checks = (
        *inventory_checks(sealed, context.operator),
        Check(
            "tools",
            sealed.tools == (STRUCTURED_OUTPUT,),
            f"tools: {', '.join(sealed.tools) or 'none'}",
        ),
    )
    seal_checks = [check.as_dict() for check in checks]
    failed = [check for check in checks if not check.passed]
    if failed:
        return ended_with(
            Failure.SEAL,
            "; ".join(f"{check.name}: {check.evidence}" for check in failed),
        )
    if ended.exit_code != 0:
        return ended_with(Failure.EXIT, f"claude exited {ended.exit_code}")
    if result.get("is_error") is True:
        return ended_with(Failure.ERROR, f"claude reported is_error ({subtype})")
    answer = result.get("structured_output")
    if answer is None:
        return ended_with(Failure.NO_ANSWER, "the result event has no structured_output")
    try:
        validated = context.kind.validate(answer)
    except AnswerInvalid as invalid:
        return ended_with(Failure.INVALID, str(invalid))
    return ended_with(None, None, dict(validated))


def judge_once(
    context: Context, staged: Path, line: str, out_dir: Path, stem: str = "attempt"
) -> list[Attempt]:
    """Up to ATTEMPTS fresh sessions on one message, stopping at an answer, a seal breach or an
    interrupt (PD4)."""
    attempts: list[Attempt] = []
    for number in range(1, ATTEMPTS + 1):
        attempts.append(attempt(number, context, staged, line, out_dir, stem))
        if attempts[-1].failure is None or attempts[-1].failure in FINAL:
            break
    return attempts


class Status(StrEnum):
    SCORED = "scored"
    JUDGED = "judged"
    FAILED = "failed"
    NO_BUILD = "no-build"
    NO_EVIDENCE = "no-evidence"


OK: Final = frozenset({Status.SCORED, Status.JUDGED, Status.NO_BUILD})


def failures(attempts: Sequence[Attempt]) -> str:
    return "; ".join(
        f"attempt {attempt.number}: {attempt.failure}: {attempt.detail}"
        for attempt in attempts
        if attempt.failure
    )


def cost_of(attempts: Sequence[Attempt]) -> float | None:
    known = [attempt.cost_usd for attempt in attempts if attempt.cost_usd is not None]
    return sum(known) if known else None


def remove_staged(staged: Path) -> None:
    """Remove a judge directory this module made; anything without the marker is left alone."""
    if (staged / JUDGE_MARKER).is_file():
        shutil.rmtree(staged)


def append_costs(
    context: Context, prompt_id: str, attempts: Sequence[Attempt], order: int | None = None
) -> None:
    with (context.label_dir / COSTS_NAME).open("a", encoding=ENCODING) as costs:
        for each in attempts:
            line = {
                "label": context.label,
                "kind": context.kind.name,
                "id": prompt_id,
                "order": order,
                "attempt": each.number,
                "session_id": each.session_id,
                "failure": each.failure.value if each.failure else None,
                "cost_usd": each.cost_usd,
                "wall_clock_seconds": round(each.wall_clock_seconds, 3),
            }
            costs.write(json.dumps(line) + "\n")


def read_costs(label_dir: Path) -> list[dict[str, object]]:
    path = label_dir / COSTS_NAME
    if not path.is_file():
        return []
    lines: list[dict[str, object]] = []
    for line in path.read_text(encoding=ENCODING).splitlines():
        try:
            loaded: object = json.loads(line)
        except ValueError:
            continue
        if isinstance(loaded, dict):
            lines.append(cast(dict[str, object], loaded))
    return lines


def known_spend(label_dir: Path) -> float:
    return sum(cost for line in read_costs(label_dir) if (cost := _number(line.get("cost_usd"))))


def read_judgements(label_dir: Path) -> list[dict[str, object]]:
    records = [
        record
        for path in sorted(label_dir.glob(f"*/{JUDGEMENT_NAME}"))
        if (record := read_object(path)) is not None
    ]
    return sorted(records, key=lambda record: (_index(record), str(record.get("id"))))


def _index(record: Mapping[str, object]) -> int:
    index = record.get("index")
    return index if isinstance(index, int) and not isinstance(index, bool) else 0


def _section(record: Mapping[str, object], key: str) -> dict[str, object]:
    value = record.get(key)
    return cast(dict[str, object], value) if isinstance(value, dict) else {}


def _judge_of(record: Mapping[str, object]) -> dict[str, object]:
    judge = _section(record, "judge")
    return {
        "kind": record.get("kind"),
        "model": judge.get("model"),
        "anchors": _section(record, "anchors").get("sha256"),
        "instructions": _section(judge, "instructions").get("sha256"),
        "schema": judge.get("schema_sha256"),
    }


def _this_judge(context: Context) -> dict[str, object]:
    return {
        "kind": context.kind.name,
        "model": context.config.model,
        "anchors": context.anchors.sha256,
        "instructions": context.kind.instructions_sha256,
        "schema": context.kind.schema_sha256,
    }


def _differs(recorded: Mapping[str, object], wanted: Mapping[str, object]) -> str | None:
    for key, value in wanted.items():
        if recorded.get(key) != value:
            return f"{key} {str(recorded.get(key))[:12]}, not {str(value)[:12]}"
    return None


def label_refusal(context: Context) -> str | None:
    """Why this run cannot join the label: a label holds one judge (PD3)."""
    for record in read_judgements(context.label_dir):
        difference = _differs(_judge_of(record), _this_judge(context))
        if difference:
            return (
                f"{context.label_dir} already holds {record.get('id')} judged with {difference}; "
                "a label holds one judge, so use another --label"
            )
    return None


def _money(value: float | None) -> str:
    return "-" if value is None else f"${value:.2f}"


def write_summary(context: Context, title: str) -> None:
    """Rebuild `summary.md` from every judgement in the label and from `costs.jsonl`."""
    records = read_judgements(context.label_dir)
    if context.kind is SCORE:
        keys = [key for key, _ in LINES]
        rows = [
            f"| id | status | {' | '.join(keys)} | cost |",
            f"|---|---|{'---|' * len(keys)}---|",
        ]
        for record in records:
            scores = _section(record, "scores")
            cells = [str(_section(scores, key).get("score", "-")) for key in keys]
            rows.append(
                f"| {record.get('id')} | {record.get('status')} | {' | '.join(cells)} "
                f"| {_money(_number(record.get('cost_usd')))} |"
            )
    else:
        rows = ["| id | status | winner | order 1 | order 2 | cost |", "|---|---|---|---|---|---|"]
        for record in records:
            orders = record.get("orders")
            picks = [
                str(cast(dict[str, object], order).get("preferred") or "-")
                for order in (cast(list[object], orders) if isinstance(orders, list) else [])
                if isinstance(order, dict)
            ]
            picks += ["-"] * (2 - len(picks))
            rows.append(
                f"| {record.get('id')} | {record.get('status')} | {record.get('winner') or '-'} "
                f"| {picks[0]} | {picks[1]} | {_money(_number(record.get('cost_usd')))} |"
            )
    costs = read_costs(context.label_dir)
    known = [cost for line in costs if (cost := _number(line.get("cost_usd"))) is not None]
    commit = f"`{context.commit or 'unknown'}`" + (" (dirty)" if context.dirty else "")
    lines = [
        f"# Judge {context.label}: {title}",
        "",
        f"- Kind: {context.kind.name}",
        f"- Model: `{context.config.model}`",
        f"- Anchors: `{context.anchors.source}` to `{ANCHORS_END}`, sha256 "
        f"`{context.anchors.sha256[:12]}`",
        f"- Instructions: `{context.kind.instructions.name}`, sha256 "
        f"`{context.kind.instructions_sha256[:12]}`",
        f"- Commit: {commit}",
        f"- Seal: `{SEAL_NAME}` and {' '.join(repr(flag) for flag in OWN_FLAGS)}",
        *([f"- Repeat of: `{context.repeat_of}`"] if context.repeat_of else []),
        "",
        f"Written {now()}. One row per id, its latest judgement; `{COSTS_NAME}` holds every "
        "session. Costs are the list-price figures Claude Code reports.",
        "",
        *rows,
        "",
        f"- All sessions: {_money(sum(known))} over {len(costs)} sessions ({COSTS_NAME})",
        f"- Sessions with unknown cost: {len(costs) - len(known)}",
        "",
    ]
    (context.label_dir / SUMMARY_NAME).write_text("\n".join(lines), encoding=ENCODING)


def _base_record(
    context: Context, result: Result, status: Status, error: str | None
) -> dict[str, object]:
    return {
        "schema": JUDGE_SCHEMA,
        "kind": context.kind.name,
        "label": context.label,
        "repeat_of": context.repeat_of,
        "set": result.set,
        "index": result.index,
        "id": result.id,
        "prompt": result.prompt,
        "status": status.value,
        "error": error,
    }


def score_one(context: Context, result: Result) -> tuple[Status, list[Attempt]]:
    """Gather, stage, judge and record one build, whatever happens."""
    out_dir = context.label_dir / result.id
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    started_at = now()
    attempts: list[Attempt] = []
    staged: Path | None = None
    build: dict[str, object] | None = {"result_dir": result.directory.name}
    evidence: list[dict[str, str]] = []
    scores: dict[str, object] | None = None
    status, error = Status.FAILED, None
    try:
        found = gather(result)
    except Exception as failed:
        found = None
        error = f"the evidence could not be read: {one_line(failed)}"
    if isinstance(found, NoEvidence):
        status, error = Status(found.status), found.reason
    elif isinstance(found, Evidence):
        build = found.build.as_dict()
        sides: list[Side] = [("", found)]
        evidence = evidence_hashes(context.anchors, result.prompt, sides)
        staged = stage(context.config.sealed_root, context.anchors, result.prompt, sides)
        line, record = message_line(
            context.instructions_text, context.anchors, result.prompt, sides
        )
        write_json(out_dir / MESSAGE_NAME, record)
        attempts = judge_once(context, staged, line, out_dir)
        append_costs(context, result.id, attempts)
        if attempts[-1].failure is None:
            status, error, scores = Status.SCORED, None, attempts[-1].answer
            remove_staged(staged)
        else:
            status, error = Status.FAILED, failures(attempts)
    judgement = {
        **_base_record(context, result, status, error),
        "build": build,
        "judge": context.judge_section(attempts),
        "anchors": context.anchors_section(),
        "evidence": evidence,
        "scores": scores,
        "attempts": [each.as_dict() for each in attempts],
        "cost_usd": cost_of(attempts),
        "staged_dir": str(staged) if staged and staged.exists() else None,
        "started_at": started_at,
        "finished_at": now(),
    }
    write_json(out_dir / JUDGEMENT_NAME, judgement)
    return status, attempts


def _progress(
    prompt_id: str, status: Status, attempts: Sequence[Attempt], error: str | None
) -> str:
    sessions = len(attempts)
    return (
        f"{prompt_id}: {status.value}, cost {_money(cost_of(attempts))}, "
        f"{sessions} session{'' if sessions == 1 else 's'}" + (f", {error}" if error else "")
    )


def select(known: Sequence[str], only: Sequence[str] | None) -> list[str] | str:
    """The ids `--only` names, in set order, or the message naming the unknown ids."""
    if not only:
        return list(known)
    unknown = [name for name in only if name not in known]
    if unknown:
        return f"--only names unknown ids: {', '.join(unknown)}; known: {', '.join(sorted(known))}"
    return [name for name in known if name in only]


def usage(message: str) -> int:
    print(message, file=sys.stderr)
    return USAGE_EXIT


def _read_results(set_dir: Path) -> tuple[Result, ...] | str:
    try:
        results = read_set(set_dir)
    except ManifestUnreadable as unreadable:
        return str(unreadable)
    if not results:
        return f"{set_dir} holds no results"
    return results


def _common_refusal(config: JudgeConfig) -> str | None:
    refusal = sealed_root_refusal(config.sealed_root)
    if refusal:
        return refusal
    if not config.allow_dirty and dirty(config.checkout):
        return (
            f"{config.checkout} has uncommitted changes outside benchmarks/results/, so the "
            "commit would not say which engine wrote the evidence or which files were hashed; "
            "commit them, or pass --allow-dirty"
        )
    return None


def _context(
    config: JudgeConfig, kind: Kind, label: str, label_dir: Path, repeat_of: str | None = None
) -> Context | str:
    try:
        anchors = read_anchors(config.evaluation_doc)
    except AnchorsMissing as missing:
        return str(missing)
    if not LABEL_PATTERN.match(label):
        return f"--label {label!r} must be letters, digits, '.', '_' or '-'"
    if label in RESERVED_LABELS:
        return f"--label {label!r} is reserved: that directory holds the owner's sittings"
    return Context(
        config=config,
        kind=kind,
        label=label,
        label_dir=label_dir,
        anchors=anchors,
        commit=git(config.checkout, "rev-parse", "HEAD"),
        dirty=dirty(config.checkout),
        claude_version=claude_version(config.claude),
        operator=operator_inventory(Path.home()),
        repeat_of=repeat_of,
        instructions_text=kind.instructions_text,
    )


def next_repeat(judge_root: Path, of: str) -> str:
    pattern = re.compile(rf"^{re.escape(of + REPEAT_SUFFIX)}(\d+)$")
    names = [path.name for path in judge_root.iterdir()] if judge_root.is_dir() else []
    taken = [int(found.group(1)) for name in names if (found := pattern.match(name))]
    return f"{of}{REPEAT_SUFFIX}{max(taken, default=0) + 1}"


def repeat_refusal(context: Context, original: Path, results: Sequence[Result]) -> str | None:
    """Why the repeat would not measure the judge's noise alone (PD2): a selected id not scored
    under the original label, or a judge or evidence that changed since."""
    for result in results:
        record = read_object(original / result.id / JUDGEMENT_NAME)
        where = f"--of {original.name}: {result.id}"
        if record is None or record.get("status") != Status.SCORED.value:
            status = record.get("status") if record else "not judged"
            return f"{where} is {status} there, not scored; a repeat re-scores scored builds only"
        difference = _differs(_judge_of(record), _this_judge(context))
        if difference:
            return f"{where} was judged with {difference}; a repeat needs the same judge"
        found = gather(result)
        if not isinstance(found, Evidence):
            return f"{where}: {found.reason}"
        now_hashes = evidence_hashes(context.anchors, result.prompt, [("", found)])
        if now_hashes != record.get("evidence"):
            recorded = record.get("evidence")
            before = (
                {
                    str(cast(dict[str, object], item).get("file")): cast(
                        dict[str, object], item
                    ).get("sha256")
                    for item in cast(list[object], recorded)
                    if isinstance(item, dict)
                }
                if isinstance(recorded, list)
                else {}
            )
            changed = next(
                (item["file"] for item in now_hashes if before.get(item["file"]) != item["sha256"]),
                "the file list",
            )
            return f"{where}: the evidence changed since ({changed}); a repeat needs the same build"
    return None


def score(
    set_dir: Path,
    config: JudgeConfig,
    *,
    only: Sequence[str] | None,
    repeat_of: str | None = None,
) -> int:
    """Score every selected build of a set, or re-score them under `repeat_of` (PD2)."""
    results = _read_results(set_dir)
    if isinstance(results, str):
        return usage(results)
    ids = select([result.id for result in results], only)
    if isinstance(ids, str):
        return usage(ids)
    selected = [result for result in results if result.id in ids]
    refusal = _common_refusal(config)
    if refusal:
        return usage(refusal)
    judge_root = config.results_root / set_dir.name / JUDGE_DIR
    original: Path | None = None
    if repeat_of is not None:
        original = judge_root / repeat_of
        recorded = read_judgements(original) if original.is_dir() else []
        if not recorded:
            return usage(f"--of {repeat_of}: {original} holds no judgements")
        model = _section(recorded[0], "judge").get("model")
        config = replace(config, model=str(model))
    label = config.label or (
        next_repeat(judge_root, repeat_of)
        if repeat_of
        else f"{date.today().isoformat()}-{config.model}"
    )
    context = _context(config, SCORE, label, judge_root / label, repeat_of)
    if isinstance(context, str):
        return usage(context)
    refusal = label_refusal(context)
    if refusal is None and original is not None:
        refusal = repeat_refusal(context, original, selected)
    if refusal:
        return usage(refusal)
    return walk(
        context,
        [(result.id, result) for result in selected],
        f"{set_dir.name}" + (f", repeat of {repeat_of}" if repeat_of else ""),
        lambda result: score_one(context, result),
    )


def walk[T](
    context: Context,
    items: Sequence[tuple[str, T]],
    title: str,
    judge: Callable[[T], tuple[Status, list[Attempt]]],
) -> int:
    """Judge each item in turn, keep the summary current, and apply the stops."""
    context.label_dir.mkdir(parents=True, exist_ok=True)
    print(
        f"judge {context.label} ({context.kind.name}, {context.config.model}) on {title}: "
        f"{len(items)} id{'' if len(items) == 1 else 's'}, results in {context.label_dir}",
        flush=True,
    )
    attempted: list[Status] = []
    try:
        for prompt_id, item in items:
            existing = read_object(context.label_dir / prompt_id / JUDGEMENT_NAME) or {}
            previous = existing.get("status")
            if previous in (Status.SCORED.value, Status.JUDGED.value) and not context.config.force:
                print(f"{prompt_id}: already {previous}, skipped (--force re-judges it)")
                continue
            spent = known_spend(context.label_dir)
            stop = context.config.stop_at_usd
            if stop is not None and spent >= stop:
                print(
                    f"--stop-at-usd {stop:.2f} reached: the label has recorded {_money(spent)}; "
                    f"{prompt_id} and every later id not started"
                )
                break
            print(f"{prompt_id}: started {now()}", flush=True)
            status, attempts = judge(item)
            attempted.append(status)
            record = read_object(context.label_dir / prompt_id / JUDGEMENT_NAME) or {}
            error = record.get("error")
            print(_progress(prompt_id, status, attempts, str(error) if error else None), flush=True)
            write_summary(context, title)
            last = attempts[-1].failure if attempts else None
            if last is Failure.INTERRUPTED:
                return INTERRUPTED_EXIT
            if last is Failure.SEAL:
                print(f"seal breach: {prompt_id}'s session was not sealed; the run stops")
                return 1
    except KeyboardInterrupt:
        write_summary(context, title)
        return INTERRUPTED_EXIT
    write_summary(context, title)
    print(f"summary: {context.label_dir / SUMMARY_NAME}")
    return 0 if all(status in OK for status in attempted) else 1


PAIRWISE_DIR: Final = "pairwise"
ORDERS: Final = (("first", "second"), ("second", "first"))
"""Order one shows the first set's build as A, order two shows it as B (PD6)."""


def pairwise_one(
    context: Context, prompt_id: str, first: Result | None, second: Result | None
) -> tuple[Status, list[Attempt]]:
    """Judge one prompt's two builds in both orders and record the winner, whatever happens."""
    out_dir = context.label_dir / prompt_id
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    started_at = now()
    paired = {"first": first, "second": second}
    present = [result for result in (first, second) if result is not None]
    prompt = present[0].prompt
    attempts: list[Attempt] = []
    builds: dict[str, object] = {
        side: {"result_dir": result.directory.name} if result else None
        for side, result in paired.items()
    }
    orders: list[dict[str, object]] = []
    kept: list[str] = []
    evidence: list[dict[str, str]] = []
    winner: str | None = None
    status, error = Status.FAILED, None
    found: dict[str, Evidence | NoEvidence] = {}
    for side, result in paired.items():
        if result is None:
            found[side] = NoEvidence("no-build", f"the {side} set holds no {prompt_id}")
            continue
        try:
            found[side] = gather(result)
        except Exception as failed:
            error = f"the {side} build's evidence could not be read: {one_line(failed)}"
    lacking = {side: item for side, item in found.items() if isinstance(item, NoEvidence)}
    gathered = {side: item for side, item in found.items() if isinstance(item, Evidence)}
    if lacking:
        any_build_missing = any(item.status == "no-build" for item in lacking.values())
        status = Status.NO_BUILD if any_build_missing else Status.NO_EVIDENCE
        error = "; ".join(f"{side}: {item.reason}" for side, item in lacking.items())
    elif len(gathered) == len(ORDERS):
        builds = {side: item.build.as_dict() for side, item in gathered.items()}
        evidence = evidence_hashes(context.anchors, prompt, list(gathered.items()))
        for number, (a, b) in enumerate(ORDERS, start=1):
            sides: list[Side] = [("A", gathered[a]), ("B", gathered[b])]
            staged = stage(context.config.sealed_root, context.anchors, prompt, sides)
            line, record = message_line(context.instructions_text, context.anchors, prompt, sides)
            write_json(out_dir / f"message-{number}.json", record)
            tried = judge_once(context, staged, line, out_dir, f"order-{number}-attempt")
            append_costs(context, prompt_id, tried, order=number)
            attempts += tried
            answer = tried[-1].answer
            if answer is not None:
                preferred = str(answer["preferred"])
                orders.append(
                    {
                        "order": number,
                        "a": a,
                        "b": b,
                        "status": Status.JUDGED.value,
                        "preferred": preferred,
                        "build": a if preferred == "A" else b,
                        "reason": answer["reason"],
                        "error": None,
                        "attempts": [each.as_dict() for each in tried],
                    }
                )
                remove_staged(staged)
                continue
            orders.append(
                {
                    "order": number,
                    "a": a,
                    "b": b,
                    "status": Status.FAILED.value,
                    "preferred": None,
                    "build": None,
                    "reason": None,
                    "error": failures(tried),
                    "attempts": [each.as_dict() for each in tried],
                }
            )
            kept.append(str(staged))
            if tried[-1].failure in FINAL:
                break
        failed_orders = [order for order in orders if order["status"] != Status.JUDGED.value]
        if failed_orders or len(orders) < len(ORDERS):
            status = Status.FAILED
            error = "; ".join(
                f"order {order['order']}: {order['error']}" for order in failed_orders
            )
        else:
            status = Status.JUDGED
            picked = {order["build"] for order in orders}
            winner = str(orders[0]["build"]) if len(picked) == 1 else "tie"
    judgement = {
        "schema": JUDGE_SCHEMA,
        "kind": context.kind.name,
        "label": context.label,
        "repeat_of": None,
        "sets": {side: result.set if result else None for side, result in paired.items()},
        "index": present[0].index,
        "id": prompt_id,
        "prompt": prompt,
        "status": status.value,
        "error": error,
        "winner": winner,
        "builds": builds,
        "orders": orders,
        "judge": context.judge_section(attempts),
        "anchors": context.anchors_section(),
        "evidence": evidence,
        "cost_usd": cost_of(attempts),
        "staged_dirs": kept,
        "started_at": started_at,
        "finished_at": now(),
    }
    write_json(out_dir / JUDGEMENT_NAME, judgement)
    return status, attempts


def pairwise(
    first_set: Path, second_set: Path, config: JudgeConfig, *, only: Sequence[str] | None
) -> int:
    """Judge each prompt of two sets side by side in both orders; a split is a tie (PD6)."""
    first_results = _read_results(first_set)
    if isinstance(first_results, str):
        return usage(first_results)
    second_results = _read_results(second_set)
    if isinstance(second_results, str):
        return usage(second_results)
    firsts = {result.id: result for result in first_results}
    seconds = {result.id: result for result in second_results}
    known = [*firsts, *(prompt_id for prompt_id in seconds if prompt_id not in firsts)]
    ids = select(known, only)
    if isinstance(ids, str):
        return usage(ids)
    for prompt_id in ids:
        first, second = firsts.get(prompt_id), seconds.get(prompt_id)
        if first and second and first.prompt != second.prompt:
            return usage(
                f"{prompt_id} is {first.prompt!r} in {first_set.name} but {second.prompt!r} in "
                f"{second_set.name}; a pair judges two builds of one prompt"
            )
    refusal = _common_refusal(config)
    if refusal:
        return usage(refusal)
    label = config.label or f"{date.today().isoformat()}-{config.model}"
    pair = f"{first_set.name}--{second_set.name}"
    label_dir = config.results_root / PAIRWISE_DIR / pair / label
    context = _context(config, PAIRWISE, label, label_dir)
    if isinstance(context, str):
        return usage(context)
    refusal = label_refusal(context)
    if refusal:
        return usage(refusal)
    return walk(
        context,
        [
            (prompt_id, (prompt_id, firsts.get(prompt_id), seconds.get(prompt_id)))
            for prompt_id in ids
        ],
        f"{first_set.name} against {second_set.name}",
        lambda item: pairwise_one(context, *item),
    )


DESCRIPTION: Final = (
    "Judge stored benchmark builds against the rubric's anchors in sealed claude -p sessions: "
    "uv run python -m benchmarks.run judge score benchmarks/results/<set>"
)


def parse_arguments(argv: list[str]) -> argparse.Namespace:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--only", default=None, help="comma-separated prompt ids; all")
    common.add_argument("--label", default=None, help="the label directory's name")
    common.add_argument("--force", action="store_true", help="re-judge judged ids too")
    common.add_argument(
        "--results-root", type=Path, default=RESULTS_DIR, help="where judgements are written"
    )
    common.add_argument(
        "--sealed-root", type=Path, default=SEALED_ROOT, help="where judge directories go"
    )
    common.add_argument("--claude", default="claude", help="the claude executable")
    common.add_argument(
        "--timeout-minutes", type=float, default=DEFAULT_TIMEOUT_MINUTES, help="per session"
    )
    common.add_argument(
        "--session-budget-usd",
        type=float,
        default=DEFAULT_SESSION_BUDGET_USD,
        help="claude's --max-budget-usd per session; checked only after a turn",
    )
    common.add_argument(
        "--stop-at-usd",
        type=float,
        default=None,
        help="start no session once the label's recorded spend reaches this",
    )
    common.add_argument(
        "--allow-dirty",
        action="store_true",
        help="judge from a checkout with uncommitted changes; the judgement says dirty",
    )
    parser = argparse.ArgumentParser(prog="benchmarks.run judge", description=DESCRIPTION)
    modes = parser.add_subparsers(dest="mode", required=True)
    scoring = modes.add_parser("score", parents=[common], help="score every build of a set")
    scoring.add_argument("set_dir", type=Path)
    scoring.add_argument("--model", default=DEFAULT_MODEL, help="the judge's model")
    repeating = modes.add_parser(
        "repeat", parents=[common], help="re-score builds already scored under a label"
    )
    repeating.add_argument("set_dir", type=Path)
    repeating.add_argument("--of", required=True, help="the label to repeat; its model is used")
    pairing = modes.add_parser(
        "pairwise", parents=[common], help="judge two sets' builds of each prompt side by side"
    )
    pairing.add_argument("first_set", type=Path)
    pairing.add_argument("second_set", type=Path)
    pairing.add_argument("--model", default=DEFAULT_MODEL, help="the judge's model")
    return parser.parse_args(argv)


def _ids(only: str | None) -> list[str] | None:
    if not only:
        return None
    return [name.strip() for name in only.split(",") if name.strip()]


def main(argv: list[str]) -> int:
    arguments = parse_arguments(argv)
    config = JudgeConfig(
        label=arguments.label,
        model=getattr(arguments, "model", DEFAULT_MODEL),
        claude=arguments.claude,
        sealed_root=arguments.sealed_root.expanduser().resolve(),
        results_root=arguments.results_root.expanduser().resolve(),
        budget_usd=arguments.session_budget_usd,
        timeout_seconds=arguments.timeout_minutes * 60,
        force=arguments.force,
        stop_at_usd=arguments.stop_at_usd,
        allow_dirty=arguments.allow_dirty,
    )
    only = _ids(arguments.only)
    if arguments.mode == "pairwise":
        return pairwise(
            arguments.first_set.expanduser().resolve(),
            arguments.second_set.expanduser().resolve(),
            config,
            only=only,
        )
    if arguments.mode == "repeat":
        if not only:
            return usage("judge repeat needs --only: the ids to re-score")
        return score(
            arguments.set_dir.expanduser().resolve(), config, only=only, repeat_of=arguments.of
        )
    return score(arguments.set_dir.expanduser().resolve(), config, only=only)
