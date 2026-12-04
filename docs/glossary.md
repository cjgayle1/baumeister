# Glossary

Nouns the product and the codebase use, settled while grilling. One line
each; the owning document carries the detail.

- **Build**: the finalized grid plus the ordered placement events, the
  value a Delivery consumes. The grid is the truth for state, the events
  the truth for order. (ADR-003, P1 ledger)
- **Drop**: one Minecraft Java release, named by year and number (26.2),
  identified in code by one DataVersion constant. (ADR-015)
- **Paste lane**: the pytest marker `paste` and the tests under it that
  bring up the headless server fixture. Two tests per family: **T1**
  writer fidelity and **T2** finalizer correctness. (ADR-022)
- **Assets lane**: the pytest marker `assets` for tests that need the
  downloaded asset cache. (ADR-023)
- **Registry table**: the derived per-drop file committed under the package
  that the registry loads. (ADR-023)
- **Placement event**: one ordered record of a write to the grid, kept
  pre-finalize. (ADR-003)
- **BlockState**: the frozen value for one block state, name plus
  properties sorted by name, produced by the one parser and consumed by the
  one formatter. (P1 ledger)
- **Build context**: the `b` handed to a blueprint's `build(b)`; in P1 the
  raw verbs and the seeded generator. (P1 ledger)
- **Registry table**: see above; lives under `src/baumeister/data/`. (ADR-020, ADR-023)
- **View**: one named picture of a build, orthographic for every name in
  the grammar (`iso_045`, `top`, `cut_y05`, `sec_z07_s`, `elev_n`,
  `plan_y01`). Names are what the agent requests and what `views.json`
  lists. (P2 D7, D8)
- **Default set**: the views `build` renders without being asked: four
  iso, top, one cut per detected level, one section. (P2 D8)
- **Dollhouse cutaway**: a `cut_yNN` view, everything at or above y
  removed, seen from `iso_045`. (P2 D2)
- **Section**: a `sec_<axis>NN_<side>` view, one half of the build removed
  and the cut face seen straight on from the removed side. (P2 D2)
- **Level**: a storey, which is the floor a derived room stands on. The
  default set, `query plan --level N`, `query stats` and lint all read the
  same ones. A build with no enclosed air falls back to the headroom
  heuristic, a y where the count of solid cells with two air cells above is
  a local maximum above a threshold, which is the right answer for a
  courtyard, a bridge or a flat sheet. Counted from the lowest, one-based.
  (P2 D8, P3 D17)
- **Build space**: coordinates with zero at the build's minimum corner,
  the frame every view name is written in, every `query` coordinate is
  given and read in, and `views.json` records. Not the world coordinates a
  blueprint writes at; `query stats` prints the offset between the two on
  its `origin` row. (P2 D8, P4 D11)
- **Query**: the read-only text channel over a finished run: `query plan`,
  `query stats`, `query block x y z`, each defaulting to the newest run
  under `runs/` and reading `final.schem`. Starts no process and writes
  nothing. (P2 D5, D16)
- **Shown state**: a block name plus the properties that say which way it
  points: `facing`, `axis`, `face`, and `half` or `type` when the value is
  the top-or-bottom kind rather than a door's or a chest's. Written in
  block-state syntax, `minecraft:spruce_stairs[facing=north,half=bottom]`.
  A `query plan` legend gives one letter to each, and the `oriented` section
  of `query stats` counts by it. The material histogram, the flat PNG's
  colours and `views.json` still count by block name with the properties
  dropped. (P2 D19)
- **Floor opening**: a cell a plan draws with nothing under it: empty on the
  plan's own course, empty on the course below, and that lower cell enclosed
  by its own course rather than reachable from the edge of the drawing. Drawn
  `*`, counted on the plan's legend line and on the `level N` row of
  `query stats`. A stairwell is one, and so is a hole in a floor: the drawing
  shows and does not judge. The P3 lint finding called a floor gap is the
  judgement built on this, and nothing in P2 makes it. (P2 D20)
- **Render lane**: the pytest marker `render` for tests that need Node and
  the asset cache. (P2 D13)
- **Coverage sheet**: the fixture that places one of every tiered block
  and is rendered once so the owner can see what deepslate cannot draw.
  (P2 D9)
- **Unrendered**: the `views.json` list of blocks drawn as the magenta
  placeholder, because nothing in their model chain carries elements.
  (P2 D9)
- **Untextured**: the `views.json` list of blocks that drew the right shape
  wearing the atlas's magenta and black missing-texture checker, because a
  sprite their meshes asked for is neither in the atlas nor deliberately
  blank. Each row carries the sprite ids that failed. A block is never on
  both lists: one drew nothing, the other drew wrongly. Empty at drop 26.2
  since P3 step 9. (P2 D17, P3 D14)
- **Blank sprite**: the fully transparent tile the atlas places for a sprite
  under `entity/` that a drawable block's mesh asks for and the pinned drop
  does not ship. deepslate lays block-entity meshes from an older drop over
  beds, signs and hanging signs; the shader discards a fragment under 0.01
  alpha, so a blanked mesh draws nothing and the block's own model shows. A
  missing `block/` sprite is a broken cache and still shows the checker.
  (P3 D14)
- **Iteration**: `iter_NN/` in a run directory, holding one pass: a byte
  copy of the blueprint as `blueprint.py`, the pictures and the job that
  drew them under `renders/`, and `views.json` beside them. `build` writes
  `iter_01/` and adds its row to the manifest's iteration list.
  (P2 D10, `docs/12-rendering.md`)
- **Region**: an axis-aligned box in the blueprint's own coordinates, the
  value every primitive and technique takes and returns, so calls chain and
  an author's helper has the same shape as a shipped primitive. (P3 D8)
- **Material set**: a value with the roles primary, secondary, trim and
  accent, each a block or a weighted list drawing from `b.rng`. A bare
  block string is a material set of one role. (P3 D7)
- **Primitive**: a registered free function taking `b` first that writes
  shape through the raw verbs and returns the region it wrote. (P3 D6, D16)
- **Technique**: a registered free function over a region that produces
  taste rather than shape; the catalog the agent reads is generated from
  its code. (P3 D6)
- **Raw placement**: a cell written through `set_block` or `fill` rather
  than a primitive or technique; lint reports the share and the gate holds
  a ceiling on it. A share of placed cells and never of calls, each cell
  attributed to the first event that placed something there, so a raw fill
  that is later replaced with itself is still raw. (P3 D3)
- **Room**: enclosed air derived from the finalized grid by flood fill,
  found at the course above its own floor, with its floor, ceiling height,
  doors and light-emitting blocks found where they sit. Never declared by a
  blueprint. Levels are the floors of rooms. (P3 D5, D17)
- **Lint**: the nine judgements over rooms, the raw share and the carve
  share, run by `baumeister lint` and by `build`, written to `lint.json`
  beside `views.json`. Counts and units, and locations in build space and
  in the blueprint's own coordinates; a finding never fails a build.
  (P3 D9, D17)
- **Technique sheet**: `fixtures/techniques.py`, every registered technique
  applied to a plain box and rendered before and after, for the eye.
  (P3 D13)
- **Reference**: the markdown file `baumeister reference` generates from
  every registered primitive and technique, under a token budget; committed
  at `skills/baumeister/reference/api.md`, what the sealed cottage author
  and later the P4 skill read. (P3 D11, P4 D8)
- **Catalog**: every registered primitive and technique, sorted by kind
  then name, carrying each one's signature, docstring, kind and module. The
  one thing the reference generator and lint's raw count read, generated
  from the code and unable to drift from it. (P3 D6, D11)
- **API version**: the integer a blueprint declares as `API_VERSION`, which
  the loader checks before it runs anything. Version 1 is the building API:
  `b` is unchanged from version 0, so a version 0 blueprint is refused with
  a line naming what version 1 added and saying the file runs unchanged
  once that one line is edited. (P1 D6, P3 step 1)
- **Sealed run**: an authoring session in a fresh directory outside the
  repository holding the wheel, the renderer, the assets and, from P4, the
  skill installed through `baumeister init`; no source, no repository. What
  a gate cottage and a benchmark prompt are built under. (P3 ledger, P4 D10)
- **Critic**: `baumeister-critic`, the fresh-eyes subagent defined in
  `agents/baumeister-critic.md` that the skill dispatches in Claude Code
  after every build, given a packet of the prompt, every render of the
  iteration, the `query stats` and `query plan` output, lint and the style
  file's path, and never the blueprint or the notes, returning one score per
  rubric line and then findings ranked by line, lowest-scored line first.
  In OpenCode the author runs the same checklist itself. (P4 D6, step 4)
- **Build budget**: eight builds per building, counted as the run
  directories `build` printed, the last one final: after it the blueprint is
  not edited and the finish checklist runs on the builds that exist. The
  delivered run is the best built one, not the last. (P4 D7, step 4)
- **Notes file**: `blueprints/<slug>.notes.md`, beside the blueprint, with
  fixed headings: the prompt, the palette with its two checks, the plan, one
  row per build with lint, raw share and the eight scores, the delivered run,
  known issues and what the vocabulary lacked. Step 6 reads it as the
  author's record and step 8 collects it per prompt. (P4 step 4)
- **Skill directory**: `skills/baumeister/`, the product's home and the one
  directory the plugin and `baumeister init` carry to a user; `SKILL.md` and
  everything the skill reads at run time sit inside it, and its generated
  files (`reference/api.md`, `styles/`) are written by
  `baumeister reference --write`. (P4 D8, D9)
- **Style file**: one TOML per style under `src/baumeister/data/styles/`,
  mirrored into `skills/baumeister/styles/` beside the skill by
  `baumeister reference --write`, holding a weighted palette table per
  building part, the never-list, proportion rules, the techniques per rubric
  line and the prose that says what the style reads as; read by the agent
  before it designs and loaded by `baumeister.style` into a material set per
  part. (P3 D10, P4 D9)
- **Part**: a building part a style file has a table for: wall, roof, trim,
  plinth, floor, frame, ground. Distinct from a material set's four roles,
  which are what one call reads; each part's table carries its own four
  roles, and the file says which call reads which. (P4 step 2)
- **`baumeister init`**: the install command. Writes the skill into
  `.claude/skills/baumeister/` with the critic into `.claude/agents/`, or
  into `.opencode/skills/baumeister/` with the `baumeister *` permission
  merged into `opencode.json`; scaffolds `blueprints/`, a `runs/` ignore
  and an `AGENTS.md` line. Idempotent, prints what it wrote, and names
  each missing prerequisite with the command that fixes it. (P4 D13)
- **Arm**: one named configuration the benchmark runner runs a set on: the
  checkout ref the wheel is built from, the protocol (the skill through
  `init`, or the P3 protocol of reference and rubric only), the harness and
  the model. (P5 D5)
- **Set**: one arm run over the benchmark prompts, stored under
  `benchmarks/results/<date>-<label>/`. Two sets are what a comparison
  compares. (P4 D4, P5 D5)
- **Carve share**: the share of cells a blueprint emptied back to air after
  an earlier event filled them, through a raw verb or a general volume
  primitive rather than an opening cutter, reported beside the raw share.
  No ceiling; gates nothing. (P5 D6)
- **Judge**: the fresh harness session that scores one build on the eight
  rubric lines from its render set, query output, lint, prompt and the
  anchors, never the blueprint or the notes; or picks between two builds in
  pairwise mode. (P5 D9)
- **Anchors**: the written description of what a 2, 3, 4 and 5 look like on
  each rubric line, in `docs/09-evaluation.md`, ratified by the owner.
  (P5 D2)
- **Calibration set**: the builds the owner scores himself so the judge's
  agreement with him can be stated. (P5 D1)
- **Noise floor**: the difference two scorings or two runs show when nothing
  changed, stated beside every difference a comparison reports. (P5 D3)
- **Studio**: the local web app `baumeister ui` serves over the run
  directories; it generates nothing. (ADR-018, Studio D1)
- **Runs root**: a directory holding run directories, such as `runs/` under
  wherever `build` ran. Every build records its root in one per-user list,
  and the index is rebuilt from the listed roots. (Studio D2)
- **Collection**: a benchmark set as Studio shows it, its runs filterable by
  arm and prompt, with the judge's scores read-only. (Studio D3)
- **Marks**: the owner's favorite, tags and note on a run, kept in a sidecar
  in the run directory so an index rebuild keeps them. (Studio D5)
- **Pick**: the owner's verdict on a pair seen side by side: left better,
  right better or tie, with a note. (Studio D8)
- **Studio lane**: the pytest marker `studio` for the browser tests that
  drive the built page in Chromium against a fixture tree of runs.
  Run it with `uv run pytest -m studio`. (Studio D12)
- **Fast suite**: the default development checks, run with
  `uv run pytest -m "not paste and not assets and not render and not studio"`.
