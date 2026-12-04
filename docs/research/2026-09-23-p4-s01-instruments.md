---
type: research
title: The instrument pass, where the two frames live and what the reference still owes
date: 2026-09-23
status: complete
phase: P4
slice: p4-s01
upstream:
  - docs/work/p4.md
  - docs/decisions/2026-09-22-p4-skill.md
  - docs/validations/2026-09-20-p3-s13-gate.md
  - docs/work/p3.md
tags: [research, query, lint, reference, build-space]
---

# Research: the instrument pass, where the two frames live and what the reference still owes

Step 1 asks for three things the P3 gate author paid turns for (D11): `query stats` printing the
offset between the blueprint's frame and build space, every lint location printing both frames,
and the reference stating the free render scale plus the owed honesty line about what writes
outside its region. All three are small. The offset already exists on disk: the schematic writer
stores the blueprint's minimum corner as the `.schem` `Offset`, and for the gate cottage that is
`(-3, -1, -3)`, the negative of the author's hand-derived `build = mine + (3, 1, 3)`. It is only
dropped on the way in, by `read_run`. The surprise is on the reference side: a scale paragraph
already exists and gives the opposite advice ("keep the ground tight"), so the new sentence
amends it and does not add a second one.

**Commit**: `bc402ae` on `main`

## Question

As given (step 1 of `docs/work/p4.md`): `query stats` prints the offset between the blueprint's
origin and build space; every lint location prints both frames; the reference's Conventions gain
the render scale sentence (under 21 blocks on the longest side, ground costs nothing) and any
honesty line the P3 ledger still lists as owed against `reference/layout.py`. Done when `query
stats` on the gate cottage prints the offset the author derived by hand, a lint finding on the
P2 defect twin prints both coordinates, the reference regenerates with the sentence, and the fast
suite passes.

Sharper form researched: where is the blueprint's frame known, and where is it lost, on each of
the paths that print coordinates (`build`, `lint --run`, `query stats`); what exactly does each
path print today; what text does the reference hold now; and which tests pin the formats a change
would move.

## Summary

- **F1** The offset is already persisted. The writer stores the placed cells' minimum corner, in
  the blueprint's frame, as the Sponge `Offset` (`src/baumeister/schematic/writer.py:89`), and the
  reader parses it into `Schematic.offset` (`src/baumeister/schematic/reader.py:56`, `:109`,
  `:144`). On the gate cottage run `runs/20260921-111701-cottage/final.schem` it reads
  `Cell(x=-3, y=-1, z=-3)`, so build = blueprint minus Offset = blueprint + (3, 1, 3), the
  author's number exactly. No new artifact is needed.
- **F2** `read_run` drops it. It rebuilds the grid from `schematic.blocks` in the file's own frame
  and keeps only `path` and `grid` (`src/baumeister/query/source.py:20-29`, `:44-53`). Every
  `query` subcommand and `lint --run` go through it (`src/baumeister/cli.py:243`, `:252`, `:266`,
  `:292`). Carrying `offset` on `RunSource` is the one seam change both instruments need on the
  run-directory path.
- **F3** The in-memory path already has the frame. `build` lints the finalized grid while it is
  still in the blueprint's frame (`src/baumeister/pipeline.py:159`), and lint converts to build
  space at one seam, `checks.build` / `checks.world`, from `grid.bounds().min`
  (`src/baumeister/lint/checks.py:118-125`, stated as the package rule at
  `src/baumeister/lint/__init__.py:11-12`). On the `lint --run` path the grid comes from the
  schematic, its minimum is (0, 0, 0), and the blueprint frame is gone unless it is handed in.
- **F4** There is a third derivation already. The raw share rebases events (blueprint frame) onto
  build space by taking the minimum corner of what the events left placed
  (`src/baumeister/lint/raw.py:50-55`, `:72-74`, `:117-122`). That is prior art for "the
  blueprint's origin", and a plan should reuse one definition rather than grow a fourth.
- **F5** Lint prints one frame. Text: `_where` formats `(x, y, z)  detail`
  (`src/baumeister/lint/text.py:89-90`); JSON: `Finding.as_dict` writes `x`, `y`, `z`, `detail`
  (`src/baumeister/lint/report.py:52-53`); a `Finding` holds one `cell` (`report.py:46`).
- **F6** The P2 defect twin has frames that differ on x and z: its placed minimum is
  `(-1, 0, -1)` (checked by running `fixtures/gate_p2_defects.py` at seed 0), so build is blueprint
  plus (1, 0, 1), and it produces findings on five checks (`floating_blocks (12, 13, 1)`, `floor_gaps
  (6, 5, 3)`, `unlit_rooms` and `sealed_rooms (3, 1, 3)`, thirteen `flat_walls`). It is a fair
  done-condition fixture; a zero offset would have made "both frames" print twin numbers.
- **F7** `query stats` prints no frame line today. `stats_answer` emits dimensions, blocks,
  levels, storeys, materials, top ten, orientations (`src/baumeister/query/answers.py:103-141`)
  and takes only a `Grid`, which in the query path is already build space.
- **F8** The scale paragraph exists and argues the other way: "Every picture of one build is
  drawn at one scale ... Keep the ground tight to what the building needs"
  (`src/baumeister/reference/layout.py:218-221`). The arithmetic is
  `min(max(1024 // longest, 8), 48)` (`src/baumeister/render/job.py:49`, `:57-58`, `:88`), so the
  cap holds for a longest side of 21 or less (1024 // 21 = 48, 1024 // 22 = 46). The work order
  says "under 21"; the honest boundary is "21 or fewer".
- **F9** The honesty line is still owed. The `region` bullet says "The call writes inside it and
  never outside it. The four roofs are the one exception" (`src/baumeister/reference/layout.py:329-331`).
  The P3 ledger's last count is fourteen techniques that reach by design and say how far
  (`docs/work/p3.md:412-415`, `:487-490`, `:548-551`); neither addendum commit touched this bullet.
- **F10** Two pinned tests constrain the printed shape: `tests/test_lint_sidecar.py:107-116` holds
  a location's keys to exactly `{x, y, z, detail}`, and `tests/test_cli_lint.py:137-149` takes the
  last parenthesised group on a lint line as the build-space cell for `query block`. So the
  blueprint frame goes before the build frame in text, or the parser moves with it.
- **F11** The build-space paragraph already tells the author the frames differ and gives a worked
  example with a pad at `y = -2` (`src/baumeister/reference/layout.py:212-217`), pinned by
  `tests/test_reference_conventions.py:60` (K9). It says nothing about where to read the offset,
  which is the natural place for one clause pointing at the new `query stats` line.

## Findings

### Where the offset is and where it is lost

- Blueprint coordinates can be negative; the gate cottage's terrain starts at `(-3, -1, -3)`
  (first line of `runs/20260921-111701-cottage/events.jsonl`, and `Grid.bounds()` over the
  finalized fixture gives `min=(-3, -1, -3), max=(15, 17, 13)`).
- `Grid.bounds()` is the inclusive corner of placed cells, air being absence
  (`src/baumeister/grid.py:47-60`, `:136-145`). The finalizer never places new cells
  (`src/baumeister/grid.py:121-134`), so bounds before and after finalizing agree.
- The writer keys cells from `bounds.min` (`src/baumeister/schematic/writer.py:52-62`) and writes
  `Offset = bounds.min` (`:89`). `Schematic.placed` applies it for a paste
  (`src/baumeister/schematic/reader.py:61-74`). So Offset is precisely "the blueprint coordinate
  of build-space (0, 0, 0)".
- `RunSource`'s docstring states the design deliberately: build space and the grid's coordinates
  are "the same numbers and nothing here converts between them"
  (`src/baumeister/query/source.py:22-26`), and it reads `blocks`, never `placed()`, to avoid the
  world frame (`:36-40`). Adding `offset` beside `grid` keeps that rule intact: the grid stays in
  build space, and the offset is a reported fact, not a conversion.
- The glossary defines build space as zero at the build's minimum corner and "not the world
  coordinates a blueprint writes at" (`docs/glossary.md:43-46`).

### `query stats`

- Output today on the gate cottage (run via `uv run baumeister query stats --run
  runs/20260921-111701-cottage`): a first line with the run path, then `dimensions  width 19,
  height 19, length 17`, `blocks      1800`, `levels ...`, storey and room rows, `materials   39`
  and the histogram. Rows are formatted by `_row(heading, value)`
  (`src/baumeister/query/answers.py:282`).
- `stats_answer(grid)` has no access to the offset (`answers.py:103`); the answers module is pure
  and says every coordinate it prints is build space (`answers.py:3-9`). The offset has to be
  passed in as a value, which keeps the module free of disk reads.
- A new row is one `_row` call, for example:
  `origin      build = blueprint + (3, 1, 3)`. The exact wording is the planner's; the done
  condition only needs `(3, 1, 3)` to appear, stated in the direction the author used. The raw
  Offset is the negative of that, so the sign is the one thing to get right.

### Lint

- The nine checks each take `(grid, frame, ...)` and emit build-space cells through
  `checks.build` (`src/baumeister/lint/checks.py:123-125`); `lint_build` computes
  `frame = grid.bounds()` once (`src/baumeister/lint/run.py:66`).
- Two entry points: `build` (`src/baumeister/pipeline.py:159-166`, prints one summary line via
  `summary`, which carries no locations: `src/baumeister/lint/text.py:38-45`) and `baumeister lint
  --run` (`src/baumeister/cli.py:292-299`, prints `lint_text`). Only `lint_text` and `lint.json`
  carry locations.
- On the `build` path `frame.min` is the blueprint offset. On the `lint --run` path it is (0, 0, 0),
  so the blueprint frame must come from the schematic's Offset (F2). A clean design threads one
  `origin: Cell` into `lint_build` (defaulting to `frame.min`, which is correct for the in-memory
  path) and lets the `--run` caller pass `source.offset`. Otherwise `lint --run` on a real run
  would print the two frames as equal and be quietly wrong.
- Current text on the twin, verbatim: `  floating_blocks     1 cell      (12, 13, 1)  1 cell`. With
  both frames, that finding is blueprint `(11, 13, 0)`.
- Raw findings are also locations (`src/baumeister/lint/text.py:79`) and come from
  `raw_share`, which already knows the events' origin (`src/baumeister/lint/raw.py:117-122`). "Every
  lint location" includes them.
- `lint.json` is read by tooling and pinned: `tests/test_lint_cottage.py` pins the gate cottage's
  numbers (P3 ledger, `docs/work/p3.md:612-620`), and `tests/test_lint_sidecar.py` and
  `tests/test_cli_lint.py` pin the JSON and text shapes. Adding keys to `Finding.as_dict` (say a
  `blueprint` object beside `x`, `y`, `z`) is additive; changing `x`, `y`, `z` is not. The JSON has
  `"schema": 1` at the top of the sidecar; whether an additive key bumps it is the planner's call.

### The reference

- Conventions prose is literal text in `src/baumeister/reference/layout.py` (the generator's
  layout, with sentences asserted one by one in `tests/test_reference_conventions.py`, e.g. K2 at
  `:32` and K9 at `:60`). `baumeister reference` writes `docs/api-reference.md` and `--check`
  compares it (`tests/test_cli_reference.py`, `tests/test_reference.py`). The budget is 24,000
  tokens against a last measured 19,873 (`docs/work/p3.md:589-598`), so two sentences are well
  inside it.
- Scale paragraph to amend: `layout.py:218-221`. Suggested substance: the same scale for every
  view, the cap of 48 reached at a longest side of 21 or less, so under that size ground and
  apron cost no detail at all, and past it each extra block of terrain shrinks every picture.
- Region bullet to correct: `layout.py:329-331`. The fourteen techniques named across the P3
  ledger as reaching outside their region by design: `framed_opening`, `window_row`,
  `wall_relief`, `plinth`, `lean_to`, `roof_trim`, `chimney`, `dormer`, `stairwell`, `hearth`,
  `light_rhythm`, `apron`, plus the four roofs; `furnish` does not reach. Each entry's own
  docstring already says how far (P3 ledger, `docs/work/p3.md:400-415`), so the Conventions
  sentence only has to stop claiming the roofs are the one exception and point at the entries.
  Whether it lists names or states the rule ("anything that dresses a region may reach around it
  and its entry says how far") is a budget and staleness call: a list rots as techniques are
  added; the rule does not.
- Build-space paragraph (`layout.py:212-217`) is where "`query stats` prints the offset" belongs,
  one clause, so an author who reads the reference knows the instrument exists.
- `docs/api-reference.md` is regenerated, not hand-edited. Step 3 moves its canonical output into
  `skills/baumeister/reference/`; step 1 should not anticipate that move.

### Tests a change moves

- `tests/goldens/hut_query_stats.txt` and `tests/goldens/gate_p1_query_stats.txt`, compared byte for
  byte by `tests/test_query_answers.py:115-119` and `tests/test_cli_query.py:62-74`. A new stats row
  changes both goldens. Measured: the hut's placed minimum is `(-1, 0, -2)` and the P1 gate's is
  `(0, 0, 0)`, so the hut golden gains a nonzero offset and the P1 golden a zero one, which
  covers both cases. The gate cottage needs its own assertion for `(3, 1, 3)`, reachable through
  the `run_directory` fixture with `cottage`.
- `tests/test_lint_sidecar.py:107-116` asserts `set(location) == {"x", "y", "z", "detail"}` and every
  number non-negative. An added key breaks the equality on purpose; the test is updated, and the
  blueprint numbers must not be held to the non-negative rule.
- `tests/test_cli_lint.py:137-149` parses a printed location with `rpartition("(")`, taking the last
  parenthesised group, and feeds it to `query block`. If the text prints two groups, the build-space
  one must be last, or the parser changes with it. Printing build space first and blueprint second
  breaks this test silently in the direction that matters (`query block` would be handed blueprint
  numbers).
- `tests/test_lint_checks.py:284-286`, `:381`, `:459`, `:475` and `tests/test_lint_raw.py:209` treat
  `finding.cell` as one build-space `Cell`. Keeping `cell` as it is and adding the second frame
  beside it leaves these alone.
- `tests/test_lint_cottage.py` pins the gate cottage's lint numbers; counts do not move, only the
  printed shape.
- `query block` stays build space only (`src/baumeister/cli.py:217-221`, `:256-267`, pinned by
  `tests/test_cli_query.py:160-172`).

## Modules and seams

- `src/baumeister/query/source.py`: `RunSource` gains `offset: Cell` from `schematic.offset`. The
  highest seam that serves both `query stats` and `lint --run` with one change.
- `src/baumeister/query/answers.py`: `stats_answer(grid, *, offset)` or equivalent; one new row.
  The module stays pure.
- `src/baumeister/lint/run.py`: `lint_build` gains an optional origin; defaults to
  `grid.bounds().min`, which is already right for `build`.
- `src/baumeister/lint/report.py`: `Finding` carries the blueprint cell (or the origin, and the
  cell is derived at format time); `as_dict` adds it.
- `src/baumeister/lint/text.py`: `_where` prints both. The raw section's `_where` call
  (`text.py:79`) comes along for free if `Finding` carries both.
- `src/baumeister/views/space.py:49-77`: `BuildSpace`, the same `± bounds.min` arithmetic a third
  time (used by view clipping, `views.json` and every `query` answer). Not a place to change; worth
  knowing that "the frame" has three helpers and all derive it from `grid.bounds()`.
- `src/baumeister/lint/raw.py`: its `_origin` (`:117-122`) is the second definition of the same
  number; the plan should state which one is authoritative on each path. On the `build` path both
  agree; on `lint --run` the schematic's Offset is authoritative and events may be absent.
- `src/baumeister/cli.py:292-299`: passes `source.offset` into lint.
- `src/baumeister/reference/layout.py:212-221`, `:329-331`: prose; regenerate
  `docs/api-reference.md`; extend `tests/test_reference_conventions.py` with rows for the new
  sentences in the file's existing `(label, regex)` shape.
- Out of the write set: the schematic writer and reader (unchanged; they already carry the
  number), delivery (ADR-003 untouched), the renderer, the view set (D11 keeps it), and
  `query block`, which keeps taking build-space coordinates (`answers.py:144`).

## Conventions to follow

- One frame converted once, at a named seam (`src/baumeister/lint/__init__.py:11-12`,
  `checks.py:118-125`). A second frame is printed, not computed with.
- `answers.py` returns values and reads no files (`src/baumeister/query/answers.py:3-9`); the CLI
  owns I/O (`src/baumeister/cli.py:243-299`).
- Query rows go through `_row` with the fixed-width heading (`answers.py:282`).
- Reference conventions are pinned one sentence per test row
  (`tests/test_reference_conventions.py:1`, `:32`, `:60`); the generator refuses stale output
  under `--check`.
- The fast suite is `uv run pytest -m "not paste and not assets and not render"`; `conftest.py`
  provides `fixture_grid` (blueprint frame, finalized, `tests/conftest.py:136-142`) and
  `run_directory` (a run on disk with `final.schem`, no renderer, `tests/conftest.py:145-162`).
  The latter is how a test reaches the `--run` path without Node, and it writes the schematic
  through `SchematicDelivery`, so its Offset is real.
- No comments unless the code cannot explain itself; plain prose, no em dashes.

## History (from docs/)

- `docs/decisions/2026-09-22-p4-skill.md` D11: the instrument pass fixes the offset and the scale
  sentence; the straight-on isos are left to the skill and the default view set is unchanged.
  Binds: do not touch `views/defaults.py`.
- `docs/validations/2026-09-20-p3-s13-gate.md:246-255`: the author's own words; asks for "a
  `--origin` line in `query stats`, or lint printing both coordinates". P4 took both.
- `docs/work/p3.md:412-415`, `:487-490`, `:548-551`: the owed honesty sentence, growing from four
  techniques to fourteen, still owed.
- `docs/research/2026-09-20-p3-s08-lint.md`: established that events are in the blueprint's frame
  and `final.schem` in build space, "one coordinate transform away"; still true, and the
  transform is the schematic's Offset.
- P2 D8 (via `docs/glossary.md:43-46`, `docs/12-rendering.md:142-145`): build space is the frame
  every view name and query coordinate uses. Unchanged; the blueprint frame is added as a second
  printed frame and never replaces it.

## Open questions

- For the planner: the exact wording and direction of the `query stats` row (the author thought in
  "build = mine + (3, 1, 3)"; printing it that way matches the done condition).
- For the planner: whether `lint.json` gains the blueprint cell per finding, and whether that
  additive key bumps the sidecar's `schema`. Both text and JSON are "every lint location".
- For the planner: whether the region sentence lists the fourteen names or states the rule; the
  rule is cheaper and does not rot.
- For the planner: the work order's "under 21 blocks" versus the arithmetic's "21 or fewer";
  the reference should state the true boundary.
- None of these is a taste call; no grill is needed.

## Follow-up 2026-09-23

The reference analyzer reported after the document was written. What it adds:

- The scale paragraph is pinned, and the pin moves. `tests/test_reference_conventions.py:55-59`
  (K8) matches `` `1024` divided by the longest side of its\s+bounding box ``, `floored at 8 pixels
  a block and capped at 48`, and a row that terrain costs the building detail (`:59`). Amending
  the paragraph to say ground is free at 21 or fewer means rewriting that last row, not adding
  beside it.
- No K-row pins the region sentence (`layout.py:329-331`). The honesty fix should add one, so the
  corrected claim cannot drift back.
- The diagram views scale by a different rule, `min(max(1600 // longest, 8), 32)`
  (`src/baumeister/views/diagram.py:46-49`, `:99-107`). The reference's sentence is about the
  textured renders only; the new sentence should not claim the flat plans share the 48 cap.
- `fixtures/gate_p2_house.py:28-29` states the twin's offset in its own docstring: build space is
  world plus (1, 0, 1), from the one-cell roof overhang. Confirms F6.
- `tests/test_gate_p2.py:1-9` forbids naming a defect's cell in that file. The both-frames
  assertion on the twin belongs in `tests/test_lint_twins.py` or `tests/test_cli_lint.py`, which
  already reach the twin's findings, not in the P2 gate test.
- The committed reference now has 38 entries (`docs/api-reference.md:10`); the last recorded
  measure was 19,873 tokens at 37 against the 24,000 budget, so the two sentences still fit.

## Status notes

- 2026-09-23 Follow-up added from the reference analyzer: K8 pins the scale paragraph, nothing
  pins the region sentence, and the twin's cell assertion belongs outside `test_gate_p2.py`.
