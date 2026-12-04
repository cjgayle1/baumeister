"""Which pictures a first look consists of.

D8 fixes the set `build` draws without being asked, and the set is a question about a build's own
shape rather than about anything a caller typed: how many storeys it has, which way it is longer.
So it lives here, beside the level detection and the section it is derived from, where `query` and
the `render` command can both ask it without paying for Node.

The names are spelled with `names.py`'s own constants rather than with literals, so the padding
and the prefixes cannot drift from the grammar that reads them back.
"""

from __future__ import annotations

from typing import Final

from baumeister.grid import Grid
from baumeister.views.levels import default_section, detect_levels
from baumeister.views.names import (
    AZIMUTH_PAD,
    CUT_PREFIX,
    ISO_PREFIX,
    SECTION_PREFIX,
    SIDE_SEPARATOR,
    TOP_NAME,
)
from baumeister.views.space import Axis, label

ISO_AZIMUTHS: Final = (45, 135, 225, 315)
"""D8's four isometric azimuths, in the order `build` renders and prints them."""


def default_views(grid: Grid) -> tuple[str, ...]:
    """The names `build` draws without being asked (D8): the four isometric views, `top`, one
    dollhouse cutaway per detected level, and one section through the middle of the longer
    horizontal axis.

    Every name is in build space and in the D8 grammar, so `parse_view(name).name == name` holds
    for each. Duplicates are collapsed in order: two levels that resolve to one cut height would
    otherwise ask the renderer for one picture twice, which it refuses. Raises EmptyBuild on an
    empty grid.
    """
    section = default_section(grid)
    cut = SECTION_PREFIX + section.axis + label(section.coordinate)
    names = (
        *(f"{ISO_PREFIX}{azimuth:0{AZIMUTH_PAD}d}" for azimuth in ISO_AZIMUTHS),
        TOP_NAME,
        *(f"{CUT_PREFIX}{Axis.Y}{label(level.cut_y)}" for level in detect_levels(grid).levels),
        f"{cut}{SIDE_SEPARATOR}{section.side}",
    )
    return tuple(dict.fromkeys(names))
