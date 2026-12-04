---
type: decisions
title: P5 evaluation
date: 2026-09-26
status: decided
phase: P5
upstream:
  - docs/07-roadmap.md
  - docs/09-evaluation.md
  - docs/10-harness.md
  - docs/work/p4.md
  - docs/decisions/2026-09-22-p4-skill.md
  - docs/validations/2026-09-20-p3-s13-gate.md
  - docs/validations/2026-09-23-p4-s06-rerun.md
  - benchmarks/README.md
tags: [decisions, evaluation, benchmark, rubric, lint, judge]
---

# Decisions: P5 evaluation

P5 turns "is this build better" from one look by the owner into an instrument:
the frozen prompts run unattended on any version of the skill, every build is
scored by lint and by the rubric, and any two sets compare in a report that
regenerates identically from what was stored. Its first customer is P6, whose
gate is "P6 beats P4 on the benchmark set". This document holds the calls made
before the phase was planned and binds every P5 Factory run. Grilled
2026-09-26 in one round; the owner took every recommendation.

## D1: A model judge scores the rubric, calibrated against the owner

**Context**: The gate needs the rubric on two full sets, about twenty builds
of eight lines each, and every later comparison needs it again. By standing
ruling the owner scores a phase gate personally (`docs/work/p4.md`, Results).
**Options**: the owner scores everything, the purest record at hours of the
owner's time per comparison · a model judge scores everything and the owner
scores a small calibration set, with agreement reported · the judge alone,
which breaks the standing ruling.
**Decision**: The second. A judge scores every build on the eight lines. The
owner scores a calibration set (the P4 gate build and the three baseline
builds P4 already owes, chosen by the driving session to span the range) and
makes the blind pairwise picks on the gate comparison. Every report states the
judge's agreement with the owner. The owner stays the judge of record for a
phase gate; the judge is the instrument for everything between gates. The
owner's calibration scores on the gate build are also the eight lines P4's
record is waiting on, so P4 converts in the same sitting.

## D2: The anchors are drafted by Fable and ratified by the owner

**Context**: `09-evaluation.md` names the eight lines and a one-to-five scale
and never says what separates a three from a four (`docs/work/p3.md`, ledger,
2026-09-22). The only evidence of what the owner means is the P3 gate scores
with his words and the P4 re-run reaction.
**Options**: the owner writes them · a draft from that evidence, ratified by
the owner · the judge works without anchors.
**Decision**: Fable drafts anchors for every line (what a 2, 3, 4 and 5 look
like, with the P3 gate cottage and the P4 re-run as worked examples), written
into `09-evaluation.md`. The step lands provisionally and the code steps
proceed against it. The owner's ratification is a hard gate in front of the
first scored comparison, not in front of any code, the same shape as P4's
palette ruling.

## D3: What proves the gate, and what reproducible means

**Context**: The gate is "any two phases can be compared on the same prompts
by lint score and by rubric, and the comparison is reproducible". One
comparison of a phase against itself proves reproducibility but not that the
instrument can see a difference.
**Options**: the P4 arm again on the new runner beside the old baseline · the
same plus a known-worse arm · wait for P6 to supply the second phase.
**Decision**: The second. Three columns on the ten prompts: the old P4
baseline (`2026-09-24-p4-baseline`, as it stands), the P4 arm on the new
runner, and a known-worse arm on the new runner. If the report cannot rank the
known-worse arm below P4, the instrument is broken and that is the finding.

The known-worse arm is **the P3 protocol**: the same wheel, the generated
reference and the rubric in the sealed directory, no skill, no style file, no
critic. The grill named it "the skill with the style file withheld, roughly
P3's condition"; the protocol is chosen over a skill with a hole in it because
a skill that tells the author to read a file that is not there measures a
broken install, not a phase. The price is that the arm no longer isolates the
style file alone, and the report says so.

**Reproducible** means three things, all required: the comparison report
regenerates byte-identically from the stored results; every input of a set is
pinned in its manifests (the checkout commit, the wheel hash, the arm, the
model, the harness version, the seal); and the noise floor is stated beside
every difference, from the judge's test-retest on the same builds and from the
old-against-new P4 difference as an upper bound on run-to-run variance.

## D4: The seal is project settings only, and the baseline is re-run

**Context**: `benchmarks/README.md`, "The gap": every P4 benchmark session
loaded the operator's user-level `~/.claude/CLAUDE.md`, user skills, plugins
and MCP servers, so the owner's own communication rules sat in every author's
context.
**Options**: tighten the seal and re-baseline · keep the P4 seal so the old
baseline stays directly comparable.
**Decision**: Tighten. The runner loads only the sealed directory's project
settings, which is where `baumeister init` puts the skill and the critic. The
seal is proved, not assumed: a probe session in a sealed directory reports
what it can see, and the step records that the operator's instructions,
skills, plugins and MCP servers are absent. The old baseline stays in every
report as its own column, so the seal change is visible rather than hidden.

## D5: The runner moves to the Agent SDK, and an arm is what it runs

**Context**: `09-evaluation.md` puts the batch runner on the Claude Agent SDK.
P4 showed headless `num_turns` and `duration_ms` cannot be trusted (the
chapel prompt reported 2 turns and 28 seconds for a 35-minute session).
**Options**: grow `benchmarks/run.py` on the Agent SDK · keep `claude -p` and
add flags.
**Decision**: The Agent SDK, with `benchmarks/run.py` staying the one entry
point. A set runs one **arm**: a named configuration of the checkout ref the
wheel is built from, the protocol (the skill through `init`, or the P3
protocol of D3), the harness and the model. The runner measures wall clock and
counts builds from the run directories and never reports a turn count as
fact. The P4 collection format carries forward as manifest schema 2, and
schema 1 manifests stay readable so the old baseline compares without
rewriting it. The runner never calls a model directly: the model is the
harness session the SDK starts (ADR-004, ADR-011).

**Amended 2026-10-01**: the transport stays `claude -p` as a subprocess, not
the Agent SDK; everything else in D5 stands (arms, schema 2, wall clock and
build count, `run.py` the one entry point). Context: the installed CLI
(2.1.283) has `--setting-sources`, `--strict-mcp-config` and `--bare`, so
D4's seal needs no SDK, and turn counts are already not reported as fact.
The SDK would add a dependency that drives the same binary under a runner
that already ran the baseline. If the probe of D4 cannot show the seal
through CLI flags, the SDK port as first written stands without a new
ruling. The owner left the call to the driving session.

## D6: The carve share sits beside the raw share

**Context**: `box` is a registered primitive, so a one-cell `box(..., "air")`
cutting a doorway through a plinth is attributed and the raw share never sees
the workaround it exists to detect (`docs/validations/2026-09-20-p3-s13-gate.md`,
"A methodological objection worth keeping"). `src/baumeister/lint/raw.py`
forgets a cell on an air write by design.
**Decision**: Lint reports a **carve share** beside the raw share: cells a
blueprint emptied back to air after an earlier event filled them, counted when
the air came from a raw verb or a general volume primitive such as `box`, and
not when it came from a primitive whose documented job is to cut an opening
(a door, a framed opening, a stairwell). A cell carved and then refilled still
counts, since the refill is usually the thing the vocabulary lacked. It is
reported with locations and the verb that carved, and gates nothing (P3 D9).
Which primitives count as opening cutters is the planner's, stated in the
docstring and tested.

## D7: Lint is scored per set

**Context**: `lint.json` carries per-check counts and `clean` as a
convenience number that "nothing is scored off". The P6 gate reads "lint not
worse".
**Decision**: A set's lint score is a table: for each of the nine checks, the
share of builds on which it came out clean and the total findings; the raw
share and the carve share as a median and a maximum over the set; and the
count of builds that are lint clean on every check. "Not worse" between two
sets is judged per check against the noise floor of D3, never off one summed
number.

## D8: The compare command and the owner's pages

**Decision**: `benchmarks/compare.py A B [C ...]` writes one report from the
stored results of any sets: lint per D7, the judge's rubric per line per set
with the owner's scores beside the judge's where they exist, the pairwise
tally, agreement, and the noise floor. It regenerates byte-identically (D3).
The owner's two surfaces are static pages the command writes and the driving
session serves over the tailnet: a **scoring page** (one build's render set,
query output and lint, eight lines to fill) and a **pairwise page** (two
builds on the same prompt, left and right shuffled, the key kept apart from
the page). The owner's answers are saved as files in the results tree, so
they are inputs to the report like any other.

## D9: How the judge works

**Decision**: The judge is a fresh harness session in its own sealed
directory, one build per session, started by the runner through the Agent
SDK (`claude -p` since D5's amendment of 2026-10-01). It is given the render set, `query plan` for every level, `query stats`,
lint, the prompt and the anchors of D2. It is never given the blueprint, the
author's notes, the style file or which arm a build came from. It returns JSON:
eight integer scores, each with one sentence tied to something visible. A
pairwise mode shows two builds on the same prompt and is run in both orders so
position bias cancels; a split verdict is recorded as a tie. The judge
re-scores a fixed subset twice for the test-retest number of D3. Opus is the
judge. Fable scores the calibration set once, and it replaces Opus only if its
agreement with the owner is clearly better.

## D10: Routing, the grant, the stops and the caps

**Decision**: Opus plans every step and implements the runner, the judge and
the compare command. GLM 5.3 Flash implements the mechanical steps and reviews
every run. Sonnet validates. Fable drafts the anchors. Codex is used for
nothing, reviews included. The driving session launches, validates and lands
every step and runs the sealed sets on buildbox. It pushes `main` to GitHub after
each land, so CI runs and the remote stops trailing the box.

Stops: the owner's ratification of the anchors; the owner's calibration scores
and pairwise picks; the gate verdict; any amendment to a D-record; a step that
fails validation twice on the same cause; $300 of Factory spend; and $300 of
measured sessions (author sets, judge sessions and the smoke runs), reported
as each lands. Both caps are list-price figures, since billing is by
subscription.

## D11: Scope, and how the phase closes

**Decision**: P5 closes with the benchmark cottage built once in each harness
(`10-harness.md`, "Smoke test per phase"), and with the owner's verdict on the
comparison of D3.

## Tried and rejected

- The owner scoring every build: hours of owner time per comparison makes the
  instrument too dear to use.
- The judge alone with no calibration: breaks the standing ruling and gives no
  way to know the judge sees what the owner sees.
- The P4 arm against itself only: proves reproducibility and says nothing
  about resolution.
- The skill with its style file deleted as the known-worse arm: measures a
  broken install, not a phase (D3).
- Keeping the P4 seal for comparability: keeps the operator's instructions in
  every author's context forever.
- Scoring lint as one summed number: one noisy check could hide another's
  regression.
- A judge that reads the blueprint or the author's notes: it would score the
  author's intentions rather than the building.

## Out of Scope

- The reference-chapters experiment of P4 D8. It rides on this instrument
  later.
- MineCEraft as a second benchmark.
- The vocabulary gaps the sealed runs named (roofs that meet, the dormer on a
  steep slope, the four in step 7's record): P6 or a vocabulary pass.
- Publishing for users without a checkout (P4 D3).
- A lint-driven hook or any change to the product skill.

## Open questions for the planner

- The SDK options that achieve D4's seal and how the probe proves it. The
  recommendation is to load project settings only and have the probe list its
  own tools, skills and instructions.
- The arm's on-disk form (a flag set, or a small named file under
  `benchmarks/arms/`). The recommendation is named files, so a manifest can
  cite the arm by name and content hash.
- How the P3 protocol arm is provisioned without `init`. The recommendation is
  the recipe of `docs/validations/2026-09-20-p3-s13-gate.md`: the wheel, the
  renderer, `reference.md` and `rubric.md` in the directory.
- The judge's per-session budget and the size of the test-retest subset.
- Which primitives are opening cutters for D6.
- Where the owner's pages are served from and how the answers get back to the
  results tree.
