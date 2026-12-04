---
type: plan
title: Help text read as one line
date: 2026-09-19
status: approved
work-order: docs/work/p2.md, Ledger (a red-main fix between step 9's fixtures and the hunt, not a numbered step)
phase: P2
upstream:
  - the operator's launch note for p2-help-width
  - docs/work/p2.md, the Ledger
  - docs/work/p1.md:188, the owed line that moved into P2 step 5
  - GitHub Actions run 35470654399, job `test`
tags: [plan, tests, cli, help]
---

# Plan: Help text read as one line

`main` is red. One test asks whether `baumeister render --help` mentions that the run argument
defaults to the newest run under `./runs`, and on GitHub Actions the sentence arrives cut in
half by rich's line wrapping, so the test says the sentence is missing when it is right there on
the screen. This is the third time a help test has broken on formatting rather than on content.

After this plan the help tests read the help the way a person does: as words, not as a picture.
One shared normaliser in `tests/conftest.py` strips the escape codes and the box the help is
drawn in, folds every run of whitespace including newlines into a single space, and hands back
one long line. Every assertion in the three CLI test modules goes through it. A phrase split
across two lines by a narrow terminal still reads as itself; a phrase that is genuinely absent
still fails. Nothing in `src/baumeister/cli.py` moves to suit a test, and `ci.yml` is untouched.

**Sources**:

- **The operator's launch note** for this run. It is the binding input, there is no decisions
  doc, and it wins on every disagreement. It names the fix (normalise, do not widen), where it
  lives (one place both modules import), how far it reaches (every help-reading assertion in
  every test module), how it is proved (the fast lane at two widths), and the scope fence
  (`tests/` and the ledger only).
- `docs/work/p2.md`: the Ledger is where the ruling is recorded. P2 step 9's fixtures have
  landed; the owner's defect hunt is still pending, and this fix does not touch it.
- `docs/work/p1.md:188`: the owed P1 line about rich help colours, which moved to P2 and was paid
  in step 5 with the ANSI stripping and `PLAIN_HELP_ENV` that this plan replaces.
- GitHub Actions run 35470654399, job `test`: the failure, reproduced exactly on this checkout.

## Current state

Everything below was run on this checkout today, at `113dac7`.

### Three test modules each carry their own copy of the same two constants

```
tests/test_cli_build.py:40   ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
tests/test_cli_build.py:43   PLAIN_HELP_ENV = {"NO_COLOR": "1", "TERM": "dumb", "COLUMNS": "200"}
tests/test_cli_render.py:26  ANSI = ...   (identical)
tests/test_cli_render.py:27  PLAIN_HELP_ENV = ...   (identical)
tests/test_cli_query.py:22   ANSI = ...   (identical)
tests/test_cli_query.py:25   PLAIN_HELP_ENV = ...   (identical)
```

They are used by exactly four tests, and those four are every help-reading assertion in the
suite. A grep for `--help` across `tests/` finds nothing else; `tests/test_cli.py` reads no help
at all, and the only other `help=` strings in the repo are `argparse` calls in `scripts/`.

- `tests/test_cli_build.py:258` `test_the_help_lists_every_option` asserts `--seed`, `--prompt`,
  `--style`, `--runs`.
- `tests/test_cli_render.py:214` `test_the_help_names_the_run_argument_and_the_views_option`
  asserts `render` in the root help, then `--views`, `[run]` and `newest run under ./runs` in
  `render --help`. **This is the failing one.**
- `tests/test_cli_query.py:176` `test_the_help_lists_the_three_commands_and_their_options`
  asserts `plan`, `stats`, `block` in `query --help`, then `--run`, `--level`, `--view` across
  the three sub-help screens.

`re` is imported in all three modules solely to build `ANSI`
(`tests/test_cli_build.py:1`, `tests/test_cli_render.py:10`, `tests/test_cli_query.py:8`). Once
the regex moves, the import is unused and ruff will say so.

### The width the help is drawn at is out of the test's hands

The launch note's diagnosis is right and this checkout can now say why, which matters because it
turns the CI failure into a red loop that runs locally in 0.15 s.

Typer builds its own rich `Console` for the help screen. `typer.rich_utils.FORCE_TERMINAL` is
`True` whenever `GITHUB_ACTIONS`, `FORCE_COLOR` or `PY_COLORS` is set, so on Actions the console
believes it is attached to a terminal even though stdout is a pipe. `ci.yml` also exports
`TERM: dumb`. rich's `Console.size` checks `is_dumb_terminal` (a terminal whose `TERM` is `dumb`
or `unknown`) **before** it looks at `COLUMNS`, and for a dumb terminal it returns a hardcoded
80 by 25. So `COLUMNS=200` is read by nobody: not the one `ci.yml` exports for the job, not the
one the test hands `CliRunner` through `env=`.

Measured on this checkout:

| where | `FORCE_TERMINAL` | widest help line | `newest run under ./runs` present |
|---|---|---|---|
| local, `COLUMNS=200` | `None` | 200 | yes |
| local, `COLUMNS=100` | `None` | 100 | yes |
| local, `COLUMNS=80` | `None` | 80 | **no** |
| `GITHUB_ACTIONS=true`, `COLUMNS=200` | `True` | **80** | **no** |

The last row is CI. Running the three CLI modules with the job's exact environment reproduces
the failure character for character, including the box in the assertion message:

```
GITHUB_ACTIONS=true NO_COLOR=1 TERM=dumb COLUMNS=200 \
  uv run pytest tests/test_cli_build.py tests/test_cli_render.py tests/test_cli_query.py -q -k help
# 1 failed, 2 passed
# tests/test_cli_render.py:221: AssertionError
# │   run   <directory>  The run to draw into. Defaults to the newest run     │
# │                      under ./runs.                                        │
```

Note which way the clamp runs: `TERM: dumb` is not innocent bystander here, it is what triggers
the 80-column floor under Actions. Widening the environment cannot fix this, which is the whole
reason the fix has to stop caring about width.

### The comments in the tests now say something untrue

`tests/test_cli_build.py:43-47` and the docstring at `tests/test_cli_build.py:259-263` both
claim the test asks for "a terminal wide enough not to wrap an option name". It asks; nothing
answers. Those two comments are part of what has to change, or the next reader inherits the same
wrong model.

### Baseline, so the fix is measured against something

`uv run ruff check .`, `uv run ruff format --check .` and `uv run pyright` are all clean.
`uv run pytest -m "not paste and not assets"` is 1429 passed, 22 deselected, 24 s. Green locally
only because `GITHUB_ACTIONS` is unset here.

## End state

- `tests/conftest.py` exports `help_text(captured: str) -> str` and `PLAIN_HELP_ENV`, and they
  exist nowhere else in `tests/`.
- Every help-reading assertion in `tests/test_cli_build.py`, `tests/test_cli_render.py` and
  `tests/test_cli_query.py` asserts against `help_text(...)`, never against raw stdout and never
  against ANSI-stripped-but-still-wrapped stdout.
- `PLAIN_HELP_ENV` no longer sets `COLUMNS`. It keeps `NO_COLOR` and `TERM`, which still earn
  their place: with them the help arrives with zero escape sequences, without them it arrives
  with 92.
- The fast lane passes at `COLUMNS=80`, at `COLUMNS=200`, and under the job environment CI
  actually uses (`GITHUB_ACTIONS=true NO_COLOR=1 TERM=dumb COLUMNS=200`).
- `docs/work/p2.md`'s Ledger carries one dated line saying the help tests no longer depend on
  terminal width, naming the mechanism, so the fourth recurrence has somewhere to have been
  prevented.
- `src/baumeister/cli.py`, `.github/workflows/`, `renderer/`, `fixtures/` and `paste.yml` are
  byte-for-byte unchanged.

## Not doing

- **Not changing any help string in `src/baumeister/cli.py`.** The sentence the test hunts for is
  correct user-facing prose. Shortening it so a row fits in 80 columns would be letting a test
  write the product's copy, and the next sentence that grows would break the same way.
- **Not touching `.github/workflows/ci.yml`.** The launch note fences it out, and the measurement
  above shows why it would not help: the `COLUMNS` the job exports never reaches the console.
  `NO_COLOR`, `TERM` and `COLUMNS` stay exactly as they are in all three jobs.
- **Not removing `PLAIN_HELP_ENV` entirely.** Colour is still real, still 92 escape sequences,
  and the normaliser is cheaper to trust when the input is already plain.
- **Not asserting on the box, the column layout or the row order.** Collapsing the box to spaces
  means two adjacent cells in a rich table can end up separated by a single space. Every current
  assertion is a substring of one cell, so nothing false can pass; a future test that wants to
  assert "this option and that description are on the same row" cannot use this helper, and
  should not, because that is formatting again.
- **Not golden-filing the help output.** A golden of the whole screen is the same fragility with
  a bigger diff.
- **Not touching P2 step 9's gate fixtures or the pending defect hunt.** Unrelated, and the hunt
  is the owner's.
- **Not editing `docs/work/p1.md:188`.** It is history: it records where the owed line went, and
  it went where it says. The new ruling belongs in the live work order's Ledger.

## Approach

The strategy is to stop asserting against a rendering and start asserting against text. One
function does it, in one place, and every help test calls it.

```python
HELP_NOISE: Final = re.compile(r"\x1b\[[0-9;]*[A-Za-z]|[─-╿]")


def help_text(captured: str) -> str:
    """The help as words: no escape codes, no box, no line breaks, one space between things."""
    return " ".join(HELP_NOISE.sub(" ", captured).split())
```

Three things carry the decision, and each is deliberate:

- **One alternation, not two passes.** The escape-code half is the existing `ANSI` pattern,
  unchanged. The second half is the whole Unicode box-drawing block, `U+2500` to `U+257F`, which
  covers every border style rich can pick (rounded, heavy, double, the table separators) rather
  than the four corners this particular box happens to use today. If typer's theme changes, the
  helper does not.
- **Substitute a space, not the empty string.** A box character sits directly against a cell's
  text on both sides. Deleting it can glue the end of one cell to the start of the next; replacing
  it cannot.
- **`" ".join(text.split())`, not `re.sub(r"\s+", " ", text)`.** `str.split()` with no argument
  splits on every kind of whitespace including the newline and drops the leading and trailing run,
  so the result is one line with no edges to reason about.

The seam is `tests/conftest.py`. That is where shared test vocabulary already lives in this repo
and where the other modules already import from (`from conftest import FakeRenderer` at
`tests/test_cli_build.py:27` and `tests/test_cli_render.py:22`), so the import path is proven to
resolve for both pytest and pyright strict. A new `tests/help_text.py` would be a tidier home for
a pure text helper, but it is an unproven import path for a fix whose whole job is to make `main`
green, and conftest is the one place all three modules can reach without adding a package.

`PLAIN_HELP_ENV` moves to conftest with it and loses `COLUMNS`. That removal is load-bearing
rather than tidiness: while the dict pins `COLUMNS=200`, `CliRunner`'s `env=` overlay wins over
the ambient environment, so running the suite at `COLUMNS=80` proves nothing at all. Drop it and
the ambient width reaches the console, and the two-width proof the launch note asks for becomes a
real experiment.

## Deviations from the decisions doc

There is no decisions doc for this work. The launch note is the binding input, and the plan
follows it. Two places where the plan is more specific than the note, both recorded so the note's
author can see what was decided in their name:

- **The note says to prove it at `COLUMNS=80` and `COLUMNS=200`.** The plan keeps both and adds a
  third run under the job environment CI actually uses
  (`GITHUB_ACTIONS=true NO_COLOR=1 TERM=dumb COLUMNS=200`). Reason: that is the only configuration
  that reproduces the red, because typer forces a terminal on Actions and rich then clamps a dumb
  terminal to 80 before it ever reads `COLUMNS`. A fix proved only at 80 and 200 would be proved
  against a narrower environment than the one that broke.
- **The note says "keep `PLAIN_HELP_ENV` only if it still earns its place for colour".** It does,
  measured: 0 escape sequences with it, 92 without. It is kept, minus `COLUMNS`.

## Decisions made during planning

This run is non-interactive, so these were settled here rather than asked.

- **D1 · The helper lives in `tests/conftest.py`, not a new `tests/help_text.py`.** Both modules
  that need it already import from conftest, so the import path is proven under pytest and under
  pyright strict. A new module is cleaner in the abstract and can be lifted out later; it is not
  worth an unproven import path on a fix whose job is to un-red `main`.
- **D2 · `PLAIN_HELP_ENV` loses `COLUMNS` and keeps `NO_COLOR` and `TERM`.** Keeping `COLUMNS`
  would make the two-width proof vacuous, because `CliRunner`'s `env=` beats the ambient
  environment. `NO_COLOR` and `TERM` measurably still suppress 92 escape sequences.
- **D3 · The helper takes a `str`, not a `Result`.** Conftest stays free of a typer import, and
  the call site reads `help_text(invoke("--help", env=PLAIN_HELP_ENV).stdout)`, which says out
  loud that it is normalising captured output.
- **D4 · The whole `U+2500`-`U+257F` block is stripped, not the specific glyphs rich draws
  today.** One character class instead of a list that goes stale when a theme changes.
- **D5 · The ledger line goes in `docs/work/p2.md` only.** `docs/work/p1.md:188` is a record of
  where the owed line went, and it is still accurate. The live work order is where a future
  reader looks.
- **D6 · One phase, one mission.** The write set is six files with one idea in them, and splitting
  it would leave `main` red between halves.

## Phase 1: Read the help as words

The whole fix. It comes first because it is the only phase: `main` is red, and every change here
serves one assertion shape landing in one commit.

### Changes

#### The shared normaliser

**File**: `tests/conftest.py`
**Change**: Add `HELP_NOISE`, `help_text` and `PLAIN_HELP_ENV` beside the other module-level test
vocabulary (near `FIXTURES`/`GOLDENS`/`GOLDEN_SEED`, `tests/conftest.py:43-46`). `re` joins the
import block at the top. The docstrings carry why, because this is the third recurrence and the
next reader needs to know not to "fix" it by widening something.

```python
HELP_NOISE: Final = re.compile(r"\x1b\[[0-9;]*[A-Za-z]|[─-╿]")
"""Rich's colour codes and the box it draws the help in, neither of which is the help."""

PLAIN_HELP_ENV: Final = {"NO_COLOR": "1", "TERM": "dumb"}
"""A terminal plain enough not to colour the help. Deliberately says nothing about width.

Width is not ours to set. Typer forces a terminal whenever GITHUB_ACTIONS is set, and rich clamps
a terminal whose TERM is dumb to 80 columns before it ever reads COLUMNS, so neither the COLUMNS
ci.yml exports nor one passed through CliRunner's env= reaches the console that draws the help.
Pinning it here would also hide the ambient width from the suite, which is what the two-width run
in the plan's validation commands exists to exercise.
"""


def help_text(captured: str) -> str:
    """Captured help as one line of words, so a phrase split by wrapping still reads as itself.

    Assert against this, never against raw stdout: a help test that can be broken by the width of
    the terminal has broken three times already.
    """
    return " ".join(HELP_NOISE.sub(" ", captured).split())
```

#### The build help test

**File**: `tests/test_cli_build.py`
**Change**: Delete `ANSI` and `PLAIN_HELP_ENV` (lines 40-47) and the now-unused `import re`
(line 1). Import `PLAIN_HELP_ENV` and `help_text` on the existing `from conftest import
FakeRenderer` line (line 27). In `test_the_help_lists_every_option` (line 258), assert through
the helper and rewrite the docstring, which currently promises a wide terminal the test cannot
obtain.

```python
def test_the_help_lists_every_option() -> None:
    """Reads the help text rather than the formatting.

    The help stays rich, because that is what a person sees. The test reads it as one line of
    words, so neither colour nor a wrap can hide an option name.
    """
    result = invoke("--help", env=PLAIN_HELP_ENV)

    assert result.exit_code == 0
    text = help_text(result.stdout)
    for option in ("--seed", "--prompt", "--style", "--runs"):
        assert option in text, text
```

#### The render help test

**File**: `tests/test_cli_render.py`
**Change**: Delete `ANSI` and `PLAIN_HELP_ENV` (lines 26-27) and the now-unused `import re`
(line 10); extend the `from conftest import FakeRenderer` line (line 22). Both assertions in
`test_the_help_names_the_run_argument_and_the_views_option` (line 214) go through `help_text`.
This is the test CI fails on, and `newest run under ./runs` stays exactly as written: the point
is that the assertion survives the wrap, not that it is weakened to survive it.

#### The query help tests

**File**: `tests/test_cli_query.py`
**Change**: Delete `ANSI` and `PLAIN_HELP_ENV` (lines 22-25) and the now-unused `import re`
(line 8); add `from conftest import PLAIN_HELP_ENV, help_text`, which this module does not have
yet. All three `ANSI.sub` call sites in `test_the_help_lists_the_three_commands_and_their_options`
(lines 177 and 186) become `help_text`.

#### The ledger

**File**: `docs/work/p2.md`
**Change**: One dated line at the top of the Ledger (newest first, matching the two 2026-09-19
lines already there). It records the ruling, the mechanism, and what is no longer relied on, so
the fourth recurrence has somewhere it should have been stopped.

> - 2026-09-19 The help tests no longer depend on terminal width, which had broken them three
>   times: the owed P1 line on `tests/test_cli_build.py`, the `ci.yml` line about exporting a
>   plain terminal, and `tests/test_cli_render.py` going red on `main` at 14091fe. The width was
>   never ours to set. Typer forces a terminal whenever `GITHUB_ACTIONS` is set, and rich clamps
>   a terminal whose `TERM` is `dumb` to 80 columns before it reads `COLUMNS`, so neither the
>   `COLUMNS` `ci.yml` exports nor the one the tests pass through `CliRunner` reaches the console
>   that draws the help. Ruling: every help assertion reads the output through
>   `help_text` in `tests/conftest.py`, which strips the escape codes and the box and folds the
>   whole screen into one line. `PLAIN_HELP_ENV` survives for colour only and no longer names
>   `COLUMNS`. `ci.yml` is unchanged. A help test that reads a wrap, a colour or a box is a bug
>   in the test.

### Success criteria

Automated (each line is something an agent can run, with the result it expects):

- [x] `uv run ruff check .` passes, in particular with no `F401` for `re` in the three CLI modules
- [x] `uv run ruff format --check .` passes
- [x] `uv run pyright` reports 0 errors, 0 warnings
- [x] `GITHUB_ACTIONS=true NO_COLOR=1 TERM=dumb COLUMNS=200 uv run pytest -m "not paste and not assets" -q` passes; this is the exact CI job environment and is red before the change
- [x] `COLUMNS=80 uv run pytest -m "not paste and not assets" -q` passes
- [x] `COLUMNS=200 uv run pytest -m "not paste and not assets" -q` passes
- [x] `grep -rn --include=*.py "ANSI\|PLAIN_HELP_ENV" tests/` finds `PLAIN_HELP_ENV` defined once in
      `tests/conftest.py` plus its imports and uses, and finds no `ANSI` anywhere
- [x] `grep -rn --include=*.py "COLUMNS" tests/` finds nothing
- [x] `git diff --name-only` names only `tests/conftest.py`, the three `tests/test_cli_*.py`
      modules and `docs/work/p2.md`
- [x] `git diff -- src/ .github/ renderer/ fixtures/` is empty

Manual (needs a human or a browser):

- [ ] `uv run baumeister render --help` in a real terminal still draws the rich box, in colour,
      with the Arguments and Options panels intact. The fix is in the tests; the screen a person
      sees does not change.

### Missions

- M1 · the help read as words
  class: specified · deterministic
  taste: low · difficulty: low
  writes: `tests/conftest.py`, `tests/test_cli_build.py`, `tests/test_cli_render.py`,
  `tests/test_cli_query.py`, `docs/work/p2.md`
  pattern: `tests/conftest.py:43-46` for where module-level test vocabulary sits and how it is
  documented; `tests/test_cli_build.py:27` for the `from conftest import ...` shape the other
  modules already use; `tests/test_cli_build.py:258-270` for the help test shape being replaced
  forbid: no edit to any help string, docstring or option description in `src/baumeister/`; no
  edit to `.github/workflows/` (`ci.yml` and `paste.yml` both), `renderer/`, `fixtures/`,
  `scripts/` or `pyproject.toml`; no weakening of an assertion (`newest run under ./runs`,
  `[run]`, `--views`, `--seed`, `--prompt`, `--style`, `--runs`, `--level`, `--view`, `plan`,
  `stats`, `block` all stay exactly as written); no `COLUMNS` anywhere under `tests/`; no second
  copy of the normaliser; no golden file of help output; no new test module
  stop: Phase 1 Automated criteria
  depends on: none

## Validation Commands

In order, fastest first. No production build is configured for this repo, so there is no
expensive final gate to run; the widths are the gate here.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `GITHUB_ACTIONS=true NO_COLOR=1 TERM=dumb COLUMNS=200 uv run pytest tests/test_cli_build.py tests/test_cli_render.py tests/test_cli_query.py -q`
  (the three changed modules under the exact job environment of GitHub Actions run 35470654399;
  this is the red loop and it must go green)
- `COLUMNS=80 uv run pytest -m "not paste and not assets" -q` (the fast lane at the width that
  splits the sentence; about 25 s)
- `COLUMNS=200 uv run pytest -m "not paste and not assets" -q` (the same lane wide; a fix that
  only passes at one width has not fixed anything)
- `GITHUB_ACTIONS=true NO_COLOR=1 TERM=dumb COLUMNS=200 uv run pytest -m "not paste and not assets" -q`
  (the whole fast lane as CI runs it, in case anything outside the three modules reads a console)

Not run, and why: `uv run pytest -m paste` is omitted because nothing here touches the registry,
the finalizer, the schematic writer or delivery, and no file outside `tests/` and `docs/` changes
at all. `uv run pytest -m assets` and `uv run pytest -m render` are omitted for the same reason:
no asset cache, no version pin and no Node code is involved. `cd renderer && npm test` is omitted
because `renderer/` is outside the write set. `uv run pytest` unqualified is never run: it pulls
in the paste lane and turns a seconds-long gate into a multi-minute one.

## Testing

The tests are the subject, not the instrument, so there is no new test file. The four existing
help tests keep their names, their scope and every phrase they assert; only what they assert
against changes. Their seam is `tests/conftest.py`, alongside `golden`, `FakeRenderer` and the
other shared test vocabulary.

The real check is the matrix, because a single run at a single width is exactly the trap that
produced three recurrences. The three width runs above are the test of the fix, and the
`GITHUB_ACTIONS=true` one is the regression test for this specific red: it fails on `113dac7`
and must pass afterwards.

Prior art for reading captured CLI output rather than its formatting: `refused()` in
`tests/test_cli_query.py:40` and the `printed` helpers in `tests/test_cli_build.py:74`, both of
which already reduce a screen to the thing being asserted.

## Migration notes

None. No data, no config, no rollout order. Rollback is `git revert` of the single commit; it
restores a red `main`.

## Manual test steps

1. `uv run baumeister render --help` in your own terminal. The rounded box, the Arguments panel
   and the Options panel are all still there, still coloured. Nothing about the help a person
   reads has changed.
2. Narrow the terminal to about 60 columns and run it again. The Arguments row wraps, as it
   always did. That is the state the tests used to call a failure and now do not.
3. Read the new Ledger line in `docs/work/p2.md` and check it says what you would want to read in
   six months, when a fourth help test is being written.

## Status notes

- 2026-09-19 Approved without a review round: this ran as the `plan` phase of the Factory run
  `p2-help-width`, which is non-interactive. Every call the procedure would have asked about is
  recorded under "Decisions made during planning", and the launch note's two amendments are under
  "Deviations from the decisions doc". The red loop and the fix were both reproduced on this
  checkout at `113dac7` before the plan was written, so no open question survives into it.
