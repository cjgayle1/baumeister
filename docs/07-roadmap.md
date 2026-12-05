# Roadmap

A dependency graph, not a schedule. Each phase ends at a **gate**: a
concrete, checkable condition. Do not start a phase before the phases it
depends on pass their gates without an explicit decision to break sequence.

## The graph

```
P1 Core ──▶ P2 Renderer ──▶ P3 API + techniques ──▶ P4 Skill ──▶ P5 Evaluation ──▶ P6 Data
  │                                                   │                              │
  │                                                   ├──▶ Studio                    ├──▶ City ──▶ Show
  └──────────────────────────────────────────────────▶ Live mode ────────────────────┘
```

P1 through P3 contain no AI at all. The agent can only be as good as the
vocabulary and the eyes, so those are built and judged by hand first.
After P4, three branches open and none blocks another.

## Phase 0: Design (this repository)

Documents, decisions, research. Maintained as decisions evolve.

## P1: Core

Block registry from the client jar, sparse grid with placement events,
palette tiers, state finalizer, Sponge v3 writer, delivery interface with
the file writer as its only implementation, run directory and manifest,
minimal CLI.

**Gate:** a hand-coded schematic containing fences, walls, panes, stairs
with corners, and a two-block door pastes through WorldEdit into a headless
current-drop server, and the blocks read back from the world match the
finalized grid state for state. The check is automated (see ADR-021); no
game client is involved.

## P2: Renderer

Node package around deepslate, shelled out from the CLI. Isometric
rotations, top-down, cutaways. Flat projections in Python. View naming,
sidecar JSON, image size conventions.

**Gate:** a hand-coded two-storey test structure and a twin with planted
defects (a floating block, a hole in a floor, a wrong-facing stair, a
sealed unlit room, an unconnected fence) are built through the CLI, and a
person finds every planted defect from the render set and the query
output alone, without reading the blueprint, while nothing in the clean
twin reads as a defect.

## P3: Building API and technique library v0

Primitives, material sets, regions, the first fifteen or so techniques
from the community vocabulary, interior primitives, rooms derived from the
grid, lint, a first generated API reference. A cottage with an interior,
written in the API by a sealed agent given only the reference and the
rubric.

**Gate:** the sealed-agent cottage is lint clean, keeps raw placements
under the ceiling, and scores four or above on every line of the rubric in
`09-evaluation.md` inside and out, judged by the owner from the render set,
`query` and `lint` output. This gate exists so a weak API cannot hide
behind a smart model: the author may be a model, but the vocabulary is what
is measured, and every raw placement names what it lacked. Decisions in
`decisions/2026-09-20-p3-building-api.md`.

**Closed 2026-09-22, gate not passed.** The cottage was lint clean on all
nine checks with zero raw placements in 1800 cells, and the owner scored
massing, roof, openings, interior and fidelity at four. Palette scored three
and the gut check followed it, so the bar was not met. Both misses name the
one thing the author was not given and this phase never built: a style
palette saying which blocks make a rustic medieval cottage and in what
ratios. That file is P4's, and P4 carries the re-run that answers for it.
Record in `work/p3.md` and `validations/2026-09-20-p3-s13-gate.md`.

## P4: The skill

Skill file, generated API reference, technique catalog, one style file
(rustic medieval), the procedure, the finish checklist. Works in Claude
Code and in OpenCode. Plugin marketplace manifest and `baumeister init`.

P3's gate handed this phase a debt with a number on it. The style file is
what the P3 cottage lacked, so once it exists the P3 gate prompt is run
again through the sealed protocol and the Palette line is scored again. If
it does not move, the style file did not do its job, and that is a result
worth having rather than a matter of taste.

**Gate:** `"a stone cottage with a mossy roof"` in, importable schematic
out, lint clean, rubric at three or above, in both harnesses (Claude Code
on Opus, OpenCode on GLM 5.3 Flash), with the benchmark set run once
through the loop script and the results kept. The P3 re-run is recorded
beside it and does not block. Decisions in `decisions/2026-09-22-p4-skill.md`;
work order in `work/p4.md`.

**Closed 2026-09-25 by record, gate not asserted.** The machine half is met:
both harnesses produced a build with zero raw placements that is lint clean
(Claude Code) or clean but for the flue columns the reference documents
(OpenCode), both schematics paste and read back through WorldEdit, and the
benchmark set ran once and is kept. The rubric half is owed, because the owner
scores a phase gate and has not scored the gate build. The record converts to
a pass the moment the owner's eight rubric lines exist, with nothing else to
redo. The P3 re-run was judged a little better by the owner, with no numbers,
and what is still missing was attributed to the techniques and the data,
which is P6. Record in `work/p4.md`.

The owner decoupled public launch from the P4 rubric gate on 2026-12-04.
See the [public release decision](decisions/2026-12-04-public-release.md).

## P5: Evaluation

The fixed benchmark prompts, the lint as a scored check, the rubric, and a
batch runner driving headless Claude Code that runs the benchmark set
unattended (ADR-011 as amended).

**Gate:** any two phases can be compared on the same prompts by lint score
and by rubric, and the comparison is reproducible. Decisions in
`decisions/2026-09-26-p5-evaluation.md`; work order in `work/p5.md`.

**Closed 2026-10-07 by record, gate not asserted.** The reproducibility half
is met: any two stored sets compare in one report across manifest schemas 1
and 2, the report regenerates byte-identically, the seal is proved for author
and judge sessions, and the judge's test-retest is 99 of 112 line scores
identical. The resolution half and the judge's line-score calibration are
unproven: the known-worse arm (the P3 protocol) proved a style difference, not
a quality difference, by the owner's eye and the judge's; the lint gap sits
inside the old-against-new P4 difference; and the owner did not score the
calibration set in numbers. For P6: a real known-worse arm must remove
something besides the style file, and as the instrument stands "P6 beats P4"
will mostly measure taste in materials unless P6 is markedly better. Record in
`work/p5.md`.

## P6: Data

Corpus ingestion from a local folder with provenance, palettes, proportion
statistics, retrieval cards, permissioned exemplar renders, technique
validation, all wired into the skill.

**Gate:** P6 builds beat P4 builds on the benchmark set. If they do not,
the data strategy is revisited before it is expanded.

## Studio (depends on P4)

Local web app served by the CLI: index of run directories in SQLite,
gallery of renders, run detail with iterations and blueprint, interactive
deepslate viewer, tags and favorites, remix through the remix skill,
favorites feeding the data pipeline. Walk-around viewer as a stretch.

**Gate:** every run on the machine is browsable, viewable in 3D, and
remixable from the studio.

The gate is sharpened by `decisions/2026-11-29-studio.md` D11: with the
old run roots imported, every registered run is in the gallery and the
benchmark sets are collections, any run opens to its renders, blueprint,
lint and schematic and turns in 3D with textures and a floor slider, a
copied remix command produces a child run shown under its parent, and the
owner's marks survive an index rebuild. Work order in `work/studio.md`.

**Passed 2026-12-04** by the owner's click-through, after a UI and UX
makeover he asked for. `work/studio.md` holds the record and what is left
open.

## Live mode (depends on P1 and P4)

GDMC-HTTP delivery implementation, world read-back as context, the live
skill: place a building at the player's position, then edit an existing one
in place.

**Gate:** from the terminal, a building appears in a running world where
the player stands, and a second prompt changes it in place.

## City (depends on P6, and on Live mode for in-world cities)

Planner skill, builder subagents per plot, stitcher, edit by prompt.

**Gate:** a settlement prompt produces a coherent, walkable settlement whose
individual structures would pass the P6 gate.

## Show (depends on Live mode)

Mineflayer bot delivery: a visible player builds from the placement event
stream at watchable speed.

**Gate:** a person joins a world and watches a generated settlement get
built block by block.

## Standing rules

- Every phase ships inspectable artifacts.
- The target drop is bumped as a routine commit; the manifest records which
  drop a run was built for.
- Anything that would require training a model, calling a model from
  Baumeister, launching the game during generation, or redistributing
  downloaded builds or vanilla assets is out of scope wherever it tries to
  sneak in.
- Size bound for v1: cottage scale, about thirty blocks a side, on a flat
  pad. Castles and terrain come when the technique library and lint grow.
- The game client is not needed until live mode. Paste correctness is
  verified against a headless server test fixture, and build quality is
  judged from renders and the studio viewer.
- Each phase has a work order in `docs/work/`, written just before the
  phase starts: ordered steps, each with a done-condition.
