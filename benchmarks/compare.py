"""The compare command of P5 D8: one report from any stored sets, and the owner's pages.

    uv run python -m benchmarks.compare SET [SET ...] [--judge LABEL] [--replicates X,Y]
    uv run python -m benchmarks.compare pages score SET --only IDS --sitting NAME
    uv run python -m benchmarks.compare pages pairwise FIRST SECOND --sitting NAME
    uv run python -m benchmarks.compare serve SITTING_DIR

`benchmarks/README.md`, "Comparing sets" and "The owner's pages", says how to read each.
"""

from __future__ import annotations

import sys
from typing import Final

from benchmarks import pages, report, sitting

PAGES_COMMAND: Final = "pages"
SERVE_COMMAND: Final = "serve"


def main(argv: list[str]) -> int:
    if argv[:1] == [PAGES_COMMAND]:
        return pages.main(argv[1:])
    if argv[:1] == [SERVE_COMMAND]:
        return sitting.main(argv[1:])
    return report.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
