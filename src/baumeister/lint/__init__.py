"""What is wrong with a build, said in words and without a picture.

Nine structural judgements over the rooms `rooms/` derives, plus two numbers that are not about
the building at all: how much of it the author wrote with the raw escape hatch instead of the
vocabulary P3 exists to provide (D3, D9, D17), and how much of it was emptied back to air by a
general writer after something filled it (D6). `baumeister lint` answers for a finished run,
`build` answers for the run it just wrote, and neither ever fails on a finding: a failed build is
a broken blueprint, not a bad one (D9).

Four rules hold the package together.

**One frame, converted once.** Every coordinate lint prints or writes is build space, measured
from `grid.bounds()` on the way in and converted at one seam (`checks.world`).

**Structural classification, except for the two numbers about authorship.** A door is a door
because its property signature says so, never because a primitive labelled it (D5). The raw share
and the carve share are the inversions, and they are the only readers of events rather than of
the grid.

**Two data sources, and the second is optional.** The nine take a finalized `Grid`. The raw share
and the carve share take a sequence of `PlacementEvent`. When the events are absent the nine
still run and the shares are reported as not measured.

**Lint never raises.** An empty grid, a build with no rooms, a missing events file and a block the
pinned drop has never heard of are answers, not errors. There is no `errors.py`, for the same
reason `rooms/` has none (DP28).

This is the import surface. Nothing outside the package reaches into its modules.
"""

from baumeister.lint.carve import CUTTERS, carve_share
from baumeister.lint.checks import FaceKind
from baumeister.lint.raw import RAW_CEILING, raw_share
from baumeister.lint.report import (
    LOCATIONS,
    CarveShare,
    Check,
    CheckName,
    Finding,
    LintReport,
    RawShare,
)
from baumeister.lint.run import lint_build
from baumeister.lint.sidecar import (
    LINT_NAME,
    LINT_SCHEMA,
    lint_payload,
    write_lint_json,
)
from baumeister.lint.support import stands_on
from baumeister.lint.text import lint_text, summary
from baumeister.lint.thresholds import CLIMBER_NAMES, FLAT_WALL_RUN, SKIN_SHARE

__all__ = [
    "CLIMBER_NAMES",
    "CUTTERS",
    "FLAT_WALL_RUN",
    "LINT_NAME",
    "LINT_SCHEMA",
    "LOCATIONS",
    "RAW_CEILING",
    "SKIN_SHARE",
    "CarveShare",
    "Check",
    "CheckName",
    "FaceKind",
    "Finding",
    "LintReport",
    "RawShare",
    "carve_share",
    "lint_build",
    "lint_payload",
    "lint_text",
    "raw_share",
    "stands_on",
    "summary",
    "write_lint_json",
]
