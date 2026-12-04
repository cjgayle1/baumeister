"""The comparison report in `benchmarks/report.py`, on stored trees the tests write field by field.

No `query`, no `lint`, no renders: the report reads only the files the results tree commits, so
every expected number here is computed by hand from what the test wrote.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import socket
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

import pytest

from baumeister.lint import CheckName
from benchmarks.compare import main as compare_main
from benchmarks.owner import (
    Sitting,
    SittingBuild,
    SittingItem,
    pairwise_sitting_dir,
    score_sitting_dir,
    write_sitting,
)
from benchmarks.report import Comparison, Floor, build, render

SET_1: Final = "2026-09-24-p4-baseline"
SET_2: Final = "2026-10-01-p4-skill"
SET_3: Final = "2026-10-01-p3-protocol"
KEYS: Final = ("massing", "depth", "palette", "roof", "openings", "interior", "fidelity", "claim")
PROMPTS: Final = {"alpha": (1, "alpha hut"), "beta": (2, "beta barn"), "gamma": (3, "gamma mill")}


@dataclass
class Built:
    id: str
    status: str = "delivered"
    counts: Mapping[str, int] = field(default_factory=dict[str, int])
    raw: float | None = 0.0
    carve: float | None = None
    cost: float | None = 1.0
    minutes: float = 30.0
    builds: int = 4


def schem(set_name: str, prompt_id: str) -> bytes:
    return f"schematic {set_name} {prompt_id}".encode()


def schem_hash(set_name: str, prompt_id: str) -> str:
    return hashlib.sha256(schem(set_name, prompt_id)).hexdigest()


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2), encoding="utf-8")


def lint_file(item: Built, schema: int) -> dict[str, object]:
    checks: dict[str, dict[str, object]] = {
        check.value: {"count": item.counts.get(check.value, 0), "unit": "cells", "first": []}
        for check in CheckName
    }
    record: dict[str, object] = {
        "schema": schema,
        "clean": sum(1 for check in checks.values() if check["count"] == 0),
        "findings": sum(item.counts.values()),
        "checks": checks,
        "raw": None if item.raw is None else {"share": item.raw},
    }
    if schema == 2:
        record["carve"] = None if item.carve is None else {"share": item.carve}
    return record


class Tree:
    """A results root holding sets, judgements and owner records, written by hand."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def set(self, name: str, schema: int, items: list[Built]) -> Path:
        set_dir = self.root / name
        for item in items:
            index, prompt = PROMPTS[item.id]
            result = set_dir / item.id
            delivered = item.status == "delivered"
            if delivered:
                (result / "run").mkdir(parents=True)
                (result / "run" / "final.schem").write_bytes(schem(name, item.id))
                write_json(result / "run" / "iter_01" / "lint.json", lint_file(item, schema))
            manifest: dict[str, object] = {
                "schema": schema,
                "set": name,
                "index": index,
                "id": item.id,
                "prompt": prompt,
                "status": item.status,
                "baumeister": {"commit": "c" * 40, "dirty": False},
                "harness": {"model": "opus", "claude_version": "2.1.284 (Claude Code)"},
                "delivered": {
                    "run": f"20261001-100000-{item.id}",
                    "lint": "run/iter_01/lint.json",
                    "lint_findings": sum(item.counts.values()),
                }
                if delivered
                else None,
            }
            if schema == 1:
                manifest["started_at"] = "2026-09-24T10:00:00-05:00"
                manifest["finished_at"] = f"2026-09-24T10:{int(item.minutes):02d}:00-05:00"
                manifest["session"] = {"cost_usd": item.cost}
                manifest["builds"] = [{"run": str(n)} for n in range(item.builds)]
            else:
                manifest["arm"] = {"name": name.removeprefix("2026-10-01-"), "sha256": "a" * 64}
                manifest["seal"] = {"name": "project-settings-only"}
                manifest["session"] = {
                    "cost_usd": item.cost,
                    "wall_clock_seconds": item.minutes * 60,
                    "build_count": item.builds,
                }
            write_json(result / "manifest.json", manifest)
        return set_dir

    def judge(
        self,
        set_name: str,
        label: str,
        prompt_id: str,
        scores: Mapping[str, int] | int,
        *,
        status: str = "scored",
        repeat_of: str | None = None,
        model: str = "opus",
        anchors: str = "a" * 64,
        schematic: str | None = None,
    ) -> None:
        values = scores if isinstance(scores, Mapping) else dict.fromkeys(KEYS, scores)
        record = {
            "schema": 1,
            "kind": "score",
            "label": label,
            "repeat_of": repeat_of,
            "set": set_name,
            "index": PROMPTS[prompt_id][0],
            "id": prompt_id,
            "prompt": PROMPTS[prompt_id][1],
            "status": status,
            "build": {"schematic_sha256": schematic or schem_hash(set_name, prompt_id)},
            "judge": {
                "model": model,
                "instructions": {"sha256": "i" * 64},
                "schema_sha256": "s" * 64,
            },
            "anchors": {"sha256": anchors},
            "scores": {key: {"score": values[key], "reason": "r"} for key in KEYS}
            if status == "scored"
            else None,
        }
        write_json(self.root / set_name / "judge" / label / prompt_id / "judgement.json", record)

    def score_sitting(self, set_name: str, name: str, ids: list[str]) -> Path:
        directory = score_sitting_dir(self.root, set_name, name)
        write_sitting(
            Sitting(
                kind="score",
                name=name,
                token="t" * 32,
                sets=(set_name,),
                anchors_source="docs/09-evaluation.md",
                anchors_sha256="a" * 64,
                seed=None,
                items=tuple(
                    SittingItem(
                        item=number,
                        id=prompt_id,
                        prompt=PROMPTS[prompt_id][1],
                        builds={"build": self.sitting_build(set_name, prompt_id)},
                        left=None,
                    )
                    for number, prompt_id in enumerate(ids, start=1)
                ),
                skipped=(),
                directory=directory,
            )
        )
        return directory

    def sitting_build(self, set_name: str, prompt_id: str) -> SittingBuild:
        return SittingBuild(
            set=set_name,
            id=prompt_id,
            run=f"20261001-100000-{prompt_id}",
            schematic_sha256=schem_hash(set_name, prompt_id),
        )

    def owner_score(
        self,
        directory: Path,
        set_name: str,
        prompt_id: str,
        scores: Mapping[str, int] | int,
        *,
        submitted_at: str = "2026-10-02T10:00:00-05:00",
        schematic: str | None = None,
    ) -> None:
        values = scores if isinstance(scores, Mapping) else dict.fromkeys(KEYS, scores)
        write_json(
            directory / "answers" / f"{prompt_id}.json",
            {
                "schema": 1,
                "kind": "score",
                "sitting": directory.name,
                "item": 1,
                "set": set_name,
                "id": prompt_id,
                "prompt": PROMPTS[prompt_id][1],
                "build": {
                    "run": f"20261001-100000-{prompt_id}",
                    "schematic_sha256": schematic or schem_hash(set_name, prompt_id),
                },
                "anchors": {"source": "docs/09-evaluation.md", "sha256": "a" * 64},
                "scores": {key: {"score": values[key], "note": None} for key in KEYS},
                "comment": None,
                "submitted_at": submitted_at,
            },
        )

    def pair_judge(
        self, first: str, second: str, label: str, prompt_id: str, winner: str | None, status: str
    ) -> None:
        record = {
            "schema": 1,
            "kind": "pairwise",
            "label": label,
            "sets": {"first": first, "second": second},
            "index": PROMPTS[prompt_id][0],
            "id": prompt_id,
            "status": status,
            "winner": winner,
            "builds": {
                "first": {"schematic_sha256": schem_hash(first, prompt_id)},
                "second": {"schematic_sha256": schem_hash(second, prompt_id)},
            }
            if status == "judged"
            else {"first": None, "second": None},
        }
        path = self.root / "pairwise" / f"{first}--{second}" / label / prompt_id
        write_json(path / "judgement.json", record)

    def pair_sitting(self, first: str, second: str, name: str, lefts: Mapping[str, str]) -> Path:
        directory = pairwise_sitting_dir(self.root, first, second, name)
        write_sitting(
            Sitting(
                kind="pairwise",
                name=name,
                token="t" * 32,
                sets=(first, second),
                anchors_source="docs/09-evaluation.md",
                anchors_sha256="a" * 64,
                seed=3,
                items=tuple(
                    SittingItem(
                        item=number,
                        id=prompt_id,
                        prompt=PROMPTS[prompt_id][1],
                        builds={
                            "first": self.sitting_build(first, prompt_id),
                            "second": self.sitting_build(second, prompt_id),
                        },
                        left="first" if left == "first" else "second",
                    )
                    for number, (prompt_id, left) in enumerate(lefts.items(), start=1)
                ),
                skipped=(),
                directory=directory,
            )
        )
        return directory

    def pair_answer(self, directory: Path, prompt_id: str, pick: str) -> None:
        write_json(
            directory / "answers" / f"{prompt_id}.json",
            {
                "schema": 1,
                "kind": "pairwise",
                "sitting": directory.name,
                "item": 1,
                "id": prompt_id,
                "prompt": PROMPTS[prompt_id][1],
                "pick": pick,
                "note": None,
                "submitted_at": "2026-10-02T10:00:00-05:00",
            },
        )


@pytest.fixture
def tree(tmp_path: Path) -> Tree:
    """Three sets: a schema 1 baseline and two schema 2 sets, with a judge label in two."""
    tree = Tree(tmp_path / "results")
    tree.set(SET_1, 1, [Built("alpha"), Built("beta"), Built("gamma", status="no-run")])
    tree.set(
        SET_2,
        2,
        [
            Built("alpha", carve=0.01, minutes=20, builds=3),
            Built(
                "beta",
                counts={"flat_walls": 3, "off_palette_blocks": 2},
                raw=0.02,
                carve=0.0,
                minutes=40,
                builds=5,
            ),
            Built("gamma", counts={"flat_walls": 1}, raw=0.04, minutes=60, builds=8),
        ],
    )
    tree.set(SET_3, 2, [Built("alpha"), Built("beta"), Built("gamma", counts={"flat_walls": 1})])
    tree.judge(SET_1, "j", "alpha", 3)
    tree.judge(SET_1, "j", "beta", 4)
    tree.judge(SET_2, "j", "alpha", 4)
    tree.judge(SET_2, "j", "beta", {**dict.fromkeys(KEYS, 4), "massing": 5})
    tree.judge(SET_2, "j", "gamma", 2)
    return tree


def compared(tree: Tree, *names: str, **options: object) -> Comparison:
    found = build(
        [tree.root / name for name in names],
        judge_label=options.get("judge_label", "j"),  # type: ignore[arg-type]
        replicates=options.get("replicates"),  # type: ignore[arg-type]
        results_root=tree.root,
    )
    assert isinstance(found, Comparison), found
    return found


def run(tree: Tree, out: Path, *argv: str) -> int:
    return compare_main([*argv, "--results-root", str(tree.root), "--out", str(out)])


def test_the_report_is_the_same_bytes_twice_and_from_a_copy(tree: Tree, tmp_path: Path) -> None:
    tree.score_sitting(SET_2, "cal", ["alpha"])
    tree.owner_score(score_sitting_dir(tree.root, SET_2, "cal"), SET_2, "alpha", 4)
    argv = [str(tree.root / name) for name in (SET_1, SET_2, SET_3)]
    assert run(tree, tmp_path / "a.md", *argv, "--judge", "j") == 0
    assert run(tree, tmp_path / "b.md", *argv, "--judge", "j") == 0
    first = (tmp_path / "a.md").read_bytes()
    assert first == (tmp_path / "b.md").read_bytes()
    copy = Tree(tmp_path / "elsewhere" / "results")
    shutil.copytree(tree.root, copy.root)
    moved = [str(copy.root / name) for name in (SET_1, SET_2, SET_3)]
    assert run(copy, tmp_path / "c.md", *moved, "--judge", "j") == 0
    assert (tmp_path / "c.md").read_bytes() == first
    text = first.decode("utf-8")
    assert str(tmp_path) not in text
    assert socket.gethostname() not in text
    assert not re.search(r"\d{4}-\d\d-\d\dT\d\d:\d\d", text)
    assert text.startswith(f"# Comparison: {SET_1}, {SET_2}, {SET_3}\n")
    assert (
        f"uv run python -m benchmarks.compare benchmarks/results/{SET_1} "
        f"benchmarks/results/{SET_2} benchmarks/results/{SET_3} --judge j\n"
    ) in text


def test_the_default_output_is_under_compare_and_its_path_is_printed(
    tree: Tree, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = [str(tree.root / SET_1), str(tree.root / SET_2), "--judge", "j"]
    assert compare_main([*argv, "--results-root", str(tree.root)]) == 0
    out = tree.root / "compare" / f"{SET_1}--{SET_2}.md"
    assert out.is_file()
    assert capsys.readouterr().out.strip() == str(out)


def test_a_schema_1_and_a_schema_2_set_fill_one_report(tree: Tree) -> None:
    comparison = compared(tree, SET_1, SET_2)
    text = render(comparison)
    sets = text.split("## The sets")[1].split("## Lint")[0]
    assert "| manifest schema | 1 | 2 |" in sets
    assert "| arm | none, P4 runner | p4-skill (`aaaaaaaaaaaa`) |" in sets
    assert "| seal | none: the operator's settings were loaded | project-settings-only |" in sets
    assert "| median wall clock, minutes | 30.0 (manifest-times) | 40.0 (session) |" in sets
    assert "| prompts | 3 prompts, 2 delivered | 3 prompts, 3 delivered |" in sets
    assert "| author cost, latest attempts | $3.00 | $3.00 |" in sets
    assert "| median builds | 4 | 5 |" in sets
    lint = text.split("## Lint")[1].split("## The rubric")[0]
    assert "| carve share, median | not measured | 0.5% (2 of 3 measured) |" in lint
    assert "| 3 | gamma | no-run | clean 8/9, 1 findings, raw 4.0%, carve not measured |" in lint


def test_lint_is_scored_per_check_per_d7(tree: Tree) -> None:
    comparison = compared(tree, SET_1, SET_2)
    summary = comparison.sets[1].lint_summary
    assert summary.builds == 3
    assert (summary.clean["flat_walls"], summary.findings["flat_walls"]) == (1, 4)
    assert (summary.clean["off_palette_blocks"], summary.findings["off_palette_blocks"]) == (2, 2)
    assert summary.all_clean == 1
    text = render(comparison)
    assert "| flat_walls (cells) | 2/2 clean, 0 findings | 1/3 clean, 4 findings |" in text
    assert "| raw share, median | 0.0% | 2.0% |" in text
    assert "| raw share, maximum | 0.0% | 4.0% |" in text
    assert "| carve share, maximum | not measured | 1.0% (2 of 3 measured) |" in text
    assert "| clean on all nine | 2/2 | 1/3 |" in text
    rows = {row.metric.key: row for row in comparison.lint_diffs[0].rows}
    assert rows["flat_walls:clean"].difference == pytest.approx(1 / 3 - 1)
    assert rows["flat_walls:findings"].difference == pytest.approx(4 / 3)
    assert "| flat_walls, share clean | 100.0% | 33.3% | -66.7 pp | - | no floor |" in text


def test_the_rubric_gives_means_with_the_owner_beside_them(tree: Tree) -> None:
    sitting = tree.score_sitting(SET_2, "cal", ["alpha"])
    tree.owner_score(sitting, SET_2, "alpha", {**dict.fromkeys(KEYS, 4), "massing": 2})
    comparison = compared(tree, SET_1, SET_2, SET_3)
    text = render(comparison)
    assert "| Massing and silhouette | 3.50 (n=2) | 3.67 (n=3); owner 2.00 (n=1) |" in text
    assert "| All lines | 3.50 (n=2) | 3.38 (n=3); owner 3.75 (n=1) | not judged under j |" in text
    assert "| 1 | alpha | scored | 4 / owner 2 | 4 / owner 4 |" in text
    rows = {row.metric.key: row for row in comparison.rubric_diffs[0].rows}
    assert rows["massing"].difference == pytest.approx(1.0)
    assert rows["depth"].difference == pytest.approx(0.5)
    assert rows["massing"].paired == 2
    assert "| Massing and silhouette | 3.50 | 4.50 | +1.00 | 2 | - | no floor |" in text
    assert "different judges" not in text


def test_two_judge_labels_and_no_judge_flag_is_a_usage_error_naming_both(
    tree: Tree, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tree.judge(SET_2, "fable-cal", "alpha", 4, model="fable")
    out = tmp_path / "out.md"
    assert run(tree, out, str(tree.root / SET_2)) == 2
    error = capsys.readouterr().err
    assert "(fable-cal, j)" in error
    assert not out.exists()
    assert run(tree, out, str(tree.root / SET_2), "--judge", "j") == 0


def test_a_set_with_one_label_uses_it_without_the_flag(tree: Tree) -> None:
    tree.judge(SET_2, "j-repeat-1", "alpha", 4, repeat_of="j")
    comparison = compared(tree, SET_1, SET_2, SET_3, judge_label=None)
    assert [data.judge_state for data in comparison.sets] == ["judged", "judged", "not judged"]
    assert comparison.sets[1].judge is not None
    assert comparison.sets[1].judge.name == "j"


def test_judges_with_different_anchors_get_the_warning_line(tree: Tree) -> None:
    tree.judge(SET_1, "j", "alpha", 3, anchors="b" * 64)
    tree.judge(SET_1, "j", "beta", 4, anchors="b" * 64)
    text = render(compared(tree, SET_1, SET_2))
    assert "**The sets were read by different judges**" in text


def test_agreement_with_the_owner_per_line_and_overall(tree: Tree) -> None:
    sitting = tree.score_sitting(SET_2, "cal", ["alpha"])
    owner = {**dict.fromkeys(KEYS, 4), "depth": 3, "palette": 5, "roof": 2}
    tree.owner_score(sitting, SET_2, "alpha", owner)
    tree.judge(SET_2, "fable-cal", "alpha", 4, model="fable")
    comparison = compared(tree, SET_2)
    agreements = {each.label: each for each in comparison.agreements}
    assert sorted(agreements) == ["fable-cal", "j"]
    j = agreements["j"]
    assert j.builds == 1
    assert j.lines["all"] == pytest.approx((5 / 8, 7 / 8, 0.25))
    assert j.lines["roof"] == pytest.approx((0.0, 0.0, 2.0))
    assert j.lines["depth"] == pytest.approx((0.0, 1.0, 1.0))
    text = render(comparison)
    assert "`fable-cal` in `2026-10-01-p4-skill`: model `fable`" in text
    assert "| All lines | 62.5% | 87.5% | +0.25 |" in text
    assert "| Roof | 0.0% | 0.0% | +2.00 |" in text


@pytest.mark.parametrize("stored", [(SET_1, SET_2), (SET_2, SET_1)])
def test_pairwise_is_tallied_by_set_name_in_either_directory_order(
    tree: Tree, stored: tuple[str, str]
) -> None:
    first, second = stored
    winner_set2 = "second" if second == SET_2 else "first"
    tree.pair_judge(first, second, "pj", "alpha", winner_set2, "judged")
    tree.pair_judge(first, second, "pj", "beta", "tie", "judged")
    tree.pair_judge(first, second, "pj", "gamma", None, "no-build")
    left_is_set2 = "second" if second == SET_2 else "first"
    left_is_set1 = "first" if first == SET_1 else "second"
    sitting = tree.pair_sitting(first, second, "g", {"alpha": left_is_set2, "beta": left_is_set1})
    tree.pair_answer(sitting, "alpha", "left")
    tree.pair_answer(sitting, "beta", "right")
    comparison = compared(tree, SET_1, SET_2)
    (judge,) = comparison.pair_judges
    assert dict(judge.outcomes) == {"alpha": SET_2, "beta": "tie", "gamma": "no-build"}
    (owner,) = comparison.pair_owners
    assert dict(owner.picks) == {"alpha": SET_2, "beta": SET_2}
    (agreement,) = comparison.pair_agreements
    assert (agreement.agree, agreement.disagree, agreement.tie, agreement.no_verdict) == (
        1,
        0,
        1,
        0,
    )
    text = render(comparison)
    directory = f"{first}--{second}"
    assert f"| judge `pj` ({directory}) | 0 | 1 | 1 | 0 | 1 | - |" in text
    assert f"| owner `g` ({directory}) | 0 | 2 | - | - | - | 0 |" in text
    assert f"| 1 | alpha | {SET_2} | {SET_2} |" in text
    assert "first" not in text.split("## Pairwise")[1].split("## Noise floor")[0]


def test_the_noise_floor_from_a_repeat_and_from_the_replicates(tree: Tree) -> None:
    tree.judge(
        SET_2, "j-repeat-1", "alpha", {**dict.fromkeys(KEYS, 4), "massing": 5}, repeat_of="j"
    )
    tree.judge(SET_2, "j-repeat-1", "beta", {**dict.fromkeys(KEYS, 4), "massing": 5}, repeat_of="j")
    comparison = compared(tree, SET_1, SET_2, SET_3, replicates=(SET_2, SET_3))
    retest = comparison.retest
    assert retest is not None
    assert (retest.builds, retest.scores, retest.identical) == (2, 16, 15)
    assert retest.lines["massing"] == pytest.approx(0.5)
    assert retest.lines["depth"] == 0.0
    assert retest.lines["all"] == pytest.approx(1 / 16)
    rubric = {row.metric.key: row for row in comparison.rubric_diffs[0].rows}
    assert rubric["massing"].floor.test_retest == pytest.approx(0.5)
    assert rubric["massing"].verdict == "beyond"
    lint_21 = {row.metric.key: row for row in comparison.lint_diffs[0].rows}
    lint_32 = {row.metric.key: row for row in comparison.lint_diffs[2].rows}
    assert (comparison.lint_diffs[2].first, comparison.lint_diffs[2].second) == (SET_2, SET_3)
    assert lint_32["flat_walls:clean"].verdict == "the noise pair"
    assert lint_21["flat_walls:clean"].floor.run_to_run == pytest.approx(1 / 3)
    assert lint_21["flat_walls:clean"].verdict == "beyond"
    assert lint_21["floating_blocks:clean"].verdict == "within"
    text = render(comparison)
    assert "j-repeat-1 of j in `2026-10-01-p4-skill`; 2 builds re-scored, 15 of 16" in text
    assert "| Massing and silhouette | 0.50 |" in text
    assert "| flat_walls, share clean | 33.3 pp |" in text


def test_floor_verdicts() -> None:
    assert Floor(0.5, None).value == 0.5
    assert Floor(0.2, 0.4).value == 0.4
    assert Floor(None, None).value is None
    assert Floor(None, 0.5).verdict(0.5, noise_pair=False) == "within"
    assert Floor(None, 0.5).verdict(-0.51, noise_pair=False) == "beyond"
    assert Floor(None, None).verdict(3.0, noise_pair=False) == "no floor"
    assert Floor(None, 0.5).verdict(3.0, noise_pair=True) == "the noise pair"


def test_stale_records_are_named_and_left_out(tree: Tree) -> None:
    tree.judge(SET_2, "j", "gamma", 2, schematic="0" * 64)
    sitting = tree.score_sitting(SET_2, "cal", ["alpha", "beta"])
    tree.owner_score(sitting, SET_2, "alpha", 4)
    tree.owner_score(sitting, SET_2, "beta", 1, schematic="0" * 64)
    comparison = compared(tree, SET_2)
    data = comparison.sets[0]
    assert data.judge is not None
    assert sorted(data.judge.scores) == ["alpha", "beta"]
    assert sorted(data.owner) == ["alpha"]
    excluded = "\n".join(comparison.excluded)
    assert f"`{SET_2}` gamma: the judgement under j is stale" in excluded
    assert f"`{SET_2}` beta: the owner's answer in cal is stale" in excluded
    assert "| Massing and silhouette | 4.50 (n=2); owner 4.00 (n=1) |" in render(comparison)


def test_a_build_scored_in_two_sittings_uses_the_later(tree: Tree) -> None:
    early = tree.score_sitting(SET_2, "cal-b", ["alpha"])
    late = tree.score_sitting(SET_2, "cal-a", ["alpha"])
    tree.owner_score(early, SET_2, "alpha", 2, submitted_at="2026-10-02T10:00:00-05:00")
    tree.owner_score(late, SET_2, "alpha", 5, submitted_at="2026-10-02T11:00:00-05:00")
    comparison = compared(tree, SET_2)
    assert comparison.sets[0].owner["alpha"].sitting == "cal-a"
    assert any("scored by the owner in cal-a, cal-b" in each for each in comparison.excluded)


def test_failed_judgements_and_undelivered_results_are_listed(tree: Tree) -> None:
    tree.judge(SET_2, "j", "gamma", 2, status="failed")
    comparison = compared(tree, SET_1, SET_2)
    assert f"`{SET_1}` gamma: not delivered (no-run)" in comparison.excluded
    assert f"`{SET_2}` gamma: the judgement under j is failed" in comparison.excluded
    assert "| 3 | gamma | failed | - |" in render(comparison)


def test_usage_errors_write_nothing(
    tree: Tree, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out.md"
    one, two = str(tree.root / SET_1), str(tree.root / SET_2)
    assert run(tree, out, one, one) == 2
    assert "named twice" in capsys.readouterr().err
    assert run(tree, out, one, two, "--replicates", f"{SET_1},{SET_3}") == 2
    assert SET_3 in capsys.readouterr().err
    assert run(tree, out, one, two, "--replicates", f"{SET_1},{SET_1}") == 2
    capsys.readouterr()
    assert run(tree, out, one, str(tmp_path / "empty")) == 2
    assert "holds no results" in capsys.readouterr().err
    broken = json.loads((tree.root / SET_2 / "beta" / "manifest.json").read_text("utf-8"))
    broken["prompt"] = "a different barn"
    write_json(tree.root / SET_2 / "beta" / "manifest.json", broken)
    assert run(tree, out, one, two) == 2
    assert "beta" in capsys.readouterr().err
    assert not out.exists()
