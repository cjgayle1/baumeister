"""A small tree of everything Studio indexes, written into a test's temporary directory.

Two plain runs roots, and a results tree holding a schema 2 set with a judge record, a schema 1
set, and the two kinds of directory a real results tree holds that are not sets (`compare/` and
a probe). The result manifests and the judgement carry only the keys Studio reads, in the shape
of `benchmarks/results/2026-10-01-p4-skill/stone-cottage/` and its judgement.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from baumeister.assets.cache import default_cache
from baumeister.assets.fetch import write_marker
from baumeister.blueprint import API_VERSION
from baumeister.build import Build
from baumeister.delivery import SchematicDelivery
from baumeister.drop import DROP
from baumeister.grid import Grid
from baumeister.lint import lint_build, write_lint_json
from baumeister.render import render_iteration
from baumeister.run import (
    FIRST_ITERATION,
    MANIFEST_NAME,
    Iteration,
    iteration_name,
    new_manifest,
    read_manifest_snapshot,
    write_iteration,
    write_run,
)
from baumeister.schematic.reader import read_schematic
from baumeister.studio import Marks, write_marks
from baumeister.views.png import Rgb, indexed_png

FIXTURES: Final = Path(__file__).resolve().parent.parent / "fixtures"
SEED: Final = 1

ALPHA: Final = "2026-10-01-alpha"
BETA: Final = "2026-09-24-beta"
ALPHA_ARM: Final = "p4-skill"
JUDGE_LABEL: Final = "p5-test"
ALPHA_IDS: Final = ("stone-cottage", "watchtower")
BETA_ID: Final = "well-house"
JUDGED_ID: Final = ALPHA_IDS[0]
LINES: Final = ("massing", "depth", "palette", "roof", "openings", "interior", "fidelity", "claim")
SCORES: Final = (4, 3, 3, 4, 2, 1, 4, 3)
HUT_MARKS: Final = Marks(favorite=True, tags=("roof", "moss"), note="steeper next time, bitte")


@dataclass(frozen=True)
class StudioTree:
    root: Path
    plain_a: Path
    plain_b: Path
    results: Path
    alpha: Path
    beta: Path
    hut: Path
    cottage: Path
    plain_b_runs: tuple[Path, ...]
    alpha_runs: tuple[Path, ...]
    judged: Path
    judgement: Path
    beta_run: Path
    compare: Path
    probe: Path

    @property
    def roots(self) -> tuple[Path, ...]:
        return (self.plain_a, self.plain_b, self.results)

    @property
    def run_count(self) -> int:
        return 2 + len(self.plain_b_runs) + len(self.alpha_runs) + 1


def write_tree(base: Path, grids: Callable[[str], Grid]) -> StudioTree:
    """Writes the tree under `base` and says where everything is. Needs the fake renderer."""
    cache: dict[str, Grid] = {}

    def grid(name: str) -> Grid:
        if name not in cache:
            cache[name] = grids(name)
        return cache[name]

    root = base
    plain_a = root / "plain_a"
    plain_b = root / "plain_b"
    results = root / "results"
    scratch = root.parent / "tree-scratch"
    hut = _run(plain_a, "hut", grid("hut"))
    cottage = _run(plain_a, "cottage", grid("cottage"))
    write_marks(hut, HUT_MARKS)
    plain_b_runs = (_run(plain_b, "hut", grid("hut")), _run(plain_b, "cottage", grid("cottage")))

    alpha = results / ALPHA
    alpha_runs: list[Path] = []
    for index, prompt_id in enumerate(ALPHA_IDS, start=1):
        made = _run(scratch, prompt_id, grid("hut" if index == 1 else "cottage"))
        result_dir = alpha / prompt_id
        run = result_dir / "run"
        shutil.copytree(made, run)
        _write(
            result_dir / "manifest.json",
            {
                "schema": 2,
                "set": ALPHA,
                "index": index,
                "id": prompt_id,
                "prompt": f"a {prompt_id.replace('-', ' ')}",
                "status": "delivered",
                "error": None,
                "started_at": f"2026-10-01T1{index}:00:00-05:00",
                "finished_at": f"2026-10-01T1{index}:30:00-05:00",
                "arm": {"name": ALPHA_ARM, "protocol": "skill"},
                "delivered": {"run": made.name, "lint": "run/iter_01/lint.json"},
            },
        )
        alpha_runs.append(run)
    judged = alpha_runs[0]
    judgement = alpha / "judge" / JUDGE_LABEL / JUDGED_ID / "judgement.json"
    _write(judgement, judgement_payload(_delivered(alpha / JUDGED_ID)))

    beta = results / BETA
    made = _run(scratch, BETA_ID, grid("hut"))
    beta_run = beta / BETA_ID / "run"
    shutil.copytree(made, beta_run)
    _write(
        beta / BETA_ID / "manifest.json",
        {
            "schema": 1,
            "set": BETA,
            "index": 1,
            "id": BETA_ID,
            "prompt": "a well house",
            "status": "delivered",
            "error": None,
            "started_at": "2026-09-24T13:00:00-05:00",
            "finished_at": "2026-09-24T13:40:00-05:00",
            "delivered": {"run": made.name},
        },
    )
    shutil.rmtree(scratch)

    compare = results / "compare"
    compare.mkdir(parents=True)
    (compare / f"{BETA}--{ALPHA}.md").write_text("# compare\n", encoding="utf-8")
    probe = results / "2026-10-01-probe-x"
    probe.mkdir()
    _write(probe / "probe.json", {"verdict": "sealed"})

    return StudioTree(
        root=root,
        plain_a=plain_a,
        plain_b=plain_b,
        results=results,
        alpha=alpha,
        beta=beta,
        hut=hut,
        cottage=cottage,
        plain_b_runs=plain_b_runs,
        alpha_runs=tuple(alpha_runs),
        judged=judged,
        judgement=judgement,
        beta_run=beta_run,
        compare=compare,
        probe=probe,
    )


def write_viewer_assets(schematic: Path, drop: str = DROP) -> None:
    cache = default_cache(drop)
    faces = ("down", "up", "north", "south", "west", "east")
    _write(
        cache.block_models_dir / "test_cube.json",
        {
            "elements": [
                {
                    "from": [0, 0, 0],
                    "to": [16, 16, 16],
                    "faces": {face: {"texture": "#all", "cullface": face} for face in faces},
                }
            ]
        },
    )
    names = sorted({state.name for state in read_schematic(schematic).blocks.values()})
    cache.block_textures_dir.mkdir(parents=True)
    for index, name in enumerate(names):
        name = name.removeprefix("minecraft:")
        _write(
            cache.blockstates_dir / f"{name}.json", {"variants": {"": {"model": f"block/{name}"}}}
        )
        _write(
            cache.block_models_dir / f"{name}.json",
            {"parent": "block/test_cube", "textures": {"all": f"block/{name}"}},
        )
        color = Rgb(64 + index * 37 % 160, 155, 98)
        rows = [bytes((x + y) % 2 for x in range(16)) for y in range(16)]
        (cache.block_textures_dir / f"{name}.png").write_bytes(
            indexed_png([color, Rgb(42, 93, 70)], rows)
        )

    write_marker(
        cache, counts=cache.counts(), jar_sha1="fixture", jar_sha1_verified=False, source="fixture"
    )


def judgement_payload(
    run: str, *, kind: str = "score", status: str = "scored"
) -> dict[str, object]:
    return {
        "schema": 1,
        "kind": kind,
        "label": JUDGE_LABEL,
        "set": ALPHA,
        "id": JUDGED_ID,
        "status": status,
        "build": {"set": ALPHA, "result_dir": JUDGED_ID, "run": run},
        "scores": {
            line: {"score": score, "reason": f"the {line} line, scored {score}"}
            for line, score in zip(LINES, SCORES, strict=True)
        },
    }


def _delivered(result_dir: Path) -> str:
    manifest = json.loads((result_dir / "manifest.json").read_text(encoding="utf-8"))
    return manifest["delivered"]["run"]


def link_parent(child: Path, parent: Path) -> None:
    parent_manifest, fingerprint = read_manifest_snapshot(parent / MANIFEST_NAME)
    path = child / MANIFEST_NAME
    payload = json.loads(path.read_bytes())
    payload.update(
        parent=str(parent), parent_fingerprint=fingerprint, parent_prompt=parent_manifest.prompt
    )
    _write(path, payload)


def _run(root: Path, name: str, grid: Grid) -> Path:
    build = Build.of(grid)
    manifest = new_manifest(
        prompt=f"{name}.py",
        seed=SEED,
        api_version=API_VERSION,
        iterations=(Iteration(index=FIRST_ITERATION, directory=iteration_name(FIRST_ITERATION)),),
    )
    run = write_run(root, name, manifest, build)
    SchematicDelivery(name=name).deliver(build, run.schematic_path)
    iteration = write_iteration(run, FIRST_ITERATION, FIXTURES / "hut.py")
    render_iteration(grid, iteration.renders_path, sidecar_directory=iteration.path, source=name)
    write_lint_json(lint_build(grid, events=build.events), iteration.path)
    return run.path


def _write(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
