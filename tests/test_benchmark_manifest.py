"""`benchmarks/manifest.py` reads the committed schema 1 baseline and a schema 2 result alike."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

import pytest

from benchmarks.manifest import Delivered, ManifestUnreadable, read_result, read_set
from benchmarks.run import load_prompts

BASELINE: Final = Path(__file__).resolve().parents[1] / "benchmarks/results/2026-09-24-p4-baseline"


def test_baseline_reads_as_ten_schema_1_results_in_prompt_order() -> None:
    results = read_set(BASELINE)
    assert [result.id for result in results] == [prompt.id for prompt in load_prompts()]
    assert [result.index for result in results] == list(range(1, 11))
    for result in results:
        assert result.schema == 1
        assert result.set == "2026-09-24-p4-baseline"
        assert result.arm is None
        assert result.arm_sha256 is None
        assert result.seal is None
        assert result.wall_clock_source == "manifest-times"
        assert result.model == "opus"


def test_baseline_chapel_reads_its_builds_cost_and_delivered_run() -> None:
    chapel = read_result(BASELINE / "chapel")
    assert chapel is not None
    assert chapel.prompt == "a small chapel with a bell tower"
    assert chapel.status == "delivered"
    assert chapel.build_count == 8
    assert chapel.cost_usd == pytest.approx(9.5705, abs=1e-4)
    assert chapel.wall_clock_seconds == 35 * 60 + 21
    assert chapel.commit == "4344f3cf3327624cec783cdeac6512e3bbc7d08c"
    assert chapel.dirty is True
    assert chapel.claude_version == "2.1.281 (Claude Code)"
    assert chapel.delivered == Delivered(
        run="20260924-144237-chapel",
        lint_findings=24,
        lint_clean=7,
        raw_share=0.0,
        carve_share=None,
        lint="run/iter_01/lint.json",
    )


SCHEMA_2: Final = {
    "schema": 2,
    "set": "2026-10-02-p4-skill",
    "index": 1,
    "id": "stone-cottage",
    "prompt": "a stone cottage with a mossy roof",
    "session_prompt": "a stone cottage with a mossy roof",
    "status": "delivered",
    "error": None,
    "started_at": "2026-10-02T10:00:00-05:00",
    "finished_at": "2026-10-02T10:40:00-05:00",
    "sealed_dir": "/home/someone/sealed/2026-10-02-p4-skill/stone-cottage",
    "arm": {
        "name": "p4-skill",
        "sha256": "a" * 64,
        "protocol": "skill",
        "ref": "HEAD",
        "commit": "c" * 40,
    },
    "baumeister": {
        "wheel": "baumeister-0.1.0-py3-none-any.whl",
        "wheel_sha256": "w" * 64,
        "wheel_source": "built",
        "commit": "c" * 40,
        "dirty": False,
    },
    "harness": {
        "name": "claude-code",
        "claude_version": "2.1.284 (Claude Code)",
        "model": "opus",
        "models_used": ["claude-opus-x"],
        "argv": ["claude", "-p", "a stone cottage with a mossy roof"],
        "extra_args": [],
        "timeout_seconds": 10800,
        "session_id": "s",
        "transcript": None,
    },
    "seal": {
        "name": "project-settings-only",
        "flags": ["--setting-sources", "project"],
        "probe": "2026-10-01-probe-p4-skill/probe.json",
    },
    "session": {
        "exit_code": 0,
        "timed_out": False,
        "subtype": "success",
        "is_error": False,
        "cost_usd": 9.57,
        "wall_clock_seconds": 2121.4,
        "build_count": 8,
    },
    "delivered": {
        "run": "20261002-103000-cottage",
        "chosen_by": "session",
        "schematic": "run/final.schem",
        "lint": "run/iter_01/lint.json",
        "blueprint": "run/iter_01/blueprint.py",
        "lint_findings": 24,
        "lint_clean": 7,
        "raw_share": 0.0,
        "carve_share": 0.01,
    },
    "notes": ["blueprints/cottage.notes.md"],
    "builds": [],
}


def write_manifest(directory: Path, manifest: object) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return directory


def test_schema_2_reads_every_field(tmp_path: Path) -> None:
    result = read_result(write_manifest(tmp_path / "stone-cottage", SCHEMA_2))
    assert result is not None
    assert result.directory == tmp_path / "stone-cottage"
    assert (result.schema, result.set, result.index) == (2, "2026-10-02-p4-skill", 1)
    assert (result.id, result.prompt) == ("stone-cottage", "a stone cottage with a mossy roof")
    assert result.status == "delivered"
    assert (result.arm, result.arm_sha256) == ("p4-skill", "a" * 64)
    assert (result.commit, result.dirty, result.wheel_sha256) == ("c" * 40, False, "w" * 64)
    assert (result.model, result.claude_version) == ("opus", "2.1.284 (Claude Code)")
    assert result.seal == "project-settings-only"
    assert result.cost_usd == 9.57
    assert (result.wall_clock_seconds, result.wall_clock_source) == (2121.4, "session")
    assert result.build_count == 8
    assert result.delivered == Delivered(
        run="20261002-103000-cottage",
        lint_findings=24,
        lint_clean=7,
        raw_share=0.0,
        carve_share=0.01,
        lint="run/iter_01/lint.json",
    )


def test_schema_2_without_a_session_has_no_numbers(tmp_path: Path) -> None:
    manifest = {**SCHEMA_2, "status": "provisioned", "session": None, "delivered": None}
    result = read_result(write_manifest(tmp_path / "stone-cottage", manifest))
    assert result is not None
    assert (result.cost_usd, result.wall_clock_seconds, result.build_count) == (None, None, None)
    assert result.delivered is None
    assert result.arm == "p4-skill"


def test_read_set_orders_by_index_and_skips_directories_without_a_manifest(
    tmp_path: Path,
) -> None:
    write_manifest(tmp_path / "a-second", {**SCHEMA_2, "id": "a-second", "index": 2})
    write_manifest(tmp_path / "z-first", {**SCHEMA_2, "id": "z-first", "index": 1})
    (tmp_path / "empty").mkdir()
    (tmp_path / "costs.jsonl").write_text("", encoding="utf-8")
    assert [result.id for result in read_set(tmp_path)] == ["z-first", "a-second"]


def test_directory_without_a_manifest_is_none(tmp_path: Path) -> None:
    assert read_result(tmp_path) is None
    assert read_set(tmp_path / "missing") == ()


@pytest.mark.parametrize(
    ("body", "names"),
    [
        ("not json", "not JSON"),
        ("[1, 2]", "not a JSON object"),
        (json.dumps({k: v for k, v in SCHEMA_2.items() if k != "schema"}), "no integer schema"),
        (json.dumps({**SCHEMA_2, "schema": "2"}), "no integer schema"),
        (json.dumps({**SCHEMA_2, "schema": 3}), "schema 3"),
        (json.dumps({**SCHEMA_2, "index": None}), "index"),
    ],
)
def test_unreadable_manifest_names_the_path(tmp_path: Path, body: str, names: str) -> None:
    (tmp_path / "manifest.json").write_text(body, encoding="utf-8")
    with pytest.raises(ManifestUnreadable, match=names) as refused:
        read_result(tmp_path)
    assert str(tmp_path / "manifest.json") in str(refused.value)
