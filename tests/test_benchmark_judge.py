"""The model judge in `benchmarks/judge.py`, driven against a fake `claude`.

The seams are the runner's: the `claude` executable, a script written into `tmp_path`, and a
`tmp_path` sealed root. The text evidence is real: every result is built from `run_directory`, a
real `final.schem` from a fixture blueprint, so `gather` runs the real `query` and `lint`. The
PNGs are placeholder bytes, which the fake never decodes.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Any, Final, cast

import pytest

from benchmarks.judge import (
    EVALUATION_DOC,
    JUDGE_MARKER,
    PAIRWISE_SCHEMA,
    SCORE_SCHEMA,
    AnchorsMissing,
    AnswerInvalid,
    Evidence,
    JudgeConfig,
    NoEvidence,
    SealedRootRefused,
    extract_anchors,
    gather,
    message_line,
    pairwise,
    read_anchors,
    score,
    stage,
    validate_preference,
    validate_scores,
)
from benchmarks.manifest import Result, read_result
from benchmarks.run import main as runner_main
from benchmarks.seal import SEAL_FLAGS, SEAL_NAME

RunFactory = Callable[[str], Path]

ARM_NAME: Final = "arm-sentinel-zebra"
SET_NAME: Final = "2026-09-24-set-sentinel-okapi"
SENTINELS: Final = (
    "SENTINEL-JOB",
    "SENTINEL-VIEWS",
    "SENTINEL-BLUEPRINT",
    "SENTINEL-LINTJSON",
    "SENTINEL-NOTES",
    "SENTINEL-AUTHOR-BLUEPRINT",
    "SENTINEL-STYLE",
    "SENTINEL-PACKET",
    "SENTINEL-RUN-PROMPT",
)
FORBIDDEN: Final = (*SENTINELS, ARM_NAME, SET_NAME)
RENDER_NAMES: Final = ("iso_045.png", "top.png", "cut_y04.png")


class Results:
    """Stored results in the shape `benchmarks/run.py` writes, built from fixture runs."""

    def __init__(self, root: Path, run_directory: RunFactory) -> None:
        self.root = root
        self.run_directory = run_directory
        self.runs: dict[str, Path] = {}

    def fixture_run(self, fixture: str) -> Path:
        if fixture not in self.runs:
            self.runs[fixture] = self.run_directory(fixture)
        return self.runs[fixture]

    def add(
        self,
        set_dir: Path,
        index: int,
        prompt_id: str,
        prompt: str,
        *,
        fixture: str = "cottage",
        status: str = "delivered",
        renders: tuple[str, ...] = RENDER_NAMES,
        arm: str = ARM_NAME,
    ) -> Path:
        result = set_dir / prompt_id
        result.mkdir(parents=True)
        run_name = f"20260924-104501-{prompt_id}"
        delivered = status == "delivered"
        if delivered:
            run = result / "run"
            shutil.copytree(self.fixture_run(fixture), run)
            (run / "prompt.txt").write_text("SENTINEL-RUN-PROMPT", encoding="utf-8")
            (run / "packet_stats.txt").write_text("SENTINEL-PACKET", encoding="utf-8")
            iteration = run / "iter_01"
            (iteration / "renders").mkdir(parents=True)
            for name in renders:
                (iteration / "renders" / name).write_bytes(f"\x89PNG fake {name}".encode())
            (iteration / "renders" / "job.json").write_text(
                json.dumps({"source": "/home/x/SENTINEL-JOB/blueprint.py"}), encoding="utf-8"
            )
            (iteration / "views.json").write_text('{"x": "SENTINEL-VIEWS"}', encoding="utf-8")
            (iteration / "blueprint.py").write_text("# SENTINEL-BLUEPRINT\n", encoding="utf-8")
            (iteration / "lint.json").write_text('{"x": "SENTINEL-LINTJSON"}', encoding="utf-8")
        blueprints = result / "blueprints"
        blueprints.mkdir()
        (blueprints / f"{prompt_id}.notes.md").write_text("SENTINEL-NOTES", encoding="utf-8")
        (blueprints / f"{prompt_id}.py").write_text("# SENTINEL-AUTHOR-BLUEPRINT", encoding="utf-8")
        (result / "styles").mkdir()
        (result / "styles" / "rustic-medieval.md").write_text("SENTINEL-STYLE", encoding="utf-8")
        manifest = {
            "schema": 2,
            "set": set_dir.name,
            "index": index,
            "id": prompt_id,
            "prompt": prompt,
            "status": status,
            "arm": {"name": arm, "sha256": "f" * 64},
            "baumeister": {"commit": "0" * 40},
            "session": {"cost_usd": 1.0},
            "delivered": {"run": run_name} if delivered else None,
        }
        (result / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return result


@pytest.fixture
def results(tmp_path: Path, run_directory: RunFactory) -> Results:
    return Results(tmp_path, run_directory)


def read(result_dir: Path) -> Result:
    result = read_result(result_dir)
    assert result is not None
    return result


def test_the_real_anchors_stop_before_the_worked_examples() -> None:
    anchors = read_anchors()
    assert anchors.text.startswith("## The rubric\n")
    assert anchors.text.endswith("\n")
    for heading in ("### The scale", "### Anchors"):
        assert f"\n{heading}\n" in anchors.text
    for title in (
        "Massing and silhouette",
        "Depth and texture",
        "Palette",
        "Roof",
        "Openings",
        "Interior",
        "Fidelity to prompt",
        "Would a builder claim it",
    ):
        assert f"\n#### {title}\n" in anchors.text
    assert "Worked examples" not in anchors.text
    assert "P3 gate cottage" not in anchors.text
    assert "## Pairwise comparison" not in anchors.text
    assert anchors.source == "docs/09-evaluation.md"


@pytest.mark.parametrize("heading", ["### Anchors", "#### Roof", "#### Would a builder claim it"])
def test_a_missing_heading_is_named(heading: str) -> None:
    doc = EVALUATION_DOC.read_text(encoding="utf-8").replace(f"\n{heading}\n", "\nnothing\n")
    with pytest.raises(AnchorsMissing, match=heading):
        extract_anchors(doc)


def test_the_hash_follows_the_extract_and_not_the_worked_examples() -> None:
    doc = EVALUATION_DOC.read_text(encoding="utf-8")
    base = extract_anchors(doc).sha256
    inside = doc.replace("A box with a roof on it.", "A box with a roof on it!")
    assert inside != doc
    assert extract_anchors(inside).sha256 != base
    examples = doc.index("### Worked examples")
    outside = doc[:examples] + doc[examples:].replace("cottage", "cabin")
    assert outside != doc
    assert extract_anchors(outside).sha256 == base


def test_without_the_end_heading_the_extract_runs_to_the_next_section() -> None:
    doc = EVALUATION_DOC.read_text(encoding="utf-8").replace("### Worked examples", "### Others")
    anchors = extract_anchors(doc)
    assert "### Others" in anchors.text
    assert "## Pairwise comparison" not in anchors.text


def staged_tree(directory: Path) -> list[str]:
    return sorted(path.relative_to(directory).as_posix() for path in directory.rglob("*"))


def test_the_staged_directory_and_the_message_hold_only_the_allowlist(
    tmp_path: Path, results: Results
) -> None:
    result = results.add(tmp_path / "results" / SET_NAME, 1, "stone-cottage", "a stone cottage")
    evidence = gather(read(result))
    assert isinstance(evidence, Evidence)
    anchors = read_anchors()
    staged = stage(tmp_path / "sealed", anchors, "a stone cottage", [("", evidence)])

    assert staged.parent == tmp_path / "sealed" / "judge"
    assert len(staged.name) == 32
    assert staged_tree(staged) == sorted(
        [
            JUDGE_MARKER,
            "anchors.md",
            "lint.txt",
            "plan-level-1.txt",
            "plan-level-2.txt",
            "prompt.txt",
            "renders",
            *(f"renders/{name}" for name in RENDER_NAMES),
            "stats.txt",
        ]
    )
    line, record = message_line("Judge it.", anchors, "a stone cottage", [("", evidence)])
    for forbidden in FORBIDDEN:
        assert forbidden not in str(staged)
        assert forbidden not in line
        assert forbidden not in json.dumps(record)
        for path in staged.rglob("*"):
            if path.is_file():
                assert forbidden.encode() not in path.read_bytes(), (forbidden, path)
    for name in ("job.json", "views.json", "blueprint.py", "lint.json"):
        assert not list(staged.rglob(name))
    assert not list(staged.rglob("*.notes.md"))
    assert (staged / "anchors.md").read_text(encoding="utf-8") == anchors.text
    assert "level 1 of 2" in (staged / "plan-level-1.txt").read_text(encoding="utf-8")


def test_the_lint_evidence_has_no_shares(tmp_path: Path, results: Results) -> None:
    result = results.add(tmp_path / "results" / SET_NAME, 1, "stone-cottage", "a stone cottage")
    evidence = gather(read(result))
    assert isinstance(evidence, Evidence)
    lint = dict(evidence.texts)["lint.txt"]
    assert lint.startswith("lint: ")
    for line in lint.splitlines():
        assert not line.startswith(("raw:", "carve:"))


def test_the_message_is_one_stream_json_user_line_in_order(
    tmp_path: Path, results: Results
) -> None:
    result = results.add(tmp_path / "results" / SET_NAME, 1, "stone-cottage", "a stone cottage")
    evidence = gather(read(result))
    assert isinstance(evidence, Evidence)
    anchors = read_anchors()
    line, record = message_line("Judge it.", anchors, "a stone cottage", [("", evidence)])
    assert "\n" not in line
    message = json.loads(line)
    assert message["type"] == "user"
    blocks = message["message"]["content"]
    assert [block["type"] for block in blocks] == [
        *(["text"] * 7),
        *(["text", "image"] * len(RENDER_NAMES)),
    ]
    texts = [block["text"] for block in blocks if block["type"] == "text"]
    assert texts[0] == "Judge it."
    assert texts[1] == "## The prompt\n\na stone cottage"
    assert texts[2].startswith("## The rubric and its anchors\n\n## The rubric\n")
    assert texts[3].startswith("## query stats\n\n```text\ndimensions")
    assert texts[4].startswith("## query plan, level 1\n\n```text\nlevel 1 of 2")
    assert texts[5].startswith("## query plan, level 2\n\n```text\n")
    assert texts[6].startswith("## lint\n\n```text\nlint: ")
    assert texts[7:] == [f"View {name}" for name in sorted(RENDER_NAMES)]
    image = blocks[8]
    assert image["source"]["type"] == "base64"
    assert image["source"]["media_type"] == "image/png"
    images = [block for block in record if block["type"] == "image"]
    assert [image["file"] for image in images] == [f"renders/{n}" for n in sorted(RENDER_NAMES)]
    assert all(len(str(image["sha256"])) == 64 for image in images)
    assert "data" not in json.dumps(record)


def test_a_result_without_renders_is_no_evidence_naming_the_gitignore(
    tmp_path: Path, results: Results
) -> None:
    result = results.add(
        tmp_path / "results" / SET_NAME, 1, "stone-cottage", "a stone cottage", renders=()
    )
    found = gather(read(result))
    assert isinstance(found, NoEvidence)
    assert found.status == "no-evidence"
    assert "gitignore" in found.reason


def test_a_result_that_was_not_delivered_is_no_build(tmp_path: Path, results: Results) -> None:
    result = results.add(
        tmp_path / "results" / SET_NAME, 1, "stone-cottage", "a stone cottage", status="no-run"
    )
    found = gather(read(result))
    assert isinstance(found, NoEvidence)
    assert found.status == "no-build"


def test_stage_refuses_a_root_under_instructions_or_in_a_work_tree(
    tmp_path: Path, results: Results
) -> None:
    result = results.add(tmp_path / "results" / SET_NAME, 1, "stone-cottage", "a stone cottage")
    evidence = gather(read(result))
    assert isinstance(evidence, Evidence)
    anchors = read_anchors()
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    (home / ".claude" / "CLAUDE.md").write_text("# User\n", encoding="utf-8")
    with pytest.raises(SealedRootRefused, match=r"CLAUDE\.md"):
        stage(home / "sealed", anchors, "a stone cottage", [("", evidence)])
    repository = tmp_path / "repo"
    repository.mkdir()
    subprocess.run(["git", "init", "-q", str(repository)], check=True)
    with pytest.raises(SealedRootRefused, match="inside a git work tree"):
        stage(repository / "sealed", anchors, "a stone cottage", [("", evidence)])
    assert not (home / "sealed").exists()
    assert not (repository / "sealed").exists()


FAKE_JUDGE_SOURCE: Final = r"""
import json
import os
import sys
from pathlib import Path

if sys.argv[1:] == ["--version"]:
    print("9.9.9 (Fake Claude)")
    raise SystemExit(0)

line = sys.stdin.readline()
rest = sys.stdin.read()
blocks = json.loads(line)["message"]["content"]
counter = Path(os.environ["FAKE_JUDGE_COUNTER"])
number = int(counter.read_text()) if counter.exists() else 0
counter.write_text(str(number + 1))
modes = json.loads(os.environ.get("FAKE_JUDGE_MODES", "[]"))
mode = modes[number] if number < len(modes) else "good"
cwd = Path.cwd()
with open(os.environ["FAKE_JUDGE_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({
        "argv": sys.argv[1:],
        "cwd": str(cwd),
        "tree": sorted(p.relative_to(cwd).as_posix() for p in cwd.rglob("*")),
        "texts": [block["text"] for block in blocks if block["type"] == "text"],
        "images": sum(1 for block in blocks if block["type"] == "image"),
        "rest": rest,
        "mode": mode,
    }) + "\n")

init = {
    "type": "system", "subtype": "init", "cwd": str(cwd), "session_id": "s",
    "tools": ["StructuredOutput"], "mcp_servers": [], "model": "claude-opus-fake",
    "skills": ["debug", "simplify"], "agents": ["general-purpose"],
    "plugins": [{"name": "agents-md", "path": "builtin", "source": "agents-md@builtin"}],
}
if mode == "leak":
    init["mcp_servers"] = [{"name": "linear-server", "status": "connected"}]
if mode == "tools":
    init["tools"] = ["Read", "StructuredOutput"]
print(json.dumps(init))
if mode == "no-result":
    raise SystemExit(0)

KEYS = ["massing", "depth", "palette", "roof", "openings", "interior", "fidelity", "claim"]
pairwise = "preferred" in sys.argv[sys.argv.index("--json-schema") + 1]
answer = {key: {"score": 3, "reason": f"The {key} reads plainly in iso_045."} for key in KEYS}
if pairwise and mode in ("good", "prefer-A", "prefer-B"):
    answer = {"preferred": "B" if mode == "prefer-B" else "A", "reason": "Its roof is cleaner."}
elif pairwise and mode == "range":
    answer = {"preferred": "C", "reason": "Neither."}
elif mode == "range":
    answer["massing"]["score"] = 6
elif mode == "bool":
    answer["massing"]["score"] = True
elif mode == "keys":
    del answer["claim"]
elif mode == "extra-key":
    answer["extra"] = {"score": 3, "reason": "x"}
elif mode == "empty-reason":
    answer["massing"]["reason"] = ""
cost = float(os.environ.get("FAKE_JUDGE_COST", "0.4"))
result = {"type": "result", "subtype": "success", "is_error": False, "result": "",
          "total_cost_usd": cost, "modelUsage": {"claude-opus-fake": {"costUSD": cost}}}
if mode == "error":
    result.update(subtype="error_max_budget_usd", is_error=True)
elif mode != "no-answer":
    result["structured_output"] = answer
print(json.dumps(result))
"""

SET_A: Final = "2026-09-24-p4-baseline"


@dataclass
class Bench:
    root: Path
    claude: Path
    log: Path
    results: Results
    monkeypatch: pytest.MonkeyPatch

    @property
    def set_dir(self) -> Path:
        return self.root / "results" / SET_A

    def config(self, **overrides: object) -> JudgeConfig:
        fields: dict[str, object] = {
            "label": "test",
            "claude": str(self.claude),
            "sealed_root": self.root / "sealed",
            "results_root": self.root / "results",
            "allow_dirty": True,
            **overrides,
        }
        return JudgeConfig(**fields)  # type: ignore[arg-type]

    def modes(self, *modes: str) -> None:
        self.monkeypatch.setenv("FAKE_JUDGE_MODES", json.dumps(list(modes)))
        (self.root / "counter").unlink(missing_ok=True)

    def calls(self) -> list[dict[str, Any]]:
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def score(self, only: Sequence[str] | None = None, **overrides: object) -> int:
        return score(self.set_dir, self.config(**overrides), only=only)

    def label_dir(self, label: str = "test") -> Path:
        return self.root / "results" / SET_A / "judge" / label

    def judgement(self, prompt_id: str, label: str = "test") -> dict[str, Any]:
        path = self.label_dir(label) / prompt_id / "judgement.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def costs(self, label: str = "test") -> list[dict[str, Any]]:
        path = self.label_dir(label) / "costs.jsonl"
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


@pytest.fixture
def bench(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, results: Results) -> Bench:
    claude = tmp_path / "claude"
    claude.write_text(f"#!{sys.executable}\n{FAKE_JUDGE_SOURCE}", encoding="utf-8")
    claude.chmod(0o755)
    log = tmp_path / "claude.log"
    home = tmp_path / "home"
    (home / ".claude" / "skills" / "pm-task").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("FAKE_JUDGE_LOG", str(log))
    monkeypatch.setenv("FAKE_JUDGE_COUNTER", str(tmp_path / "counter"))
    monkeypatch.delenv("FAKE_JUDGE_MODES", raising=False)
    monkeypatch.delenv("FAKE_JUDGE_COST", raising=False)
    set_dir = tmp_path / "results" / SET_A
    for index, (prompt_id, text) in enumerate(
        [("alpha", "alpha hut"), ("beta", "beta barn"), ("gamma", "gamma mill")], start=1
    ):
        results.add(set_dir, index, prompt_id, text)
    return Bench(tmp_path, claude, log, results, monkeypatch)


def test_a_good_answer_is_scored_and_recorded_whole(bench: Bench, git_checkout: Path) -> None:
    assert bench.score(["alpha"], checkout=git_checkout) == 0
    record = bench.judgement("alpha")
    assert record["schema"] == 1
    assert record["kind"] == "score"
    assert (record["label"], record["repeat_of"]) == ("test", None)
    assert (record["set"], record["id"], record["prompt"]) == (SET_A, "alpha", "alpha hut")
    assert record["status"] == "scored"
    assert record["error"] is None
    assert list(record["scores"]) == [
        "massing",
        "depth",
        "palette",
        "roof",
        "openings",
        "interior",
        "fidelity",
        "claim",
    ]
    assert all(line["score"] == 3 for line in record["scores"].values())
    anchors = read_anchors()
    assert record["anchors"] == {
        "source": "docs/09-evaluation.md",
        "sha256": anchors.sha256,
        "end": "### Worked examples",
    }
    judge = record["judge"]
    assert judge["model"] == "opus"
    assert judge["models_used"] == ["claude-opus-fake"]
    assert judge["claude_version"] == "9.9.9 (Fake Claude)"
    assert judge["seal"] == {"name": SEAL_NAME, "flags": list(SEAL_FLAGS)}
    assert judge["own_flags"] == [
        "--tools",
        "",
        "--permission-mode",
        "dontAsk",
        "--no-session-persistence",
    ]
    assert judge["budget_usd"] == 3.0
    assert judge["instructions"]["file"] == "benchmarks/judge-score.md"
    assert len(judge["instructions"]["sha256"]) == 64
    assert len(judge["schema_sha256"]) == 64
    assert (
        judge["commit"]
        == subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            cwd=git_checkout,
        ).stdout.strip()
    )
    assert record["cost_usd"] == 0.4
    assert record["build"]["run"] == "20260924-104501-alpha"
    assert record["staged_dir"] is None
    files = [item["file"] for item in record["evidence"]]
    assert files[:3] == ["prompt.txt", "anchors.md", "stats.txt"]
    assert [file for file in files if file.startswith("renders/")] == [
        f"renders/{name}" for name in sorted(RENDER_NAMES)
    ]
    (attempt,) = record["attempts"]
    assert attempt["failure"] is None
    assert attempt["inventory"]["tools"] == ["StructuredOutput"]
    assert [check["name"] for check in attempt["seal_checks"]] == [
        "skills",
        "plugins",
        "mcp",
        "memory",
        "tools",
    ]
    (line,) = bench.costs()
    assert (line["id"], line["kind"], line["attempt"], line["cost_usd"]) == (
        "alpha",
        "score",
        1,
        0.4,
    )
    out = bench.label_dir() / "alpha"
    assert sorted(path.name for path in out.iterdir()) == [
        "attempt-1.err",
        "attempt-1.jsonl",
        "judgement.json",
        "message.json",
    ]
    message = json.loads((out / "message.json").read_text(encoding="utf-8"))
    assert [block["type"] for block in message].count("image") == len(RENDER_NAMES)
    summary = (bench.label_dir() / "summary.md").read_text(encoding="utf-8")
    assert "| alpha | scored | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | $0.40 |" in summary
    assert not list((bench.root / "sealed" / "judge").iterdir())


def test_the_session_is_sealed_and_narrowed(bench: Bench) -> None:
    assert bench.score(["alpha"]) == 0
    (call,) = bench.calls()
    argv = call["argv"]
    record = bench.judgement("alpha")
    assert argv[:2] == ["-p", "--model"]
    assert argv[argv.index("--model") + 1] == "opus"
    assert argv[argv.index("--input-format") + 1] == "stream-json"
    assert argv[argv.index("--output-format") + 1] == "stream-json"
    assert "--verbose" in argv
    assert argv[argv.index("--session-id") + 1] == record["attempts"][0]["session_id"]
    assert json.loads(argv[argv.index("--json-schema") + 1]) == SCORE_SCHEMA
    assert argv[argv.index("--max-budget-usd") + 1] == "3"
    assert argv[argv.index("--tools") + 1] == ""
    assert argv[argv.index("--permission-mode") + 1] == "dontAsk"
    assert "--no-session-persistence" in argv
    assert argv[-len(SEAL_FLAGS) :] == list(SEAL_FLAGS)
    assert "bypassPermissions" not in argv
    assert re.fullmatch(
        rf"{re.escape(str(bench.root / 'sealed' / 'judge'))}/[0-9a-f]{{32}}", call["cwd"]
    )
    assert call["rest"] == ""
    assert call["images"] == len(RENDER_NAMES)
    for forbidden in FORBIDDEN:
        assert forbidden not in json.dumps(call)


@pytest.mark.parametrize(
    ("mode", "failure"),
    [
        ("range", "invalid"),
        ("bool", "invalid"),
        ("keys", "invalid"),
        ("extra-key", "invalid"),
        ("empty-reason", "invalid"),
        ("no-answer", "no-answer"),
        ("error", "error"),
        ("no-result", "unreadable"),
    ],
)
def test_a_malformed_answer_is_retried_once(bench: Bench, mode: str, failure: str) -> None:
    bench.modes(mode, "good")
    assert bench.score(["alpha"]) == 0
    record = bench.judgement("alpha")
    assert record["status"] == "scored"
    first, second = record["attempts"]
    assert (first["failure"], second["failure"]) == (failure, None)
    assert first["session_id"] != second["session_id"]
    assert len(bench.costs()) == 2
    assert (bench.label_dir() / "alpha" / "attempt-2.jsonl").is_file()


def test_two_bad_answers_are_failed_and_the_directory_is_kept(bench: Bench) -> None:
    bench.modes("range", "range")
    assert bench.score(["alpha"]) == 1
    record = bench.judgement("alpha")
    assert record["status"] == "failed"
    assert record["scores"] is None
    assert [attempt["failure"] for attempt in record["attempts"]] == ["invalid", "invalid"]
    assert record["error"].count("massing.score is 6") == 2
    staged = Path(record["staged_dir"])
    assert staged.is_dir()
    assert (staged / JUDGE_MARKER).is_file()


def test_two_errors_name_the_subtype(bench: Bench) -> None:
    bench.modes("error", "error")
    assert bench.score(["alpha"]) == 1
    record = bench.judgement("alpha")
    assert record["status"] == "failed"
    assert "error_max_budget_usd" in record["error"]


@pytest.mark.parametrize(("mode", "check"), [("leak", "mcp"), ("tools", "tools")])
def test_a_seal_breach_stops_the_run(bench: Bench, mode: str, check: str) -> None:
    bench.modes(mode)
    assert bench.score() == 1
    record = bench.judgement("alpha")
    assert record["status"] == "failed"
    (attempt,) = record["attempts"]
    assert attempt["failure"] == "seal"
    failed = [item["name"] for item in attempt["seal_checks"] if not item["passed"]]
    assert failed == [check]
    assert len(bench.calls()) == 1
    assert not (bench.label_dir() / "beta").exists()


@pytest.mark.parametrize(
    "answer",
    [
        None,
        [],
        {},
        {"massing": {"score": 3, "reason": "x"}},
    ],
)
def test_validate_scores_refuses_a_wrong_shape(answer: object) -> None:
    with pytest.raises(AnswerInvalid):
        validate_scores(answer)


def good_scores() -> dict[str, dict[str, object]]:
    scores: dict[str, dict[str, object]] = {
        key: {"score": 4, "reason": f"{key} in iso_045."}
        for key in ("massing", "depth", "palette", "roof", "openings", "interior", "fidelity")
    }
    scores["claim"] = {"score": 3, "reason": "Plain."}
    return scores


MISSING: Final = object()


@pytest.mark.parametrize(
    ("line", "key", "value", "named"),
    [
        ("roof", "score", 6, "roof.score"),
        ("roof", "score", 0, "roof.score"),
        ("roof", "score", True, "roof.score"),
        ("roof", "score", 3.0, "roof.score"),
        ("roof", "score", "3", "roof.score"),
        ("roof", "reason", "", "roof.reason"),
        ("roof", "reason", "   ", "roof.reason"),
        ("roof", "reason", "x" * 501, "roof.reason"),
        ("roof", "reason", "one\ntwo", "roof.reason"),
        ("roof", "reason", MISSING, "roof.reason"),
        ("roof", "note", "x", "roof.note"),
        ("claim", None, MISSING, "claim is missing"),
        ("extra", None, {"score": 1, "reason": "x"}, "extra"),
    ],
)
def test_validate_scores_names_the_bad_field(
    line: str, key: str | None, value: object, named: str
) -> None:
    answer: dict[str, object] = {name: dict(body) for name, body in good_scores().items()}
    if key is None:
        if value is MISSING:
            del answer[line]
        else:
            answer[line] = value
    else:
        body = cast(dict[str, object], answer[line])
        if value is MISSING:
            del body[key]
        else:
            body[key] = value
    with pytest.raises(AnswerInvalid, match=re.escape(named)):
        validate_scores(answer)


def test_validate_scores_returns_a_good_answer_unchanged() -> None:
    assert validate_scores(good_scores()) == good_scores()


def test_validate_preference() -> None:
    assert validate_preference({"preferred": "B", "reason": "Roof."}) == {
        "preferred": "B",
        "reason": "Roof.",
    }
    for bad in (
        {"preferred": "C", "reason": "x"},
        {"preferred": "A"},
        {"preferred": "A", "reason": ""},
    ):
        with pytest.raises(AnswerInvalid):
            validate_preference(bad)


def test_rerun_skips_scored_rejudges_failed_and_force_rejudges_all(bench: Bench) -> None:
    bench.modes("good", "range", "range")
    assert bench.score(["alpha", "beta"]) == 1
    assert bench.judgement("beta")["status"] == "failed"
    bench.modes()
    assert bench.score(["alpha", "beta"]) == 0
    assert len(bench.calls()) == 4
    assert bench.judgement("beta")["status"] == "scored"
    assert bench.score(["alpha", "beta"], force=True) == 0
    assert len(bench.calls()) == 6
    assert [line["id"] for line in bench.costs()] == [
        "alpha",
        "beta",
        "beta",
        "beta",
        "alpha",
        "beta",
    ]


def test_stop_at_usd_stops_before_the_next_session(bench: Bench) -> None:
    assert bench.score(stop_at_usd=0.1) == 0
    assert len(bench.calls()) == 1
    assert bench.judgement("alpha")["status"] == "scored"
    assert not (bench.label_dir() / "beta").exists()


def test_a_label_holding_another_judge_is_refused_before_any_session(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    assert bench.score(["alpha"]) == 0
    path = bench.label_dir() / "alpha" / "judgement.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    record["anchors"]["sha256"] = "0" * 64
    path.write_text(json.dumps(record), encoding="utf-8")
    assert bench.score(["beta"]) == 2
    assert "anchors" in capsys.readouterr().err
    assert len(bench.calls()) == 1
    assert bench.score(["beta"], model="fable") == 2


def test_repeat_writes_numbered_labels_naming_the_original(bench: Bench) -> None:
    assert bench.score(["alpha", "beta"]) == 0
    config = bench.config(label=None)
    assert score(bench.set_dir, config, only=["alpha"], repeat_of="test") == 0
    first = bench.judgement("alpha", "test-repeat-1")
    assert (first["status"], first["repeat_of"], first["label"]) == (
        "scored",
        "test",
        "test-repeat-1",
    )
    assert first["evidence"] == bench.judgement("alpha")["evidence"]
    assert score(bench.set_dir, config, only=["alpha", "beta"], repeat_of="test") == 0
    assert bench.judgement("beta", "test-repeat-2")["repeat_of"] == "test"
    summary = (bench.label_dir("test-repeat-2") / "summary.md").read_text(encoding="utf-8")
    assert "- Repeat of: `test`" in summary


def test_repeat_refuses_an_id_not_scored_under_the_label(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    bench.modes("good", "range", "range")
    assert bench.score(["alpha", "beta"]) == 1
    config = bench.config(label=None)
    assert score(bench.set_dir, config, only=["beta"], repeat_of="test") == 2
    assert "not scored" in capsys.readouterr().err
    assert score(bench.set_dir, config, only=["gamma"], repeat_of="test") == 2
    assert score(bench.set_dir, config, only=["alpha"], repeat_of="nope") == 2
    assert len(bench.calls()) == 3


def test_repeat_refuses_changed_evidence_or_anchors(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    assert bench.score(["alpha"]) == 0
    png = bench.set_dir / "alpha" / "run" / "iter_01" / "renders" / "top.png"
    original = png.read_bytes()
    png.write_bytes(b"\x89PNG changed")
    config = bench.config(label=None)
    assert score(bench.set_dir, config, only=["alpha"], repeat_of="test") == 2
    assert "renders/top.png" in capsys.readouterr().err
    png.write_bytes(original)
    doc = bench.root / "09-evaluation.md"
    doc.write_text(
        EVALUATION_DOC.read_text(encoding="utf-8").replace("A box with a roof", "A box, roofed"),
        encoding="utf-8",
    )
    assert (
        score(bench.set_dir, replace(config, evaluation_doc=doc), only=["alpha"], repeat_of="test")
        == 2
    )
    assert "anchors" in capsys.readouterr().err
    assert score(bench.set_dir, config, only=["alpha"], repeat_of="test") == 0
    assert len(bench.calls()) == 2


def run_main(bench: Bench, *argv: str) -> int:
    return runner_main(
        [
            "judge",
            *argv,
            "--claude",
            str(bench.claude),
            "--sealed-root",
            str(bench.root / "sealed"),
            "--results-root",
            str(bench.root / "results"),
            "--allow-dirty",
        ]
    )


def test_main_through_the_runner_scores_end_to_end(bench: Bench) -> None:
    assert run_main(bench, "score", str(bench.set_dir), "--only", "beta", "--label", "cli") == 0
    assert bench.judgement("beta", "cli")["status"] == "scored"
    assert run_main(bench, "repeat", str(bench.set_dir), "--of", "cli", "--only", "beta") == 0
    assert bench.judgement("beta", "cli-repeat-1")["repeat_of"] == "cli"


def test_the_owner_label_is_refused_before_any_session(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_main(bench, "score", str(bench.set_dir), "--label", "owner") == 2
    assert "owner" in capsys.readouterr().err
    assert bench.calls() == []
    assert not (bench.label_dir("owner")).exists()


def test_main_defaults_the_label_to_today_and_the_model(bench: Bench) -> None:
    assert run_main(bench, "score", str(bench.set_dir), "--only", "alpha") == 0
    label = f"{date.today().isoformat()}-opus"
    assert bench.judgement("alpha", label)["label"] == label


def test_main_with_an_unknown_id_is_a_usage_error_naming_the_known(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_main(bench, "score", str(bench.set_dir), "--only", "nope") == 2
    error = capsys.readouterr().err
    assert "nope" in error
    assert "alpha, beta, gamma" in error
    assert bench.calls() == []
    assert not (bench.root / "results" / SET_A / "judge").exists()


def test_repeat_needs_only_and_refuses_a_model(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_main(bench, "repeat", str(bench.set_dir), "--of", "x") == 2
    with pytest.raises(SystemExit) as exited:
        run_main(bench, "repeat", str(bench.set_dir), "--of", "x", "--only", "a", "--model", "y")
    assert exited.value.code == 2


def test_a_dirty_checkout_is_refused_unless_allowed(git_checkout: Path, bench: Bench) -> None:
    (git_checkout / "stray.txt").write_text("x", encoding="utf-8")
    assert bench.score(["alpha"], checkout=git_checkout, allow_dirty=False) == 2
    assert bench.calls() == []
    assert bench.score(["alpha"], checkout=git_checkout, allow_dirty=True) == 0


SET_B: Final = "2026-10-01-p4-skill"
ARM_B: Final = "arm-sentinel-yak"


@pytest.fixture
def pair(bench: Bench) -> Path:
    set_b = bench.root / "results" / SET_B
    bench.results.add(set_b, 1, "alpha", "alpha hut", fixture="hut", arm=ARM_B)
    bench.results.add(set_b, 2, "beta", "beta barn", fixture="hut", arm=ARM_B)
    return set_b


def judge_pair(bench: Bench, set_b: Path, only: Sequence[str] | None = ("alpha",)) -> int:
    return pairwise(bench.set_dir, set_b, bench.config(), only=only)


def pair_record(bench: Bench, prompt_id: str = "alpha") -> dict[str, Any]:
    path = bench.root / "results" / "pairwise" / f"{SET_A}--{SET_B}" / "test" / prompt_id
    return json.loads((path / "judgement.json").read_text(encoding="utf-8"))


def stats_of(result_dir: Path) -> str:
    evidence = gather(read(result_dir))
    assert isinstance(evidence, Evidence)
    return dict(evidence.texts)["stats.txt"]


def test_both_orders_run_with_the_builds_swapped(bench: Bench, pair: Path) -> None:
    assert judge_pair(bench, pair) == 0
    first, second = bench.calls()
    cottage = stats_of(bench.set_dir / "alpha")
    hut = stats_of(pair / "alpha")
    assert cottage != hut
    for call, (a, b) in ((first, (cottage, hut)), (second, (hut, cottage))):
        texts = call["texts"]
        at_a, at_b = texts.index("# Build A"), texts.index("# Build B")
        assert texts[at_a + 1] == f"## query stats\n\n```text\n{a}\n```"
        assert texts[at_b + 1] == f"## query stats\n\n```text\n{b}\n```"
        assert call["images"] == 2 * len(RENDER_NAMES)
        assert "A/renders/top.png" in call["tree"]
        assert "B/stats.txt" in call["tree"]
        assert json.loads(call["argv"][call["argv"].index("--json-schema") + 1]) == (
            PAIRWISE_SCHEMA
        )
        assert texts[0].startswith("# Choosing between two builds")
    record = pair_record(bench)
    assert record["kind"] == "pairwise"
    assert record["sets"] == {"first": SET_A, "second": SET_B}
    assert [(order["a"], order["b"]) for order in record["orders"]] == [
        ("first", "second"),
        ("second", "first"),
    ]
    assert record["judge"]["instructions"]["file"] == "benchmarks/judge-pairwise.md"
    files = [item["file"] for item in record["evidence"]]
    assert "first/stats.txt" in files
    assert "second/renders/top.png" in files


@pytest.mark.parametrize(
    ("modes", "winner"),
    [
        (("prefer-A", "prefer-B"), "first"),
        (("prefer-B", "prefer-A"), "second"),
        (("prefer-A", "prefer-A"), "tie"),
        (("prefer-B", "prefer-B"), "tie"),
    ],
)
def test_the_winner_needs_both_orders_and_a_split_is_a_tie(
    bench: Bench, pair: Path, modes: tuple[str, str], winner: str
) -> None:
    bench.modes(*modes)
    assert judge_pair(bench, pair) == 0
    record = pair_record(bench)
    assert record["status"] == "judged"
    assert record["winner"] == winner
    assert [order["preferred"] for order in record["orders"]] == [m[-1] for m in modes]
    costs = [
        json.loads(line)
        for line in (
            bench.root / "results" / "pairwise" / f"{SET_A}--{SET_B}" / "test" / "costs.jsonl"
        )
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert [line["order"] for line in costs] == [1, 2]
    assert not list((bench.root / "sealed" / "judge").iterdir())


def test_an_order_that_fails_twice_is_failed_not_a_tie(bench: Bench, pair: Path) -> None:
    bench.modes("range", "range", "prefer-A")
    assert judge_pair(bench, pair) == 1
    record = pair_record(bench)
    assert record["status"] == "failed"
    assert record["winner"] is None
    first, second = record["orders"]
    assert first["status"] == "failed"
    assert [attempt["failure"] for attempt in first["attempts"]] == ["invalid", "invalid"]
    assert second["status"] == "judged"
    assert "order 1" in record["error"]
    (kept,) = record["staged_dirs"]
    assert Path(kept).is_dir()


def test_no_pairwise_staging_or_message_names_a_set_or_an_arm(bench: Bench, pair: Path) -> None:
    bench.modes("range", "range", "range", "range")
    assert judge_pair(bench, pair) == 1
    forbidden = (*SENTINELS, ARM_NAME, ARM_B, SET_A, SET_B)
    record = pair_record(bench)
    out = bench.root / "results" / "pairwise" / f"{SET_A}--{SET_B}" / "test" / "alpha"
    messages = [(out / f"message-{n}.json").read_text(encoding="utf-8") for n in (1, 2)]
    staged = [Path(path) for path in record["staged_dirs"]]
    assert len(staged) == 2
    for word in forbidden:
        for call in bench.calls():
            assert word not in json.dumps(call)
        for message in messages:
            assert word not in message
        for directory in staged:
            assert word not in str(directory)
            for path in directory.rglob("*"):
                if path.is_file():
                    assert word.encode() not in path.read_bytes(), (word, path)


def test_mismatched_prompts_are_refused_before_any_session(
    bench: Bench, pair: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = pair / "beta" / "manifest.json"
    record = json.loads(manifest.read_text(encoding="utf-8"))
    record["prompt"] = "beta byre"
    manifest.write_text(json.dumps(record), encoding="utf-8")
    assert judge_pair(bench, pair, only=None) == 2
    assert "beta" in capsys.readouterr().err
    assert bench.calls() == []


def test_an_id_missing_from_one_set_is_no_build(bench: Bench, pair: Path) -> None:
    assert judge_pair(bench, pair, only=("gamma",)) == 0
    record = pair_record(bench, "gamma")
    assert record["status"] == "no-build"
    assert "second set" in record["error"]
    assert bench.calls() == []


def test_pairwise_through_the_runner(bench: Bench, pair: Path) -> None:
    code = run_main(
        bench, "pairwise", str(bench.set_dir), str(pair), "--only", "beta", "--label", "test"
    )
    assert code == 0
    assert pair_record(bench, "beta")["winner"] == "tie"
