"""The benchmark loop in `benchmarks/run.py`, driven end to end against fakes.

The two seams are the provisioner and the `claude` executable. The fake `claude` is a script
written into `tmp_path` that writes blueprints, notes and run directories in the shapes the engine
and the skill actually leave, and prints the JSON object `claude -p --output-format json` prints.
Everything between the seams is the real loop, for both arms. One render-lane test per arm
provisions a real sealed directory.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, TextIO, cast

import pytest

import benchmarks.run as runner
from benchmarks.arms import Arm, Protocol, load_arm
from benchmarks.manifest import read_set
from benchmarks.run import (
    CHECKOUT,
    MANIFEST_NAME,
    MARKER,
    PROMPTS_FILE,
    WORK_NAME,
    Config,
    Prompt,
    PromptsInvalid,
    ProvisionFailed,
    guard,
    load_prompts,
    main,
    prepare_work,
    provision,
    ref_refusal,
    run_set,
    sealed_env,
)
from benchmarks.seal import SEAL_FLAGS, SEAL_NAME

EVALUATION_DOC: Final = Path(__file__).resolve().parents[1] / "docs" / "09-evaluation.md"
BENCHMARK_SECTION: Final = re.compile(r"(?ms)^## The benchmark set\n(.*?)(?=^## )")
BULLET: Final = re.compile(r"(?m)^- (.+)$")


def documented_prompts() -> list[str]:
    section = BENCHMARK_SECTION.search(EVALUATION_DOC.read_text(encoding="utf-8"))
    assert section is not None, "09-evaluation.md has no '## The benchmark set' section"
    return BULLET.findall(section.group(1))


def test_prompts_equal_the_documented_set_in_order() -> None:
    prompts = load_prompts()
    assert [prompt.text for prompt in prompts] == documented_prompts()
    assert len(prompts) == 10
    assert prompts[0].text == "a stone cottage with a mossy roof"
    assert [prompt.index for prompt in prompts] == list(range(1, 11))


def test_prompts_ids_are_unique_slugs() -> None:
    ids = [prompt.id for prompt in load_prompts()]
    assert len(set(ids)) == len(ids)
    assert all(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", prompt_id) for prompt_id in ids)
    assert ids[0] == "stone-cottage"


def test_prompts_file_says_it_is_frozen() -> None:
    header = PROMPTS_FILE.read_text(encoding="utf-8").split("\n- ", 1)[0]
    assert "never edited" in header
    assert "appended" in header


@pytest.mark.parametrize(
    ("body", "names"),
    [
        ("- id: one\n  prompt: a hut\n- id: two\n", "entry 2"),
        ("- id: one\n  prompt: a hut\n- id: one\n  prompt: a barn\n", "duplicate id one"),
        ("- id: One\n  prompt: a hut\n", "entry 1"),
        ("- id: one\n  prompt: ''\n", "entry 1"),
        ("- id: one\n  prompt: a hut\n  style: x\n", "entry 1"),
        ("id: one\n", "a list"),
    ],
)
def test_prompts_malformed_file_is_refused_naming_the_entry(
    tmp_path: Path, body: str, names: str
) -> None:
    path = tmp_path / "prompts.yaml"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(PromptsInvalid, match=names):
        load_prompts(path)


FAKE_CLAUDE_SOURCE: Final = r"""
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

if sys.argv[1:] == ["--version"]:
    print("9.9.9 (Fake Claude)")
    raise SystemExit(0)

prompt = sys.argv[sys.argv.index("-p") + 1]
modes = json.loads(os.environ.get("FAKE_CLAUDE_MODES", "{}"))
mode = next((value for key, value in modes.items() if key in prompt), "deliver")
cost = float(os.environ.get("FAKE_CLAUDE_COST", "1.25"))
with open(os.environ["FAKE_CLAUDE_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({
        "argv": sys.argv[1:],
        "cwd": os.getcwd(),
        "path": os.environ.get("PATH"),
        "virtual_env": os.environ.get("VIRTUAL_ENV"),
        "renderer": os.environ.get("BAUMEISTER_RENDERER"),
        "mode": mode,
    }) + "\n")

if "stream-json" in sys.argv:
    sources = sys.argv.index("--setting-sources") if "--setting-sources" in sys.argv else None
    sealed = sources is not None and sys.argv[sources + 1] == "project"
    skills_dir, agents_dir = Path(".claude/skills"), Path(".claude/agents")
    project_skills = sorted(p.name for p in skills_dir.iterdir()) if skills_dir.is_dir() else []
    project_agents = sorted(p.stem for p in agents_dir.glob("*.md"))
    init = {
        "type": "system", "subtype": "init", "cwd": os.getcwd(), "session_id": "probe",
        "tools": ["Bash", "Read"], "mcp_servers": [], "model": "haiku",
        "skills": ["debug", "simplify", *project_skills],
        "agents": ["general-purpose", "Explore", *project_agents],
        "plugins": [{"name": "agents-md", "path": "builtin", "source": "agents-md@builtin"}],
    }
    reply = "NONE"
    if not sealed:
        init["skills"] = [*init["skills"], "pm-task", "anthropic-skills:pdf"]
        init["mcp_servers"] = [{"name": "claude.ai Gmail", "status": "connected"}]
        init["memory_paths"] = {"auto": f"{os.environ['HOME']}/.claude/projects/x/memory"}
        reply = f"{os.environ['HOME']}/.claude/CLAUDE.md"
    elif os.environ.get("FAKE_CLAUDE_LEAK"):
        init["mcp_servers"] = [{"name": "linear-server", "status": "connected"}]
    print(json.dumps(init))
    print(json.dumps({"type": "assistant", "message": {"content": []}}))
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False,
                      "result": reply, "total_cost_usd": 0.01}))
    raise SystemExit(0)

slug = prompt.removeprefix("Build ").split()[0]
first, second = f"20260924-101502-{slug}", f"20260924-104501-{slug}"
CHECKS = ["floating_blocks", "floor_gaps", "unsupported_doors", "unreachable_levels",
          "unlit_rooms", "sealed_rooms", "off_palette_blocks", "roof_coverage", "flat_walls"]


def lint(findings):
    checks = {name: {"count": 0, "unit": "cells", "first": []} for name in CHECKS}
    checks["flat_walls"] = {"count": findings, "unit": "faces", "first": []}
    return {"schema": 1, "clean": 9 if findings == 0 else 8, "findings": findings,
            "checks": checks,
            "raw": {"cells": 1000, "raw": 12, "stray": 0, "share": 0.012, "ceiling": 0.05,
                    "over": False, "by_block": [], "first": []},
            "carve": {"cells": 1000, "carved": 3, "cut": 1, "share": 0.003, "by_verb": [],
                      "first": []}}


def make_run(name, findings):
    run = Path("runs") / name
    (run / "iter_01" / "renders").mkdir(parents=True)
    (run / "manifest.json").write_text(json.dumps({
        "schema": 1, "baumeister_version": "0.1.0", "created_at": "2026-09-24T10:15:02-05:00",
        "prompt": f"blueprints/{slug}.py", "style": None, "seed": 1, "api_version": 1,
        "drop": "26.2", "data_version": 4903, "harness": "claude-code", "parent": None,
        "iterations": [{"index": 1, "directory": "iter_01"}]}))
    (run / "prompt.txt").write_text(f"blueprints/{slug}.py")
    (run / "events.jsonl").write_text("")
    (run / "final.schem").write_bytes(b"schem")
    (run / "iter_01" / "blueprint.py").write_text("def build(b): pass\n")
    (run / "iter_01" / "lint.json").write_text(json.dumps(lint(findings)))
    (run / "iter_01" / "renders" / "iso_045.png").write_bytes(b"png")


def reply(result, *, is_error=False, subtype="success"):
    print(json.dumps({
        "type": "result", "subtype": subtype, "is_error": is_error, "num_turns": 42,
        "total_cost_usd": cost, "duration_ms": 61000, "session_id": "ignored",
        "result": result, "modelUsage": {"claude-opus-fake": {"costUSD": cost}},
        "subagent_stats": {}, "permission_denials": []}))


if mode == "fail":
    print("not json at all")
    print("boom", file=sys.stderr)
    raise SystemExit(1)
if mode in ("sleep", "interrupt"):
    child = subprocess.Popen(["sleep", "60"])
    Path(os.environ["FAKE_CLAUDE_CHILD"]).write_text(str(child.pid))
    if mode == "interrupt":
        os.kill(os.getppid(), signal.SIGINT)
    time.sleep(60)
    raise SystemExit(0)

Path("blueprints").mkdir(exist_ok=True)
Path(f"blueprints/{slug}.py").write_text("def build(b): pass\n")
if mode == "no-run":
    reply("I could not build it.")
    raise SystemExit(0)
make_run(first, 7)
make_run(second, 0)
delivered = second if mode != "notes-first" else first
notes = (f"# {slug}\n\n## Delivered\n\n`runs/{delivered}/final.schem`, lint clean.\n\n"
         f"## Next\n\nruns/{first}\n")
if mode == "latest":
    notes = f"# {slug}\n\nNo delivered section.\n"
Path(f"blueprints/{slug}.notes.md").write_text(notes)
if mode == "deliver":
    reply(f"Done. The cottage is built.\nruns/{second}/final.schem")
elif mode == "missing":
    reply("Done.\nruns/20990101-000000-gone/final.schem")
else:
    reply("Done, see the notes.")
"""

ALPHA: Final = Prompt(index=1, id="alpha", text="alpha hut")
BETA: Final = Prompt(index=2, id="beta", text="beta barn")
GAMMA: Final = Prompt(index=3, id="gamma", text="gamma mill")
UUID: Final = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


@dataclass
class Bench:
    root: Path
    claude: Path
    log: Path
    child: Path
    monkeypatch: pytest.MonkeyPatch
    provisioned: list[Path]

    def config(self, **overrides: object) -> Config:
        wheel = self.root / "baumeister-0.1.0-py3-none-any.whl"
        wheel.write_bytes(b"wheel")
        fields: dict[str, object] = {
            "label": "test",
            "date": "2026-09-24",
            "wheel": wheel,
            "renderer": self.root / "renderer",
            "sealed_root": self.root / "sealed",
            "results_root": self.root / "results",
            "arm": load_arm("p4-skill"),
            "claude": str(self.claude),
            **overrides,
        }
        return Config(**fields)  # type: ignore[arg-type]

    def modes(self, modes: dict[str, str]) -> None:
        self.monkeypatch.setenv("FAKE_CLAUDE_MODES", json.dumps(modes))

    def calls(self) -> list[dict[str, object]]:
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def provisioner(self, sealed: Path, config: Config, log: TextIO) -> dict[str, str]:
        if sealed.exists():
            shutil.rmtree(sealed)
        work = sealed / WORK_NAME
        work.mkdir(parents=True)
        (sealed / MARKER).touch()
        if config.arm.protocol is Protocol.SKILL:
            (work / ".claude" / "skills" / "baumeister").mkdir(parents=True)
            (work / ".claude" / "agents").mkdir()
            (work / ".claude" / "agents" / "baumeister-critic.md").touch()
        else:
            (work / "reference.md").touch()
            for name, text in config.arm.files.items():
                (work / name).write_text(text, encoding="utf-8")
        log.write("fake provision\nready to build\n")
        self.provisioned.append(sealed)
        return sealed_env(os.environ, sealed, config.checkout)

    def run(self, prompts: tuple[Prompt, ...], **overrides: object) -> int:
        return run_set(prompts, self.config(**overrides), self.provisioner)

    def manifest(self, prompt: Prompt, label: str = "test") -> dict[str, Any]:
        path = self.root / "results" / f"2026-09-24-{label}" / prompt.id / MANIFEST_NAME
        return json.loads(path.read_text(encoding="utf-8"))

    def result(self, prompt: Prompt) -> Path:
        return self.root / "results" / "2026-09-24-test" / prompt.id

    def set_file(self, name: str) -> Path:
        return self.root / "results" / "2026-09-24-test" / name


@pytest.fixture
def bench(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Bench:
    claude = tmp_path / "claude"
    claude.write_text(f"#!{sys.executable}\n{FAKE_CLAUDE_SOURCE}", encoding="utf-8")
    claude.chmod(0o755)
    log = tmp_path / "claude.log"
    child = tmp_path / "child.pid"
    monkeypatch.setenv("FAKE_CLAUDE_LOG", str(log))
    monkeypatch.setenv("FAKE_CLAUDE_CHILD", str(child))
    monkeypatch.delenv("FAKE_CLAUDE_MODES", raising=False)
    monkeypatch.delenv("FAKE_CLAUDE_COST", raising=False)
    monkeypatch.delenv("FAKE_CLAUDE_LEAK", raising=False)
    return Bench(tmp_path, claude, log, child, monkeypatch, [])


def process_gone(pid: int) -> bool:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        try:
            state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
        except (FileNotFoundError, ProcessLookupError):
            return True
        if state == "Z":
            return True
        time.sleep(0.05)
    return False


def test_delivering_session_is_collected_whole(bench: Bench) -> None:
    assert bench.run((ALPHA,)) == 0
    result = bench.result(ALPHA)
    for name in ("manifest.json", "session.json", "session.err", "provision.log"):
        assert (result / name).is_file(), name
    assert (result / "blueprints" / "alpha.py").is_file()
    assert (result / "blueprints" / "alpha.notes.md").is_file()
    assert (result / "run" / "final.schem").is_file()
    assert (result / "run" / "iter_01" / "lint.json").is_file()

    manifest = bench.manifest(ALPHA)
    assert manifest["schema"] == 2
    assert manifest["set"] == "2026-09-24-test"
    assert (manifest["index"], manifest["id"], manifest["prompt"]) == (1, "alpha", "alpha hut")
    assert manifest["status"] == "delivered"
    assert manifest["error"] is None
    assert manifest["sealed_dir"] == str(bench.root / "sealed" / "2026-09-24-test" / "alpha")
    assert manifest["baumeister"]["wheel"] == "baumeister-0.1.0-py3-none-any.whl"
    assert manifest["baumeister"]["wheel_sha256"] == hashlib.sha256(b"wheel").hexdigest()
    assert manifest["baumeister"]["wheel_source"] == "given"
    assert manifest["harness"]["name"] == "claude-code"
    assert manifest["harness"]["claude_version"] == "9.9.9 (Fake Claude)"
    assert manifest["harness"]["model"] == "opus"
    assert manifest["harness"]["models_used"] == ["claude-opus-fake"]
    assert manifest["harness"]["extra_args"] == []
    assert manifest["harness"]["timeout_seconds"] == 180 * 60
    assert UUID.match(manifest["harness"]["session_id"])
    session = manifest["session"]
    assert session["wall_clock_seconds"] > 0
    assert {key: value for key, value in session.items() if key != "wall_clock_seconds"} == {
        "exit_code": 0,
        "timed_out": False,
        "subtype": "success",
        "is_error": False,
        "cost_usd": 1.25,
        "build_count": 2,
    }
    delivered = manifest["delivered"]
    assert delivered["run"] == "20260924-104501-alpha"
    assert delivered["chosen_by"] == "session"
    assert (delivered["lint_findings"], delivered["lint_clean"]) == (0, 9)
    assert delivered["raw_share"] == 0.012
    assert delivered["carve_share"] == 0.003
    for key in ("schematic", "lint", "blueprint"):
        assert (result / delivered[key]).is_file(), key
    assert manifest["notes"] == ["blueprints/alpha.notes.md"]
    for note in manifest["notes"]:
        assert (result / note).is_file()
    assert [build["run"] for build in manifest["builds"]] == [
        "20260924-101502-alpha",
        "20260924-104501-alpha",
    ]
    assert manifest["builds"][0]["lint_findings"] == 7
    assert manifest["builds"][0]["carve_share"] == 0.003
    assert [build["collected"] for build in manifest["builds"]] == [False, True]

    costs = bench.set_file("costs.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(costs) == 1
    line = json.loads(costs[0])
    assert set(line) == {
        "set",
        "id",
        "arm",
        "started_at",
        "status",
        "cost_usd",
        "wall_clock_seconds",
        "build_count",
        "session_id",
    }
    assert (line["id"], line["arm"], line["cost_usd"], line["build_count"]) == (
        "alpha",
        "p4-skill",
        1.25,
        2,
    )
    assert line["session_id"] == manifest["harness"]["session_id"]
    summary = bench.set_file("summary.md").read_text(encoding="utf-8")
    assert re.search(
        r"\| 1 \| alpha \| delivered \| \$1\.25 \| \d+\.\d \| 2 \| 20260924-104501-alpha \| 0 "
        r"\| 1\.2% \| 0\.3% \|",
        summary,
    )


@pytest.mark.parametrize("arm_name", ["p4-skill", "p3-protocol"])
def test_the_session_argv_is_sealed_and_carries_the_arms_prompt(
    bench: Bench, arm_name: str
) -> None:
    arm = load_arm(arm_name)
    extra = ("--effort", "high")
    assert bench.run((ALPHA,), arm=arm, claude_args=extra) == 0
    (call,) = bench.calls()
    argv = call["argv"]
    assert isinstance(argv, list)
    manifest = bench.manifest(ALPHA)
    assert argv == [
        "-p",
        arm.prompt_for("alpha hut"),
        "--model",
        "opus",
        "--permission-mode",
        "bypassPermissions",
        "--output-format",
        "json",
        "--session-id",
        manifest["harness"]["session_id"],
        *SEAL_FLAGS,
        *extra,
    ]
    assert call["cwd"] == str(bench.root / "sealed" / "2026-09-24-test" / "alpha" / "work")
    assert manifest["schema"] == 2
    assert manifest["prompt"] == "alpha hut"
    assert manifest["session_prompt"] == arm.prompt_for("alpha hut")
    assert manifest["arm"] == {
        "name": arm.name,
        "sha256": arm.sha256,
        "protocol": arm.protocol.value,
        "ref": "HEAD",
        "commit": manifest["baumeister"]["commit"],
    }
    assert manifest["seal"] == {"name": SEAL_NAME, "flags": list(SEAL_FLAGS), "probe": None}
    assert manifest["harness"]["argv"] == [str(bench.claude), *argv]
    assert manifest["harness"]["extra_args"] == list(extra)
    assert manifest["harness"]["models_used"] == ["claude-opus-fake"]
    assert manifest["session"]["wall_clock_seconds"] > 0
    assert manifest["session"]["build_count"] == 2
    assert manifest["delivered"]["carve_share"] == 0.003
    assert "num_turns" not in json.dumps(manifest)
    assert "num_turns" not in bench.set_file("costs.jsonl").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("mode", "run", "rule"),
    [
        ("notes", "20260924-104501-alpha", "notes"),
        ("notes-first", "20260924-101502-alpha", "notes"),
        ("latest", "20260924-104501-alpha", "latest"),
        ("missing", "20260924-104501-alpha", "notes"),
    ],
)
def test_delivered_run_falls_back_in_order(bench: Bench, mode: str, run: str, rule: str) -> None:
    bench.modes({"alpha hut": mode})
    assert bench.run((ALPHA,)) == 0
    delivered = bench.manifest(ALPHA)["delivered"]
    assert (delivered["run"], delivered["chosen_by"]) == (run, rule)


def test_failing_session_is_recorded_and_the_set_goes_on(bench: Bench) -> None:
    bench.modes({"alpha hut": "fail"})
    assert bench.run((ALPHA, BETA)) == 1
    failed = bench.manifest(ALPHA)
    assert failed["status"] == "session-error"
    assert failed["error"] == "claude exited 1"
    assert failed["session"]["cost_usd"] is None
    assert failed["delivered"] is None
    assert (bench.result(ALPHA) / "session.json").read_text() == "not json at all\n"
    assert (bench.result(ALPHA) / "session.err").read_text() == "boom\n"
    assert bench.manifest(BETA)["status"] == "delivered"
    costs = [json.loads(line) for line in bench.set_file("costs.jsonl").read_text().splitlines()]
    assert [(line["id"], line["cost_usd"]) for line in costs] == [("alpha", None), ("beta", 1.25)]


def test_session_with_no_run_is_no_run(bench: Bench) -> None:
    bench.modes({"alpha hut": "no-run"})
    assert bench.run((ALPHA,)) == 1
    manifest = bench.manifest(ALPHA)
    assert manifest["status"] == "no-run"
    assert manifest["delivered"] is None
    assert manifest["builds"] == []
    assert manifest["session"]["cost_usd"] == 1.25
    assert (bench.result(ALPHA) / "blueprints" / "alpha.py").is_file()


def test_timeout_kills_the_whole_session(bench: Bench) -> None:
    bench.modes({"alpha hut": "sleep"})
    started = time.monotonic()
    assert bench.run((ALPHA, BETA), timeout_seconds=0.5) == 1
    assert time.monotonic() - started < 30
    manifest = bench.manifest(ALPHA)
    assert manifest["status"] == "timeout"
    assert manifest["session"]["timed_out"] is True
    assert manifest["session"]["exit_code"] is None
    assert manifest["session"]["cost_usd"] is None
    assert manifest["session"]["wall_clock_seconds"] >= 0.5
    assert process_gone(int(bench.child.read_text()))
    assert bench.manifest(BETA)["status"] == "delivered"


def test_interrupt_records_the_prompt_and_stops_the_set(bench: Bench) -> None:
    bench.modes({"alpha hut": "interrupt"})
    assert bench.run((ALPHA, BETA)) == 130
    assert bench.manifest(ALPHA)["status"] == "interrupted"
    assert process_gone(int(bench.child.read_text()))
    assert not bench.result(BETA).exists()
    assert "| 1 | alpha | interrupted |" in bench.set_file("summary.md").read_text()


def test_provisioning_failure_is_recorded_without_a_session(bench: Bench) -> None:
    def broken(sealed: Path, config: Config, log: TextIO) -> dict[str, str]:
        raise ProvisionFailed("uv venv --python 3.12 exited 1")

    assert run_set((ALPHA, BETA), bench.config(), broken) == 1
    manifest = bench.manifest(ALPHA)
    assert manifest["status"] == "provision-failed"
    assert manifest["error"] == "ProvisionFailed: uv venv --python 3.12 exited 1"
    assert manifest["session"] is None
    assert manifest["harness"]["session_id"] is None
    assert not bench.set_file("costs.jsonl").exists()
    assert bench.calls() == []


def test_provision_only_stops_before_the_session(bench: Bench) -> None:
    assert bench.run((ALPHA, BETA), provision_only=True) == 0
    assert bench.manifest(ALPHA)["status"] == "provisioned"
    assert bench.calls() == []
    assert (bench.result(ALPHA) / "provision.log").read_text().endswith("ready to build\n")
    assert "| 2 | beta | provisioned |" in bench.set_file("summary.md").read_text()


def test_rerun_resumes_and_force_reruns_everything(bench: Bench) -> None:
    bench.modes({"beta barn": "fail"})
    assert bench.run((ALPHA, BETA)) == 1
    bench.modes({})
    assert bench.run((ALPHA, BETA)) == 0
    assert [call["mode"] for call in bench.calls()] == ["deliver", "fail", "deliver"]
    assert bench.manifest(BETA)["status"] == "delivered"
    assert bench.run((ALPHA, BETA), force=True) == 0
    assert len(bench.calls()) == 5

    costs = [json.loads(line) for line in bench.set_file("costs.jsonl").read_text().splitlines()]
    assert [line["id"] for line in costs] == ["alpha", "beta", "beta", "alpha", "beta"]
    known = sum(line["cost_usd"] for line in costs if line["cost_usd"] is not None)
    summary = bench.set_file("summary.md").read_text()
    assert f"All attempts: ${known:.2f} over 5 sessions" in summary
    assert "Attempts with unknown cost: 1" in summary
    assert "Latest attempts: $2.50 over 2 sessions" in summary


def test_stop_at_usd_skips_every_later_prompt(bench: Bench) -> None:
    assert bench.run((ALPHA, BETA, GAMMA), stop_at_usd=1.0) == 0
    assert bench.manifest(ALPHA)["status"] == "delivered"
    for prompt in (BETA, GAMMA):
        manifest = bench.manifest(prompt)
        assert manifest["status"] == "skipped"
        assert "--stop-at-usd 1.00" in manifest["error"]
        assert manifest["session"] is None
    assert len(bench.calls()) == 1


def test_stop_at_usd_keeps_an_earlier_result(bench: Bench) -> None:
    bench.modes({"beta barn": "fail"})
    assert bench.run((ALPHA, BETA)) == 1
    assert bench.run((ALPHA, BETA), stop_at_usd=1.0) == 0
    assert bench.manifest(BETA)["status"] == "session-error"
    assert len(bench.calls()) == 2


def test_unknown_only_id_is_a_usage_error(bench: Bench, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        [
            "--arm",
            "p4-skill",
            "--label",
            "x",
            "--only",
            "stone-cottage,nope",
            "--wheel",
            str(bench.config().wheel),
            "--sealed-root",
            str(bench.root / "sealed"),
            "--results-root",
            str(bench.root / "results"),
        ]
    )
    assert code == 2
    assert "nope" in capsys.readouterr().err
    assert not (bench.root / "results").exists()


def test_sealed_root_inside_a_repository_is_refused(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    repository = bench.root / "repo"
    repository.mkdir()
    subprocess.run(["git", "init", "-q", str(repository)], check=True)
    code = main(
        [
            "--arm",
            "p4-skill",
            "--label",
            "x",
            "--wheel",
            str(bench.config().wheel),
            "--sealed-root",
            str(repository / "sealed"),
            "--results-root",
            str(bench.root / "results"),
        ]
    )
    assert code == 2
    assert "inside a git work tree" in capsys.readouterr().err
    assert not (bench.root / "results").exists()


def test_sealed_root_under_an_instructions_file_is_refused(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    home = bench.root / "home"
    (home / ".claude").mkdir(parents=True)
    (home / ".claude" / "CLAUDE.md").write_text("# User\n", encoding="utf-8")
    code = main(
        [
            "--arm",
            "p4-skill",
            "--wheel",
            str(bench.config().wheel),
            "--sealed-root",
            str(home / "sealed"),
            "--results-root",
            str(bench.root / "results"),
        ]
    )
    assert code == 2
    error = capsys.readouterr().err
    assert str(home / ".claude" / "CLAUDE.md") in error
    assert "/var/tmp/baumeister-sealed" in error
    assert not (bench.root / "results").exists()


def test_the_default_sealed_root_has_no_instructions_above_it() -> None:
    assert runner.SEALED_ROOT.is_absolute()
    assert not runner.SEALED_ROOT.is_relative_to(Path.home())


def test_sealed_env_points_every_child_at_the_sealed_directory(tmp_path: Path) -> None:
    checkout = tmp_path / "checkout"
    sealed = tmp_path / "sealed"
    base = {
        "PATH": os.pathsep.join([f"{checkout}/.venv/bin", "/usr/local/bin", "/usr/bin"]),
        "VIRTUAL_ENV": f"{checkout}/.venv",
        "BAUMEISTER_RUNS_DIR": "/tmp/runs",
        "BAUMEISTER_HARNESS": "opencode",
        "BAUMEISTER_RENDERER": f"{checkout}/renderer",
        "CLAUDECODE": "1",
        "CLAUDE_CODE_ENTRYPOINT": "cli",
        "HOME": "/home/someone",
    }
    env = sealed_env(base, sealed, checkout)
    assert env["PATH"].split(os.pathsep) == [f"{sealed}/.venv/bin", "/usr/local/bin", "/usr/bin"]
    assert env["VIRTUAL_ENV"] == f"{sealed}/.venv"
    assert env["BAUMEISTER_RENDERER"] == f"{sealed}/renderer"
    for dropped in ("BAUMEISTER_RUNS_DIR", "BAUMEISTER_HARNESS", "CLAUDECODE"):
        assert dropped not in env
    assert "CLAUDE_CODE_ENTRYPOINT" not in env
    assert env["HOME"] == "/home/someone"


def test_sealed_env_seals_studio_data_even_over_a_base_that_set_its_own(tmp_path: Path) -> None:
    sealed = tmp_path / "sealed"
    base = {"PATH": "/usr/bin", "BAUMEISTER_DATA_DIR": "/home/someone/.local/share/baumeister"}

    env = sealed_env(base, sealed, tmp_path / "checkout")

    assert env["BAUMEISTER_DATA_DIR"] == f"{sealed}/data"
    assert Path(env["BAUMEISTER_DATA_DIR"]).is_relative_to(sealed)


def test_the_session_sees_the_sealed_environment(bench: Bench) -> None:
    assert bench.run((ALPHA,)) == 0
    (call,) = bench.calls()
    sealed = bench.root / "sealed" / "2026-09-24-test" / "alpha"
    assert call["virtual_env"] == str(sealed / ".venv")
    assert call["renderer"] == str(sealed / "renderer")
    assert str(call["path"]).split(os.pathsep)[0] == str(sealed / ".venv" / "bin")


def test_provision_refuses_a_directory_it_did_not_make(tmp_path: Path) -> None:
    sealed = tmp_path / "sealed"
    sealed.mkdir()
    (sealed / "precious.txt").write_text("keep me", encoding="utf-8")
    config = Config(
        label="test",
        date="2026-09-24",
        wheel=tmp_path / "missing.whl",
        renderer=tmp_path / "renderer",
        sealed_root=tmp_path,
        results_root=tmp_path / "results",
        arm=load_arm("p4-skill"),
    )
    with (
        (tmp_path / "provision.log").open("w", encoding="utf-8") as log,
        pytest.raises(ProvisionFailed, match="not made by this script"),
    ):
        provision(sealed, config, log)
    assert (sealed / "precious.txt").read_text(encoding="utf-8") == "keep me"


@pytest.mark.render
@pytest.mark.parametrize("arm_name", ["p4-skill", "p3-protocol"])
def test_provision_builds_a_sealed_directory_that_is_ready_to_build(
    tmp_path: Path, renderer: Path, arm_name: str
) -> None:
    arm = load_arm(arm_name)
    dist = tmp_path / "dist"
    subprocess.run(
        ["uv", "build", "--wheel", "--out-dir", str(dist)],
        cwd=CHECKOUT,
        check=True,
        capture_output=True,
    )
    (wheel,) = dist.glob("baumeister-*.whl")
    config = Config(
        label="render",
        date="2026-09-24",
        wheel=wheel,
        renderer=renderer,
        sealed_root=tmp_path / "sealed",
        results_root=tmp_path / "results",
        arm=arm,
    )
    sealed = config.sealed_root / config.set_name / "stone-cottage"
    log_path = tmp_path / "provision.log"
    with log_path.open("w", encoding="utf-8") as log:
        env = provision(sealed, config, log)

    log_text = log_path.read_text(encoding="utf-8")
    assert "ready to build\nexit 0\n" in log_text
    assert "exit 1" not in log_text
    assert shutil.which("baumeister", path=env["PATH"]) == str(sealed / ".venv/bin/baumeister")
    assert env["BAUMEISTER_RENDERER"] == str(sealed / "renderer")
    assert (sealed / MARKER).is_file()
    assert (sealed / ".venv" / "bin" / "python").exists()
    assert (sealed / "renderer" / "node_modules").is_dir()
    assert not (sealed / "renderer" / "node_modules").is_symlink()
    assert not (sealed / "renderer" / "out").exists()
    work = sealed / "work"
    assert (work / "blueprints").is_dir()
    if arm_name == "p4-skill":
        assert "baumeister init --claude\n" in log_text
        assert log_text.count("exit 0\n") == 4
        assert (work / ".claude" / "skills" / "baumeister" / "SKILL.md").is_file()
        return
    assert log_text.count("exit 0\n") == 5
    assert "init" not in log_text
    reference = (work / "reference.md").read_text(encoding="utf-8")
    assert reference.startswith("---\ntype: reference\n")
    assert len(reference) > 10_000
    assert (work / "rubric.md").read_text(encoding="utf-8") == arm.files["rubric.md"]
    assert not (work / ".claude").exists()
    assert not (work / "AGENTS.md").exists()


FAKE_TOOL_SOURCE: Final = r"""
import json
import os
import sys
from pathlib import Path

name = Path(sys.argv[0]).name
with open(os.environ["FAKE_TOOL_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({"tool": name, "argv": sys.argv[1:], "cwd": os.getcwd()}) + "\n")
if name == "baumeister" and sys.argv[1:2] == ["init"]:
    Path(".claude/skills/baumeister").mkdir(parents=True)
    Path("blueprints").mkdir(exist_ok=True)
    print("ready to build")
elif name == "baumeister" and sys.argv[1:2] == ["reference"]:
    out = Path(sys.argv[sys.argv.index("--out") + 1])
    out.write_text("---\ntype: reference\n---\n")
    print(out)
elif name == "python":
    if os.environ.get("FAKE_PYTHON_MISSING"):
        print("the asset cache: missing; fix: baumeister assets fetch")
        print("not ready to build: the asset cache")
        raise SystemExit(1)
    print("ready to build")
"""


@dataclass
class Tools:
    work: Path
    env: dict[str, str]
    log: Path

    def calls(self) -> list[dict[str, Any]]:
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def prepare(self, arm: Arm) -> str:
        provision_log = self.work.parent / "provision.log"
        with provision_log.open("w", encoding="utf-8") as log:
            prepare_work(self.work, arm, self.env, log)
        return provision_log.read_text(encoding="utf-8")


@pytest.fixture
def tools(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Tools:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("baumeister", "python"):
        script = bin_dir / name
        script.write_text(f"#!{sys.executable}\n{FAKE_TOOL_SOURCE}", encoding="utf-8")
        script.chmod(0o755)
    log = tmp_path / "tools.log"
    log.touch()
    monkeypatch.setenv("FAKE_TOOL_LOG", str(log))
    monkeypatch.delenv("FAKE_PYTHON_MISSING", raising=False)
    work = tmp_path / "sealed" / "work"
    work.mkdir(parents=True)
    env = {**os.environ, "PATH": os.pathsep.join([str(bin_dir), os.environ.get("PATH", "")])}
    return Tools(work, env, log)


def test_prepare_work_for_the_skill_arm_runs_init(tools: Tools) -> None:
    text = tools.prepare(load_arm("p4-skill"))
    assert [(call["tool"], call["argv"], call["cwd"]) for call in tools.calls()] == [
        ("baumeister", ["init", "--claude"], str(tools.work))
    ]
    assert "ready to build\nexit 0\n" in text
    assert (tools.work / ".claude" / "skills" / "baumeister").is_dir()


def test_prepare_work_for_the_reference_arm_writes_no_skill(tools: Tools) -> None:
    arm = load_arm("p3-protocol")
    text = tools.prepare(arm)
    calls = tools.calls()
    assert [(call["tool"], call["argv"][:2]) for call in calls] == [
        ("baumeister", ["reference", "--out"]),
        ("python", ["-c", runner.PREREQUISITES_CHECK]),
    ]
    assert calls[0]["argv"][2] == str(tools.work / "reference.md")
    assert (tools.work / "reference.md").is_file()
    assert (tools.work / "rubric.md").read_text(encoding="utf-8") == arm.files["rubric.md"]
    assert (tools.work / "blueprints").is_dir()
    assert not (tools.work / ".claude").exists()
    assert not (tools.work / "AGENTS.md").exists()
    assert sorted(path.name for path in tools.work.iterdir()) == [
        "blueprints",
        "reference.md",
        "rubric.md",
    ]
    assert text.rstrip("\n").endswith("ready to build\nexit 0")


def test_prepare_work_fails_when_a_prerequisite_is_missing(tools: Tools) -> None:
    tools.env["FAKE_PYTHON_MISSING"] = "1"
    with pytest.raises(ProvisionFailed, match="not ready to build"):
        tools.prepare(load_arm("p3-protocol"))


def test_prerequisites_check_is_the_one_init_runs(tmp_path: Path) -> None:
    done = subprocess.run(
        [sys.executable, "-c", runner.PREREQUISITES_CHECK],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "PATH": str(tmp_path), "BAUMEISTER_RENDERER": str(tmp_path)},
    )
    assert done.returncode == 1
    assert "node is not on PATH" in done.stdout
    assert "not ready to build" in done.stdout


def test_read_set_reads_what_the_loop_wrote(bench: Bench) -> None:
    bench.modes({"beta barn": "no-run"})
    assert bench.run((ALPHA, BETA)) == 1
    results = read_set(bench.root / "results" / "2026-09-24-test")
    assert [result.id for result in results] == ["alpha", "beta"]
    for result in results:
        manifest = bench.manifest(ALPHA if result.id == "alpha" else BETA)
        assert result.schema == 2
        assert result.status == manifest["status"]
        assert result.arm == "p4-skill"
        assert result.arm_sha256 == load_arm("p4-skill").sha256
        assert result.seal == SEAL_NAME
        assert result.commit == manifest["baumeister"]["commit"]
        assert result.cost_usd == 1.25
        assert result.wall_clock_seconds == manifest["session"]["wall_clock_seconds"]
        assert result.wall_clock_source == "session"
        assert result.claude_version == "9.9.9 (Fake Claude)"
    alpha, beta = results
    assert alpha.build_count == 2
    assert alpha.delivered is not None
    assert alpha.delivered.carve_share == 0.003
    assert (beta.build_count, beta.delivered) == (0, None)


def test_summary_names_the_arm_and_has_a_carve_column_and_no_turns(bench: Bench) -> None:
    assert bench.run((ALPHA,), claude_args=("--effort", "high")) == 0
    summary = bench.set_file("summary.md").read_text(encoding="utf-8")
    arm = load_arm("p4-skill")
    assert f"- Arm: `p4-skill` (sha256 `{arm.sha256[:12]}`)" in summary
    assert "- Model: `opus`" in summary
    assert f"- Seal: `{SEAL_NAME}`" in summary
    assert "- Extra args: --effort high" in summary
    assert (
        "| # | id | status | cost | minutes | builds | delivered run | lint findings "
        "| raw share | carve share |"
    ) in summary
    assert "turns" not in summary


def arm_with_ref(directory: Path, ref: str) -> Arm:
    directory.mkdir(parents=True, exist_ok=True)
    text = load_arm("p4-skill").path.read_text(encoding="utf-8").replace("ref: HEAD", f"ref: {ref}")
    (directory / "p4-skill.yaml").write_text(text, encoding="utf-8")
    return load_arm("p4-skill", directory)


def test_an_arm_whose_ref_is_not_head_is_refused(tmp_path: Path, git_checkout: Path) -> None:
    assert ref_refusal(arm_with_ref(tmp_path / "head", "HEAD"), git_checkout) is None
    refusal = ref_refusal(arm_with_ref(tmp_path / "old", "HEAD~1"), git_checkout)
    assert refusal is not None
    assert "HEAD~1" in refusal
    assert "worktree" in refusal
    assert ref_refusal(arm_with_ref(tmp_path / "gone", "no-such-tag"), git_checkout) is not None


def test_a_dirty_checkout_is_refused_unless_results_or_allowed(
    tmp_path: Path, git_checkout: Path
) -> None:
    arm = load_arm("p4-skill")
    set_dir = tmp_path / "results" / "2026-09-24-p4-skill"
    results = git_checkout / "benchmarks" / "results" / "x"
    results.mkdir(parents=True)
    (results / "manifest.json").write_text("{}", encoding="utf-8")
    assert guard(arm, git_checkout, set_dir, (), require_clean=True) is None
    (git_checkout / "stray.txt").write_text("x", encoding="utf-8")
    refusal = guard(arm, git_checkout, set_dir, (), require_clean=True)
    assert refusal is not None
    assert "--allow-dirty" in refusal
    assert guard(arm, git_checkout, set_dir, (), require_clean=False) is None


@pytest.fixture
def dirty_main(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, git_checkout: Path
) -> tuple[list[str], list[Config]]:
    (git_checkout / "stray.txt").write_text("x", encoding="utf-8")
    wheel = tmp_path / "baumeister-0.1.0-py3-none-any.whl"
    wheel.write_bytes(b"wheel")
    started: list[Config] = []

    def fake_run_set(prompts: object, config: Config) -> int:
        started.append(config)
        return 0

    def fake_probe(config: Config) -> int:
        started.append(config)
        return 0

    monkeypatch.setattr(runner, "CHECKOUT", git_checkout)
    monkeypatch.setattr(runner, "run_set", fake_run_set)
    monkeypatch.setattr(runner, "probe", fake_probe)
    argv = [
        "--arm",
        "p4-skill",
        "--only",
        "stone-cottage",
        "--wheel",
        str(wheel),
        "--sealed-root",
        str(tmp_path / "sealed"),
        "--results-root",
        str(tmp_path / "results"),
    ]
    return argv, started


def test_main_refuses_a_dirty_checkout_naming_allow_dirty(
    dirty_main: tuple[list[str], list[Config]], capsys: pytest.CaptureFixture[str]
) -> None:
    argv, started = dirty_main
    assert main(argv) == 2
    assert "--allow-dirty" in capsys.readouterr().err
    assert started == []


@pytest.mark.parametrize(
    ("flag", "label"),
    [
        ("--allow-dirty", "p4-skill"),
        ("--provision-only", "p4-skill"),
        ("--probe", "probe-p4-skill"),
    ],
)
def test_main_runs_a_dirty_checkout_when_told(
    dirty_main: tuple[list[str], list[Config]], flag: str, label: str
) -> None:
    argv, started = dirty_main
    assert main([*argv, flag]) == 0
    (config,) = started
    assert config.arm.name == "p4-skill"
    assert config.label == label
    assert config.probe is (flag == "--probe")
    assert config.probe_model == "haiku"
    assert config.wheel_source == "given"


def test_a_set_holds_one_arm(bench: Bench, git_checkout: Path) -> None:
    assert bench.run((ALPHA,), checkout=git_checkout) == 0
    set_dir = bench.root / "results" / "2026-09-24-test"
    commit = bench.manifest(ALPHA)["baumeister"]["commit"]
    assert guard(load_arm("p4-skill"), git_checkout, set_dir, (), require_clean=False) is None
    refusal = guard(load_arm("p3-protocol"), git_checkout, set_dir, (), require_clean=False)
    assert refusal is not None
    assert "one arm" in refusal
    assert runner.set_refusal(set_dir, load_arm("p4-skill"), "0" * 40) is not None
    assert runner.set_refusal(set_dir, load_arm("p4-skill"), commit) is None


def test_a_set_holding_schema_1_is_refused(tmp_path: Path, git_checkout: Path) -> None:
    baseline = CHECKOUT / "benchmarks" / "results" / "2026-09-24-p4-baseline" / "chapel"
    set_dir = tmp_path / "2026-09-24-p4-baseline"
    (set_dir / "chapel").mkdir(parents=True)
    shutil.copy(baseline / "manifest.json", set_dir / "chapel" / "manifest.json")
    refusal = guard(load_arm("p4-skill"), git_checkout, set_dir, (), require_clean=False)
    assert refusal is not None
    assert "schema 1" in refusal


@pytest.mark.parametrize(
    "extra", [["--claude-arg=--setting-sources=user"], ["--claude-arg=--model", "--claude-arg=x"]]
)
def test_a_seal_owned_claude_arg_is_a_usage_error(
    bench: Bench, capsys: pytest.CaptureFixture[str], extra: list[str]
) -> None:
    code = main(
        [
            "--arm",
            "p4-skill",
            *extra,
            "--wheel",
            str(bench.config().wheel),
            "--sealed-root",
            str(bench.root / "sealed"),
            "--results-root",
            str(bench.root / "results"),
        ]
    )
    assert code == 2
    assert "the seal or the arm owns" in capsys.readouterr().err
    assert not (bench.root / "results").exists()


def test_judge_argv_goes_to_the_judge(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[list[str]] = []

    def fake_judge(argv: list[str]) -> int:
        seen.append(argv)
        return 7

    monkeypatch.setattr("benchmarks.judge.main", fake_judge)
    assert main(["judge", "score", "some-set", "--only", "x"]) == 7
    assert seen == [["score", "some-set", "--only", "x"]]


def test_an_unknown_arm_is_a_usage_error_naming_the_known(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exited:
        main(["--arm", "nope"])
    assert exited.value.code == 2
    error = capsys.readouterr().err
    assert "p3-protocol" in error
    assert "p4-skill" in error


@pytest.fixture
def operator_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "home"
    (home / ".claude" / "skills" / "pm-task").mkdir(parents=True)
    (home / ".claude" / "CLAUDE.md").write_text("# User\n", encoding="utf-8")
    monkeypatch.setenv("HOME", str(home))
    return home


def run_probe(bench: Bench, arm_name: str) -> tuple[int, dict[str, Any], Path]:
    config = bench.config(arm=load_arm(arm_name), label=f"probe-{arm_name}", probe=True)
    code = runner.probe(config, bench.provisioner)
    probe_json = config.set_dir / "probe.json"
    return code, json.loads(probe_json.read_text(encoding="utf-8")), config.set_dir


@pytest.mark.parametrize("arm_name", ["p4-skill", "p3-protocol"])
def test_probe_proves_the_seal_for_each_arm(
    bench: Bench, operator_home: Path, arm_name: str
) -> None:
    code, record, set_dir = run_probe(bench, arm_name)
    assert code == 0
    assert record["verdict"] == "sealed"
    assert record["arm"]["name"] == arm_name
    assert record["arm"]["sha256"] == load_arm(arm_name).sha256
    assert record["claude_version"] == "9.9.9 (Fake Claude)"
    assert record["probe_model"] == "haiku"
    assert record["seal"] == {"name": SEAL_NAME, "flags": list(SEAL_FLAGS)}
    assert record["sealed_dir"] == str(
        bench.root / "sealed" / f"2026-09-24-probe-{arm_name}" / "probe"
    )
    assert record["operator"]["claude_md"] == str(operator_home / ".claude" / "CLAUDE.md")
    assert [check["name"] for check in record["checks"]] == [
        "instructions",
        "skills",
        "plugins",
        "mcp",
        "memory",
        "arm",
        "control",
    ]
    assert all(check["passed"] for check in record["checks"])
    assert record["control"]["mcp_servers"] == ["claude.ai Gmail"]
    assert record["sealed"]["mcp_servers"] == []
    assert record["cost_usd"] == pytest.approx(0.02)
    for name in ("probe-control.jsonl", "probe-sealed.jsonl", "provision.log"):
        assert (set_dir / name).is_file(), name

    control, sealed = (cast(list[str], call["argv"]) for call in bench.calls())
    for argv in (control, sealed):
        assert argv[argv.index("-p") + 1] == runner.PROBE_QUESTION
        assert argv[argv.index("--model") + 1] == "haiku"
        assert argv[argv.index("--output-format") + 1] == "stream-json"
        assert "--verbose" in argv
    assert "--setting-sources" not in control
    assert sealed[-len(SEAL_FLAGS) :] == list(SEAL_FLAGS)
    has_skill = "baumeister" in record["sealed"]["skills"]
    has_critic = "baumeister-critic" in record["sealed"]["agents"]
    assert has_skill is has_critic is (arm_name == "p4-skill")


def test_probe_that_sees_an_mcp_server_under_the_seal_leaks(
    bench: Bench, operator_home: Path
) -> None:
    bench.monkeypatch.setenv("FAKE_CLAUDE_LEAK", "1")
    code, record, _ = run_probe(bench, "p4-skill")
    assert code == 1
    assert record["verdict"] == "leaks"
    failed = [check["name"] for check in record["checks"] if not check["passed"]]
    assert failed == ["mcp"]


def test_a_set_run_records_the_probe_that_covered_it(bench: Bench, operator_home: Path) -> None:
    assert run_probe(bench, "p3-protocol")[0] == 0
    assert bench.run((ALPHA,)) == 0
    assert bench.manifest(ALPHA)["seal"]["probe"] is None
    assert run_probe(bench, "p4-skill")[0] == 0
    assert bench.run((ALPHA,), force=True) == 0
    assert bench.manifest(ALPHA)["seal"]["probe"] == "2026-09-24-probe-p4-skill/probe.json"
