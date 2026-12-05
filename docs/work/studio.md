# Studio work order

Route through the Studio branch of the roadmap. Each step is one Factory run
and one commit, except the gate, which the driving session runs by hand on
buildbox and whose commit records the result. Thinnest path first: the index
that knows where every run is, the server over it, then the page, then the
review desk, the viewer and remix side by side, then the record. Studio
generates nothing and touches no part of the pipeline that makes a build.

Decisions are in `docs/decisions/2026-11-29-studio.md` (D1 to D15), bound to
every Studio Factory run. Rulings settled while the branch runs go in the
Ledger at the bottom.

## Status

| # | Step | Status | Run slug | Commit |
|---|---|---|---|---|
| 1 | The index | landed | studio-s01-index | f5a4ca0 |
| 2 | The server | landed | t3/studio-server-resilience (Sol) | c46d233 |
| 3 | The gallery and the run page | landed | t3/studio-gallery-run-fixes (Sol) | e199f16 |
| 4 | The review desk | landed | t3/studio-recheck-fixes (Sol) | 89432d3 |
| 5 | The 3D viewer | landed | t3/studio-recheck-fixes (Sol) | 89432d3 |
| 6 | Remix | landed (engine 8d06ea2, page 89432d3) | t3/studio-recheck-fixes (Sol) | 89432d3 |
| 7 | Gate record | passed 2026-12-04, the owner's click-through | t3/studio-makeover-fixes (Sol) | 885990c |

Status is one of todo, running, landed, blocked.

Dependencies: 1 before 2, 2 before 3. The owner's reaction to 3's look (D13)
is a hard gate in front of 4 and 5, not in front of 6's skill half. 4, 5 and
6 need 3 and run side by side; their write sets meet only in the page's
routing, which the plans name. 7 last.

## Steps

1. **The index.** D2, D3, D5. Every `baumeister build` records its runs root
   in one per-user list under the user's data directory, written once per
   root and never per run. `baumeister ui import <dir>` adds an existing root
   or a benchmark results tree. A SQLite index is built from the listed
   roots and nothing else, and a rebuild from scratch gives the same index:
   prompt, style, seed, drop, timestamps, harness, parent, iteration count,
   lint summary, and the owner's marks read back from the run directory's
   sidecar (D5; its name and shape are this step's to fix and document). A
   benchmark set is a collection: its runs carry the set, the arm and the
   prompt id, and the judge's line scores are read as they are stored. Runs
   under manifest schemas 1 and 2 both index. A root or run that is gone
   drops off at the next rebuild. Done when tests over a fixture tree (two
   plain roots, one benchmark set with a judge result, one run with a
   sidecar, one deleted run) show the rebuild is deterministic, the marks
   survive it, the set reads as a collection, and the fast suite passes.

2. **The server.** D7, D10. `baumeister ui` serves, from
   `src/baumeister/studio/` and the standard library only: a JSON API over
   the index (the gallery with its filters, one run with its iterations,
   renders, blueprint, lint and schematic, collections), confined file
   serving for the run files, writes for the owner's marks and for picks
   (D8: left, right or tie, with a note, saved with the pair in a documented
   form), and the built page when it exists. Local only by default; `--host`
   and `--port` open it to a tailnet. A write lands only in a run directory's
   sidecar or the picks file, never anywhere else. Done when API tests cover
   every route, path traversal and writes outside a run are refused, the
   picks form is documented in `docs/11-studio-and-live.md`, and the fast
   suite passes.

3. **The gallery and the run page.** D6, D12, D13. `studio/`: React with
   Vite, built to static files the server serves, so running Studio needs no
   Node. The gallery: a dense, dark, image-first grid, `iso_045` on each card
   cycling the four rotations on hover, a slim filter bar (set, arm, prompt,
   tag, favorites). The run page: the large picture first, then iterations,
   blueprint and lint in tabs, the schematic to download. The `studio`
   pytest lane (D12) starts here: Playwright against the fixture tree of
   step 1, loading the built page and clicking through the gallery and one
   run; it skips with a message naming what is missing and fails instead
   under its require variable. `.factory/config.json` links and installs
   `studio/node_modules` like the renderer's. Fable makes the visual design
   pass; Opus implements. Parks after landing for the owner's reaction to
   screenshots of the gallery and a run page (D13). Done when the lane
   passes, the fast suite passes and stays free of Node, and the owner has
   reacted.

4. **The review desk.** D1, D5, D8. Favorite, tags and a free note on a run,
   written through the server into the sidecar and shown in the gallery's
   filters. Side by side: any two runs, or two prompts' runs from two
   collections, with three buttons (left better, right better, tie) and a
   note. No rubric scoring. Done when the studio lane marks a run, picks a
   pair, rebuilds the index and finds both, and the fast suite passes.

5. **The 3D viewer.** D6, D9. On the run page, deepslate in the browser over
   the finalized grid, with textures from the asset cache of the machine
   running Studio, served by the server and never committed (ADR-013). The
   renderer's resource loading (`renderer/src/resources.ts`) is shared, not
   copied, so a block looks the same as in the critique renders; separating
   it from `node:fs` must leave the render lane passing. Orbit, zoom and pan,
   and a floor slider that cuts the build away from the top. Without a
   cache, the viewer names `baumeister assets fetch` and the static renders
   still show. Done when the studio lane finds the canvas drew pixels for a
   fixture run, `uv run pytest -m render` passes, and the fast suite passes.

6. **Remix.** D4. A short remix procedure in `skills/baumeister/SKILL.md`
   (written per `writing-for-agents`): start from the parent run's blueprint
   and prompt, apply the requested change, build, and record the parent in
   the child's manifest through the existing `parent` field. The run page
   shows a remix command to copy, with the parent's path and a prompt
   placeholder, and the run's parent and children. Done when a test shows a
   build given a parent records it, the index links parent and child, the
   studio lane copies the command from a fixture run, and the fast suite
   passes.

7. **Gate record.** By hand on buildbox. Import the old roots (`~/sealed/...`,
   the repo's `runs/`, the benchmark results trees, any worktree runs worth
   keeping), install the user service so Studio is always at
   `http://buildbox:<port>`, run one remix through Claude Code from a copied
   command, then the owner clicks through D11 from the Mac and rules. The
   roadmap's Studio section gets its closing paragraph and `AGENTS.md` its
   line. Done when Results holds the verdict and the owed list.

## Results

Recorded as the steps land.

- **Step 1, the index** (`f5a4ca0`, Factory `studio-s01-index`, $9.42).
  `src/baumeister/studio/` holds the roots list, the marks sidecar
  (`marks.json`), benchmark sets as collections and the SQLite index;
  `baumeister ui import` and `baumeister ui rebuild` drive it, documented in
  `docs/11-studio-and-live.md`. Review and validation fixed eleven
  robustness faults (unreadable or non-UTF-8 files, oversized seeds) and a
  test that wrote the real roots list.
- **Step 2, the server** (`c46d233`, GPT 6.2 Sol: build, review, two fix
  rounds, re-check). `baumeister ui` (or `ui serve`) serves a stdlib JSON
  API over the index, confined run files, marks into `marks.json` and picks
  into `picks.json` in the data directory, and the page from
  `src/baumeister/studio/web/` when built. It answers only expected hosts,
  refuses cross-origin writes, verifies a pick's build fingerprints against
  the live manifests, refreshes the index every 30 seconds on a background
  worker, and serializes rebuilds and pick writes with file locks.
- **Step 3, the gallery and the run page** (`e199f16`, GPT 6.2 Sol: design
  pass, build, review, one fix round). React and Vite in `studio/`, built
  into `src/baumeister/studio/web/` and committed, so `baumeister ui` needs
  no Node (checked from an installed wheel). Design on record in
  `docs/plans/2026-11-30-studio-s03-design.md`. The `studio` lane drives
  Chromium through the gallery, hover rotation, filters, a run's views and
  tabs, copy over plain HTTP and a malformed lint report; the fast suite
  now excludes it with `and not studio`. Screenshots for the look
  checkpoint were taken against 36 real runs.
- **Step 6, engine and skill half** (`8d06ea2`, GPT 6.2 Sol: build, review,
  one fix round). `baumeister build --parent <run>` records `parent`,
  `parent_fingerprint` and `parent_prompt` in the child's manifest (schema
  stays 1), checked before any build work. Run detail carries `parent_run`,
  `children` and a `remix_command` (null with a reason when no blueprint can
  be read); cycles are dropped. The product skill has a remix branch. The
  page half landed with steps 4 and 5; the live Claude Code paste-through
  is the gate's.
- **Steps 4, 5 and the page half of 6** (`89432d3`, GPT 6.2 Sol: two
  parallel builds, two reviews, a merge and fix round, a re-check and its
  fix round). Marks are partial writes merged under a lock in the run's
  `marks.json`; side by side picks any two runs or two collections by
  prompt id, with verdicts enabled only once both images loaded and a
  build fingerprint (manifest plus every iteration render's path, size and
  mtime) checked live at pick time; picks are idempotent and their history
  shows ok, gone or replaced. The 3D viewer reads `final.schem` through
  the existing reader, shares `renderer/src/resources.ts` with the
  renderer (critique renders byte-identical to before), loads lazily, uses
  the run's own drop's cache, and its floor slider matches `cut_y`; a
  solid 100-cube build opens in about 2 s with layer moves near 50 ms. The
  run page shows the remix command and lineage.

- **Step 7, the gate, set up on 2026-12-04** (verdict owed to the owner).
  Fifteen roots are listed: the repo's `runs/` and `benchmarks/results`,
  the eleven `~/sealed` session roots, the p4-s07 OpenCode root and the new
  `~/Projects/baumeister-builds/runs`; worktree copies of the results trees
  and their scratch `runs/` were left out as duplicates. The index holds
  137 runs in 4 collections. Studio runs as the user service
  `baumeister-studio.service` (buildbox setup, not repository code), bound to
  the tailnet address on port 8765, so the owner opens
  `http://buildbox:8765/`. One remix ran through Claude Code from the command
  copied off the P4 `stone-cottage` run page ("make it look older and
  weathered, and add a second floor"), in `~/Projects/baumeister-builds`
  after `baumeister init --claude`: eight builds, each recording the
  parent, all shown under it after a rebuild; the session delivered build
  6, lint-clean, critic 29 of 40. CI on `9af60f5` passed every job,
  including the new Studio browser job.

- **The makeover** (`6278308` and `885990c`, GPT 6.2 Sol: a build, a
  review, a fix round). After his first click-through the owner asked for a
  complete UI and UX makeover, researched on Mobbin; the plan is
  `docs/plans/2026-12-04-studio-makeover.md`. A sidebar shell with the
  collections, a date-grouped gallery with three densities, a run page with
  a dark stage, a floating view bar and an inspector, a floating floor
  panel in 3D, compare with a floating verdict bar, picks grouped by day,
  keyboard paging and picks, Inter bundled for offline use. Frontend only;
  the browser lane grew to 26 tests and passed three times in a row, the
  fast suite 5573.

**Passed 2026-12-04 by the owner's click-through (D11).** He looked
through the made-over Studio on `http://buildbox:8765/` and ruled it:
"looks great approved". Every registered run is in the gallery with the
benchmark sets as collections, any run opens to its renders, blueprint,
lint and schematic and turns in 3D with a floor slider, the remix from the
P4 stone cottage shows its eight children under it, and marks survive an
index rebuild (the browser lane's rebuild test).

Left open, none of it blocking: a preference to switch off the one-key
shortcuts for voice input (review F3); the gallery's remix badge counts
raw parent paths, so it can miss a child whose parent moved, while the run
page resolves lineage (review F7); the renderer's npm audit lists nine
install-time advisories in `tar` through `gl`.

