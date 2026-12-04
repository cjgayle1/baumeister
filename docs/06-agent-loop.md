# The loop, as a skill

The generation brain is not a model and not a program Baumeister ships. It
is the coding agent's own loop, steered by a skill. This document specifies
the skill, the procedure it prescribes, the commands the agent runs, and the
constraints the harnesses impose.

## Why the harness is the loop

The previous design planned a custom loop: model calls, tool definitions, a
sandbox, a cost ceiling, context summarization, and edit tools. Claude Code
and OpenCode already have every one of those. So Baumeister ships:

- a **CLI** the agent runs (`build`, `render`, `query`, `lint`),
- a **skill file** with the procedure and the stopping rules,
- **knowledge files** the skill loads on demand: the API reference, the
  technique catalog, one file per style, the retrieval cards.

Baumeister never calls a model. The harness owns the conversation, the
edits, the cost, and the decision to stop. See `10-harness.md` for the
mechanics in each harness.

## The procedure

```
prompt ──▶ choose palette ──▶ plan ──▶ write blueprint ──▶ build
                                                            │
             ┌──────────────────────────────────────────────┘
             ▼
        read renders ──▶ run query and lint ──▶ critique ──▶ edit ──▶ build
             │
             └──── until the finish checklist holds ────▶ final.schem
```

The skill walks the agent through it. P4 (decisions
`decisions/2026-09-22-p4-skill.md`) ships steps 1, 2 and 4 to 11 and omits
3 and the exemplar half of 7 until P6 provides cards and exemplars (D12);
in Claude Code step 9 runs in a fresh-eyes critic subagent, in OpenCode in
the primary agent (D6); the budget in step 11 is eight builds, counted in
run directories, and the delivered file is the last file built (D7). The
plan of step 4 and the palette of step 2 are written into a notes file
beside the blueprint, `blueprints/<slug>.notes.md`, which also carries one
row per build with its scores and the delivered run.

1. **Read the style file** for the requested style: palette, proportions,
   preferred techniques, exemplar paths.
2. **Choose a palette.** Part by part, pick one block or one weighted list
   for each role from the style palette, with ratios. Write them down in the
   plan. This is what real
   builders do first and it kills the random-material look.
3. **Retrieve.** Grep the cards directory for the building type and read two
   or three cards for massing and proportion.
4. **Plan** in a few lines: footprint, masses, floors, roof, focal element,
   interior layout.
5. **Write the blueprint** to `blueprints/<slug>.py` against the API
   reference.
6. **Build.** `baumeister build blueprints/<slug>.py` prints the run
   directory and the render paths.
7. **Look.** Read each render. Read the exemplar for the style beside it.
8. **Check.** `baumeister query plan --level N` for every level,
   `baumeister lint` for structural facts.
9. **Critique** against a fixed checklist: massing, depth, palette, roof,
   openings, interior, and every lint finding.
10. **Edit and rebuild.** Small edits; the blueprint is the durable state.
11. **Finish** when the checklist holds and lint is clean, or when the
    iteration budget in the skill is spent, keeping the best iteration.

## Commands the agent uses

| Command | Purpose |
| --- | --- |
| `baumeister build <blueprint> [--parent <run dir>]` | Execute, finalize, export, render, write manifest. Supply the existing parent run directory for a remix. |
| `baumeister render <run> --views iso_045,cut_y05` | Re-render specific views without rebuilding |
| `baumeister query plan [--run PATH] [--level N \| --view plan_yNN]` | ASCII floor plan of the Nth detected storey, or of a raw course, marking `*` on every cell the course beneath it leaves open |
| `baumeister query stats [--run PATH]` | Dimensions, block count, detected storeys with how many cells of each storey's floor are open, material histogram, and the `oriented` section naming which way each material points |
| `baumeister query block x y z [--run PATH]` | One cell, in build space |
| `baumeister lint` | Floating blocks, unlit rooms, floor gaps, unsupported doors, unreachable levels, off-palette blocks |

Every `query` command defaults to the newest run under `runs/`, so the
agent that has just built something asks about it without naming it. `--run`
names another one. Coordinates are build space: zero at the build's minimum
corner, the same numbers a view name and `views.json` carry.

Design notes:

- **The agent picks its own views.** Asking for the right cutaway is a skill
  worth leaving in the agent's hands. View names are stable and listed in
  the sidecar JSON.
- **Query exists because vision is lossy.** Text ground truth catches what
  renders hide.
- **Edits happen with the harness's own edit tool** on the blueprint file.
  No Baumeister edit tooling.

## Guardrails, where they live now

| Concern | Old plan | Now |
| --- | --- | --- |
| Cost ceiling | Baumeister counted dollars | The harness's own limits; the skill sets an iteration budget |
| Iteration cap | Loop code | Eight builds in the skill (P4 step 4), plus the finish checklist |
| Reward hacking | Multiple views, stats | Same, plus lint as ground truth and the exemplar beside the render |
| Context hygiene | Summarize old turns | The harness compacts; the blueprint and manifest are the durable state |
| Determinism | Same blueprint, same grid | Same, with the seed in the manifest |
| Sandbox | AST whitelist, tracing | None; the harness's permission model |

Optional hardening in Claude Code: a hook that runs lint after every build
and injects the findings as context, and a hook that blocks `finish` while
lint fails. Neither is required for v1.

## Failure modes to expect

- **Renders flatter impossibilities.** Floating masses hidden by the angle.
  Countered by cutaways, top-down, and lint.
- **Palette drift.** Novelty blocks creeping in. Countered by the tiered
  registry, the chosen-palette step, and lint.
- **Hollow shells.** Nice facade, nothing inside. Countered by the interior
  checklist and lint for light, floors, and reachability.
- **Loop stall.** Endless cosmetic edits. Countered by the iteration budget
  and the finish checklist.
- **Thrashing rewrites.** Countered by the skill insisting on small edits
  and the run directory keeping every iteration.

## Skills per workflow, files per knowledge

One skill is the entry point for single buildings. Distinct procedures get
their own skill files that share the same knowledge directory:

- `baumeister`: single building from a prompt.
- `baumeister-remix`: start from an existing run's blueprint and prompt.
- `baumeister-city`: planner procedure that lays out plots and dispatches
  builder runs.

Styles, building types, and techniques are files, not skills.

## City orchestrator (later)

The city is the single-building loop composed. In Claude Code it maps
directly onto subagents:

- **Planner**: a skill that takes a settlement prompt and produces a
  layout: terrain expectations, roads, districts, plots with dimensions and
  constraints. Its retrieval cards are settlement layouts.
- **Builder crews**: one subagent per plot running the single-building
  skill with plot constraints and neighbor context injected. Each produces
  a normal run.
- **Stitcher**: deterministic code placing structures on plots, connecting
  roads, conditioning terrain.
- **Edit by prompt**: re-plan, rebuild only the affected plots.

Constraint from the harness research: OpenCode subagents drop images, so in
OpenCode the critique step must run in the primary agent. The city
procedure is designed for Claude Code first.

## Live mode and the show

Covered in `11-studio-and-live.md`. The loop is unchanged; delivery is.
