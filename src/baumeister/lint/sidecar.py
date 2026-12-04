"""`lint.json`: what lint said about the build beside it, in one file per iteration (D9).

Modelled on `render/sidecar.py`, and for the same reason: the agent loop reads the sidecar rather
than scraping a terminal, so the file has to be a value it can diff against the last iteration's.
Every one of the nine keys is written at every run, including the checks at zero, so two files
line up line for line and a check that went from clean to not is a one-line diff.

The locations are capped here and not in the report. `baumeister lint --limit 0` prints every raw
cell, which is how the gate session reads "the list of raw calls" the ledger asks for, but a
sidecar that carried a thousand of them would stop being a sidecar (DP36). What the file does
carry, and the terminal summary does not, is the histogram of what was placed raw by block name:
that is the D3 signal proper, because it says which primitive or technique the author needed and
did not have.

Schema 2 added `carve`, the D6 share beside the raw one; a schema 1 file is one written before
the carve share existed, and its readers treat it as carve not measured.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

from baumeister.lint.report import LOCATIONS, LintReport

LINT_SCHEMA: Final = 2
LINT_NAME: Final = "lint.json"

ENCODING: Final = "utf-8"
INDENT: Final = 2


def lint_payload(report: LintReport, *, limit: int = LOCATIONS) -> dict[str, object]:
    """The report as `lint.json` holds it, schema first."""
    return {"schema": LINT_SCHEMA, **report.as_dict(limit=limit)}


def write_lint_json(report: LintReport, directory: Path) -> Path:
    """Writes lint.json into directory, in the shape `render/sidecar.py` writes views.json in.

    Byte-deterministic for a given report, because a run directory is archival and two builds of
    the same blueprint should differ in their artifacts only where they differ in their builds.
    """
    path = directory / LINT_NAME
    directory.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(lint_payload(report), indent=INDENT, ensure_ascii=False) + "\n",
        encoding=ENCODING,
    )
    return path
