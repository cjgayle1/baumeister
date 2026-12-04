---
type: plan
title: Step 2 follow-up, the owner's palette ruling applied
date: 2026-09-25
status: approved
work-order: docs/work/p4.md, step 2 (the owner's ruling, Ledger 2026-09-25)
phase: P4
upstream:
  - docs/work/p4.md, step 2 and the 2026-09-25 ledger entry on the palette ruling
  - docs/decisions/2026-09-22-p4-skill.md (D2, D9)
  - docs/validations/2026-09-23-p4-s06-rerun.md (the author's notes on pitch 2)
  - launch notes of run p4-s02b-palette-ruling
tags: [plan, style, skill]
---

# Plan: Step 2 follow-up, the owner's palette ruling applied

The owner ratified the driving session's four recommendations on the style file. Three of them
say the file is already right: the timber roof stays the default with the stone roof as the
alternate for a mossy roof, the wall mix stays as weighted, and the style keeps two timbers. The
fourth, moving the default roof pitch from 1 to 2, is not applied, because the sealed runs that
came after it argue against it. What an author sees change is one sentence in the style's roof
prose saying when the steeper roof is right and what it costs a cottage, plus a header line
recording that the owner has ruled. The package copy is edited and the generator carries it to
the skill copy.

**Sources**: the work order's 2026-09-25 ledger entry, which records the ruling and the reason
pitch stays 1; the re-run record, which is the evidence; the decisions doc D2 (owner-reviewed
style file) and D9 (one TOML, one generator path), which this plan follows; the launch notes,
which set the exact scope and win where they are more specific.

## Current state

- `src/baumeister/data/styles/rustic-medieval.toml` is the style file. The skill copy at
  `skills/baumeister/styles/rustic-medieval.toml` is the same bytes today (`cmp` agrees), written
  by `uv run baumeister reference --write` (`src/baumeister/cli.py:200-240`,
  `src/baumeister/reference/skill.py:67-112`) and held by `--check` in CI and by
  `tests/test_reference_skill.py:45,51`.
- `rustic-medieval.toml:1-4`, the header: "Reviewed by the owner before step 6 spends on it."
  That review has now happened.
- `rustic-medieval.toml:38-48`, `[parts.roof]`: timber stairs (spruce 5, dark oak 2) are the
  default; `[alternates.roof.stone]` at `:50-56` is the mossy stone roof. Recommendation 1 is
  already what the file says.
- `rustic-medieval.toml:28-36`, `[parts.wall]`: the weighted cobblestone mix. Recommendation 2
  is already what the file says.
- `rustic-medieval.toml:137`, `prose.reads_as`: "Two timbers at most, dark oak for the frame and
  spruce for boards and roof." Recommendation 3 is already what the file says.
- `rustic-medieval.toml:115-118`, `[proportions]`: `pitch = 1`, with a comment that pitch 2 is
  "the steep roof the guides call more medieval, with a usable loft; use it on a span of 9 or
  less". Nothing tells the author when to reach for it or what it costs.
- `rustic-medieval.toml:148-153`, `prose.roof`: four sentences on material, alternate, gable
  ends and ridge. No word on pitch.
- `skills/baumeister/reference/api.md:1337-1338`, the `dormer` entry: "Built for a 45 degree
  main roof." The code confirms the cost the new sentence names.
- `docs/validations/2026-09-23-p4-s06-rerun.md:115,151`: the sealed author built pitch 2 first,
  read it as "a stone tent" and went to pitch 1; "Dormers only work on a 45 degree roof. At pitch
  2 the dormer faces would have landed far above the loft."
- `benchmarks/results/2026-09-24-p4-baseline/*/blueprints/*.py`: the house-shaped buildings
  (smithy, tavern, mill, farmhouse, stone cottage, timber house, well house) all take pitch 1;
  the watchtower's hip is pitch 1. Two blueprints take pitch 2, not one as the launch notes and
  the ledger say: the gatehouse's west tower (`gatehouse.py:87,196`) and the chapel, nave,
  chancel and spire alike (`chapel.py:44`, `PITCH = 2`). The chapel author independently hit the
  same wall as the re-run author: "`dormer` is built for pitch 1 only, so the only way to break
  the north runs was a chimney" (`chapel/blueprints/chapel.notes.md:59`). So agents already put
  the steep roof on towers and on a church, and every cottage stays at 1.
- `tests/test_style.py:162-166` holds the prose to its fixed keys with no em dash;
  `:169-173` holds `pitch >= 1`. Nothing pins the default at 1.
- `docs/work/p4.md` already carries the ruling as a 2026-09-25 ledger line, ending "Owed to the
  vocabulary: a dormer that can sit on a steep slope, which is what would let the default move."

## End state

1. `prose.roof` in the package style file ends with one new sentence, worded as in Phase 1,
   saying pitch 2 reads more medieval and suits a tower, a gatehouse or a chapel, and that a
   cottage at pitch 2 loses its dormers until the vocabulary can place a dormer on a steep slope.
2. The header's review line says the owner has ruled, dated, pointing at the work order's
   ledger.
3. `[proportions] pitch` is still `1`, and `tests/test_style.py` holds it at exactly 1 so a
   future draft cannot flip the owner's ruling without touching a test.
4. No block, weight, table, alternate, never-list entry or technique changes.
5. The skill copy is the same bytes as the package copy, produced by `baumeister reference
   --write`; `--check` passes; the fast suite passes.

## Not doing

- **Changing `pitch` to 2**: the owner's fourth recommendation, recorded and not applied by the
  ledger's 2026-09-25 ruling, for the reasons in Current state.
- **Editing blocks, weights or tables**: recommendations 1 to 3 ratify the file as it stands.
- **Rewording the `[proportions]` pitch comment** (`:115-117`): it is still true (the span
  limit holds for a tower, a gatehouse or a chapel too; the chapel's span is 7), and the launch
  notes put the rule in the roof prose. Two statements of one rule is the drift the step 4 fix
  removed.
- **Rewording `prose.reads_as`'s "a steep roof with a real overhang"**: steep there is against a
  flat or shallow roof, which pitch 1 already is; out of the notes' scope.
- **A dormer that sits on a steep slope**: owed to the vocabulary by the ledger, not this run.
- **The work order**: the ruling is already in the ledger; the driving session records the landing
  as it did for `p4-s04b-skill-fix`.
- **`SKILL.md`, the reference, the critic**: nothing in them states a pitch rule; the skill tells
  the author to read the style file, which is where the sentence goes.
- **The paste and render lanes**: no registry, finalizer, writer, delivery or renderer change.

## Approach

One agent-read artifact changes: the style file's prose, which the skill tells every author to
read at step 1. The sentence goes in `prose.roof` because that is where an author choosing a roof
reads, and it is the only prose key about the roof. The edit is made in the package copy; the
skill copy is written by the generator, never by hand, so `--check` and the byte-identity test
stay the proof that the two agree (D9's one generator path).

The prose is a TOML multi-line string wrapped at the file's width (about 95 columns). The new
sentence is wrapped so no line breaks between "pitch" and "2".

The test change tightens an existing assertion rather than adding a prose-content test. The
ruling is about a number, and a number is what code can hold; the wording of prose is not
pinned anywhere in `test_style.py` and this plan does not start.

## Deviations from the decisions doc

None against D1 to D15. The launch notes amend the ratified recommendation 4 (pitch 1 to 2): the
plan leaves `pitch` at 1 and records the rule in prose instead, as the notes and the 2026-09-25
ledger line direct.

One deviation from the launch notes themselves, on a fact they got wrong. The notes (and the
ledger line) say only the gatehouse towers take pitch 2 across the ten benchmark blueprints. The
chapel takes pitch 2 as well, on its nave, chancel and spire, and its author recorded the same
dormer limit. A church is a steep roof by long tradition, and a sentence that names only a tower
or a gatehouse would steer the next chapel author back to 45 degrees against what the benchmark
agent rightly chose. The sentence names "a tower, a gatehouse or a chapel". To follow the notes
to the letter instead, make it "a tower or a gatehouse" and rewrap; nothing else in the plan
depends on it.

## Decisions made during planning

- **P1 The sentence's wording** is the launch notes' own, in the file's voice, with "a chapel"
  added for the reason under Deviations (see Phase 1). No "stone tent" quote: the file speaks in
  rules, not in anecdotes.
- **P2 The header line is updated.** "Reviewed by the owner before step 6 spends on it" is stale
  once the owner has ruled, and the header is where an agent or a maintainer learns the file's
  standing. One line, not a changelog.
- **P3 `pitch >= 1` becomes `pitch == 1`** in the existing proportions test, so the ruling has a
  guard. Whoever lands the steep-slope dormer and moves the default changes the test with it.
- **P4 The proportions comment stays.** See Not doing.

## Phase 1: The ruling in the style file

The whole change: the prose sentence, the header line, the test, and the regenerated copy.

### Changes

#### The style file (package copy)

**File**: `src/baumeister/data/styles/rustic-medieval.toml`
**Change**: two edits, nothing else in the file moves.

The header, lines 3-4, becomes (keeping line 4's P6 sentence):

```toml
# pinned drop's registry and the tier file when loaded (src/baumeister/style.py). The owner ruled
# on it 2026-09-25 (docs/work/p4.md, Ledger). P6 replaces the tables with derived ones and keeps
# the shape.
```

`prose.roof` gains two lines at its end, before the closing `"""`:

```toml
roof = """
The roof is the largest surface and must not be the wall's material. Timber stairs over stone
walls is the cottage default; the stone alternate is for a mossy stone roof and needs the moss
laid heavily, in clumps at the eaves and along the valleys. Gable ends are built in the wall's
material (gable_roof(ends=)), never the roof's. Declare a slab or full block as the ridge.
The steeper pitch 2 reads more medieval and suits a tower, a gatehouse or a chapel, but a
cottage at pitch 2 loses its dormers until the vocabulary can place a dormer on a steep slope.
"""
```

No em dash, no emoji (the prose test checks the first).

#### The skill copy

**File**: `skills/baumeister/styles/rustic-medieval.toml`
**Change**: written by `uv run baumeister reference --write`, never edited by hand. The command
prints the one path it rewrote; `reference/api.md` must not be among the paths it prints (the
reference does not embed the style prose).

#### The test

**File**: `tests/test_style.py`
**Change**: in `test_the_proportions_are_the_cottage_numbers`, `assert style.proportions.pitch
>= 1` becomes `assert style.proportions.pitch == 1`. No other test changes.

### Success criteria

Automated:

- [x] `uv run baumeister reference --write` prints `skills/baumeister/styles/rustic-medieval.toml`
      and no other path
- [x] `cmp src/baumeister/data/styles/rustic-medieval.toml skills/baumeister/styles/rustic-medieval.toml`
      exits 0
- [x] `uv run baumeister reference --check` ends "skills/baumeister holds what the code makes"
- [x] `git diff --stat` names exactly the two TOML copies and `tests/test_style.py`
- [x] `grep -c "a tower, a gatehouse or a chapel" src/baumeister/data/styles/rustic-medieval.toml` prints 1
- [x] `grep -n "^pitch = 1$" src/baumeister/data/styles/rustic-medieval.toml` finds one line
- [x] `uv run pytest tests/test_style.py tests/test_reference_skill.py` passes
- [x] `uv run pytest -m "not paste and not assets"` passes

Manual:

- [ ] Read `prose.roof` in the skill copy as an author choosing a cottage roof: the sentence says
      keep 1 here and why, and says where 2 belongs.

### Missions

- M1 · The ruling in the style file
  class: specified · deterministic
  taste: low · difficulty: low
  writes: src/baumeister/data/styles/rustic-medieval.toml, skills/baumeister/styles/rustic-medieval.toml, tests/test_style.py
  pattern: docs/plans/2026-09-23-p4-s04b-skill-fix.md (a prose edit in the package style file carried to the skill copy by the generator)
  forbid: any change to a block, weight, table, alternate, never-list entry, technique or proportion value; hand-editing the skill copy; touching SKILL.md, the reference, the critic or docs/work/p4.md
  stop: Phase 1 Automated criteria
  depends on: none

## Validation Commands

Fastest first:

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run baumeister reference --check`
- `cmp src/baumeister/data/styles/rustic-medieval.toml skills/baumeister/styles/rustic-medieval.toml`
- `uv run pytest tests/test_style.py tests/test_reference_skill.py`
- `uv run pytest -m "not paste and not assets"`

The paste lane is omitted: nothing touches the registry, the finalizer, the schematic writer or
delivery. The assets and render lanes are omitted: no block list changes, so the swatch and the
tier checks see the same names. No expensive final-gate check is configured for this repo.

## Testing

`tests/test_style.py` loads the shipped style through the real loader and is the seam; the
tightened proportions assertion holds the ruling, and the existing prose test holds the keys and
the no-em-dash rule for the new sentence. `tests/test_reference_skill.py` holds the two copies
byte-identical and the skill directory equal to what the code makes.

## Manual test steps

1. Open `skills/baumeister/styles/rustic-medieval.toml` and read `prose.roof` through: the new
   sentence sits at the end, in the file's voice, with no line break between "pitch" and "2".
2. Read the header: it says the owner ruled on 2026-09-25 and points at the ledger.
3. Confirm `[proportions] pitch = 1` is unchanged.

## Status notes

- 2026-09-25 Written and approved in one non-interactive pass by the plan phase of
  `p4-s02b-palette-ruling`; the launch notes fixed the scope, so no question was left open. One
  deviation from the notes, on a fact: the chapel takes pitch 2 too, so the sentence names it.
- 2026-09-25 Implemented in one phase by `p4-s02b-palette-ruling` (commit 1611273). All eight
  Automated criteria pass. Three of the seven Validation Commands fail repo-wide for reasons this
  run did not cause and must not fix: `ruff check .` (122 findings), `ruff format --check .` (23
  files) and `pyright` (74 errors) all fail only in `benchmarks/results/**`, the two
  `fixtures/cottage_p4*.py` files and `tests/test_paste_p4_sealed.py`, artifacts committed by
  earlier steps (2c1001b, c53683e, f355a1b). Scoped to the surface this run can affect, the
  commands pass: `ruff check src tests scripts`, `pyright src tests`, and both pytest commands
  as written. The one format complaint outside benchmarks, in `tests/test_paste_p4_sealed.py`,
  predates this run.
