"""Render the technique sheet one row at a time, each row into its own directory of pictures.

The sheet in `fixtures/techniques.py` is one blueprint, and `baumeister build` draws it as one
picture at one scale: `1024` over the longest side, which five rows already pushed to 14 pixels
a block and fifteen would push to the floor of 8. A row on its own is 35 cells across and earns
26. So this driver builds each row alone on a fresh grid through `techniques.build_row`,
finalizes it and renders it with `render_iteration`, the way `scripts/render_views.py` renders
a whole blueprint, into `OUT/<row name>/` with `views.json` and `job.json` beside the pictures.
`job.json`'s `image.pixels_per_block` is the number the sheet standard checks.

    uv run python -m scripts.render_sheet /tmp/rows --seed 1 --rows quoins,plinth

The default set cannot show the inside of a row. Its one section is cut through the middle of
the longer axis, which on a 35-wide row is `sec_x20_e`, between the two boxes, showing nothing
of either; and its dollhouse cut is taken at the lid course and viewed from `iso_045`, which on
batch two's chimney row (`cut_y04.png`) hid the whole floor behind four courses of wall but a
sliver of the north-west corner. So after the default set every row gets one more picture
through `render_again`, the same rule for every row: `sec_z<N>_s`, the camera due south looking
north with the south half removed, cut one row past the after box's middle so the middle row of
whatever the row centres stays in the picture. That is the view an interior row is judged from.

Run as a module from the checkout, because it imports the `fixtures` package, which only
resolves with the checkout on `sys.path`. Nothing is written outside `OUT`. A row name the sheet
does not have exits 2 naming the rows there are.

This lives outside `src/` so it never ships in the wheel, the same as `scripts/render_views.py`.
"""

from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

from baumeister.api.region import Region
from baumeister.blueprint import BuildContext
from baumeister.errors import BaumeisterError
from baumeister.finalize import finalize
from baumeister.grid import Grid
from baumeister.registry import default_registry
from baumeister.render import JOB_NAME, VIEWS_NAME, render_again, render_iteration
from baumeister.views.names import SECTION_PREFIX, SIDE_SEPARATOR
from baumeister.views.space import Axis, BuildSpace, Side, label
from fixtures import techniques

DESCRIPTION = "Render every row of the technique sheet into its own directory of pictures."
DEFAULT_SEED = 1
SOURCE = "fixtures/techniques.py"
UNKNOWN_ROW = 2


def warn(message: str) -> None:
    print(message, file=sys.stderr)


def rows_named(names: str | None) -> tuple[techniques.Row, ...]:
    """The rows to draw, all of them when no names are given, in sheet order either way."""
    if names is None:
        return techniques.ROWS
    wanted = [name.strip() for name in names.split(",") if name.strip()]
    known = {row.name: row for row in techniques.ROWS}
    unknown = [name for name in wanted if name not in known]
    if unknown:
        warn(f"the sheet has no row named {', '.join(unknown)}; its rows are {', '.join(known)}")
        raise SystemExit(UNKNOWN_ROW)
    return tuple(row for row in techniques.ROWS if row.name in wanted)


def section_name(grid: Grid, after: Region) -> str:
    """`sec_z<N>_s`, N the after box's middle row plus one in build space: the camera due south,
    the south half removed, the middle row of whatever the row centres kept in the picture."""
    middle = after.min.z + after.length // 2 + 1
    cut = BuildSpace.of(grid).build(Axis.Z, middle)
    return f"{SECTION_PREFIX}{Axis.Z}{label(cut)}{SIDE_SEPARATOR}{Side.SOUTH}"


def render_row(row: techniques.Row, out_dir: Path, seed: int) -> None:
    grid = Grid()
    techniques.build_row(BuildContext(grid, random.Random(seed), default_registry()), row)
    settled = finalize(grid)
    directory = out_dir / row.name
    source = f"{SOURCE} row {row.name}, seed {seed}"
    render_iteration(settled, directory, source=source, report=warn)
    section = section_name(settled, row.after)
    sidecar = render_again(settled, (section,), directory, source=source, report=warn)
    for record in sidecar.views.values():
        print(directory / record.file)
    print(directory / VIEWS_NAME)
    if sidecar.unrendered:
        warn(f"{row.name}: unrendered: {', '.join(name for name, _ in sidecar.unrendered)}")
    warn(
        f"{row.name}: {sidecar.total_ms} ms, wall {sidecar.wall_ms} ms; the job that drew it is "
        f"{directory / JOB_NAME}"
    )


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("out_dir", type=Path, help="where each row's directory of pictures goes")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="the sheet's seed")
    parser.add_argument(
        "--rows", default=None, help="comma-separated row names to draw; every row when left out"
    )
    arguments = parser.parse_args(argv)

    for row in rows_named(arguments.rows):
        render_row(row, arguments.out_dir, arguments.seed)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except BaumeisterError as refused:
        print(refused, file=sys.stderr)
        raise SystemExit(1) from refused
