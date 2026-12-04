"""Render a blueprint's textured view set and write `views.json` beside the pictures.

Developer-side, and the flat twin of what `baumeister build` now does inside a run directory. It
loads a blueprint, finalizes it, and asks the engine for the D8 names this build's own shape
implies, writing the pictures and the sidecar side by side in one directory rather than into an
`iter_01/`.

    uv run python scripts/render_views.py fixtures/hut.py /tmp/p2s4 --seed 1

It exists beside `build` because it renders without writing a run: no manifest, no schematic, no
directory that has to be complete or removed. CI uploads what it writes, and it is the fastest
way to look at a blueprint by hand.

This lives outside `src/` so it never ships in the wheel, the same as `scripts/gen_registry.py`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from baumeister.blueprint import load_blueprint, run_blueprint
from baumeister.errors import BaumeisterError
from baumeister.finalize import finalize
from baumeister.render import JOB_NAME, VIEWS_NAME, render_iteration

DESCRIPTION = "Render a blueprint's textured view set and write views.json beside it."
DEFAULT_SEED = 1


def warn(message: str) -> None:
    print(message, file=sys.stderr)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("blueprint", type=Path, help="the blueprint to build and draw")
    parser.add_argument("out_dir", type=Path, help="where the PNGs and views.json go")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="the blueprint's seed")
    arguments = parser.parse_args(argv)

    grid = finalize(run_blueprint(load_blueprint(arguments.blueprint), arguments.seed))
    source = f"{arguments.blueprint}, seed {arguments.seed}"
    sidecar = render_iteration(grid, arguments.out_dir, source=source, report=warn)

    for record in sidecar.views.values():
        print(arguments.out_dir / record.file)
    print(arguments.out_dir / VIEWS_NAME)
    if sidecar.unrendered:
        warn(f"unrendered: {', '.join(name for name, _ in sidecar.unrendered)}")
    warn(
        f"atlas {sidecar.atlas_ms} ms, views {sidecar.views_ms} ms, total {sidecar.total_ms} ms, "
        f"wall {sidecar.wall_ms} ms; the job that drew them is {arguments.out_dir / JOB_NAME}"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except BaumeisterError as refused:
        print(refused, file=sys.stderr)
        raise SystemExit(1) from refused
