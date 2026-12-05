# AGENTS.md

Orientation for AI coding agents (and humans) working in this repository.

## What this project is

Baumeister generates Minecraft Java Edition structures from text prompts
and exports them as `.schem` files. The coding agent (Claude Code or
OpenCode) is the generation loop: it writes Python blueprints against the
building API, runs the CLI, reads the renders, and iterates. Baumeister
itself never calls a model. Generation is fully offline; the game is never
a build or test dependency.

P1 (the offline core) passed its gate. P2 (the renderer) and P3 (the
building API and technique library) are both complete and both closed by
record with their gates not passed, for reasons their work orders state.
P4 (the skill) closed by record on 2026-09-25 with the machine half of its
gate met and the rubric half owed to the owner: the gate is not asserted,
and `docs/work/p4.md` holds the verdict. P5 (evaluation) closed by record
on 2026-10-07 with the reproducibility half of its gate met and the
resolution half and the judge's line-score calibration unproven: the gate is
not asserted, and `docs/work/p5.md` holds the owner's verdict. After P5 the
roadmap's open phases were P6, the studio and live mode. The studio passed
its gate on 2026-12-04 by the owner's click-through: `docs/work/studio.md`
holds the record and `docs/decisions/2026-11-29-studio.md` its decisions.
P6 and live mode remain open.

## Where to look first

1. [Contributing](CONTRIBUTING.md) covers setup and checks.
2. [Vision](docs/01-vision.md) defines scope and non-goals.
3. [Decision records](docs/08-decisions.md) explain settled choices. A change
   to a settled choice needs new evidence and a superseding decision.
4. [Roadmap](docs/07-roadmap.md) gives the phase dependencies and gates.
5. [Documentation index](docs/README.md) explains where project records live.

## How work runs

The maintainers use a private development workflow and Factory runner.
Use [Contributing](CONTRIBUTING.md) to work in this public checkout.

The Baumeister skill in `skills/baumeister/` drives structure generation.
`baumeister reference --write` generates its API reference and mirrors its
styles. Claude Code uses the critic in `agents/`. Both directories ship in
the plugin. See the [agent loop](docs/06-agent-loop.md) and
[harness integration](docs/10-harness.md).

## What P6 is handed

P5 leaves these inputs for the data phase:

- **The instrument.** `benchmarks/run.py` (arms, the seal, the judge) and
  the compare command; the gate report under `benchmarks/results/compare/`;
  `2026-10-01-p4-skill` as the sealed P4 column a P6 set compares against.
- **A real known-worse arm must remove something besides the style file.**
  The P3 protocol arm proved a style difference, not a quality difference.
- **"P6 beats P4" will mostly measure taste in materials unless P6 is
  markedly better**, as the instrument stands: the judge scores nearly every
  line 3 or 4 in every arm, and its line scores are not calibrated against
  the owner's.
- **The owner's materials line.** 'the biggest thing here is just making
  sure you choose the right materials beforehand' (materials should follow
  what the prompt warrants). It also goes to vocabulary v1.
- **OpenCode on GLM needs `OPENCODE_EXPERIMENTAL_OUTPUT_TOKEN_MAX=131072`**,
  or it can stop before its first build.

The rest is in the owed list of `docs/work/p5.md` Results, including the
owner's calibration sitting, which would also convert P4's record.

## Conventions

- **Languages.** Python 3.12+ for the engine (`src/baumeister/`), managed
  with uv, formatted with ruff, type-checked with pyright, tested with
  pytest. A small Node package for the renderer (`renderer/`). TypeScript
  for the studio (`studio/`) and the eventual bot. See ADR-005 and ADR-020.
- **Target.** Minecraft Java Edition, current stable drop, one DataVersion
  constant. See ADR-015.
- **Prose** in docs and READMEs: plain, direct, no em dashes, no emoji.
- **Code**: no comments unless the code cannot explain itself.
- **`baumeister build` renders.** It writes `iter_01/` with the pictures of
  what it built, so it needs Node, `renderer/node_modules` and the asset
  cache; without them the build fails and removes the run directory. See
  `docs/12-rendering.md`.
- **Run artifacts** (`runs/`) and the build corpus (`corpus/`) are
  gitignored. Vanilla game assets are never committed; they are downloaded
  to a user cache at first run. See ADR-013.
- **Proof.** Our own reader agreeing with our own writer is a round trip,
  not proof. A claim about what the game does is settled only by the paste
  lane: `uv run pytest -m paste`, which brings up the headless fixture
  server in `fixtures/server/` and reads the region back through WorldEdit
  (ADR-022).
  It takes minutes, so it is one of four lanes outside the fast suite.
  The fast suite is `uv run pytest -m "not paste and not assets and not render and not studio"`.
  It takes seconds and starts no container, Node or browser. The paste lane runs
  when the change reaches the registry, the finalizer, the schematic writer
  or delivery. The assets lane needs the downloaded vanilla assets. The
  render lane, `uv run pytest -m render`, needs Node, `renderer/node_modules`
  and the asset cache, and runs the deepslate renderer (P2 D13); it skips
  with a message naming what is missing, and fails instead of skipping under
  `BAUMEISTER_REQUIRE_RENDERER`. The browser lane, `uv run pytest -m studio`,
  uses the built Studio page and Playwright's Chromium against local run
  fixtures. It skips with the missing prerequisite or fails under
  `BAUMEISTER_REQUIRE_STUDIO=1`. Build quality is judged by a human against
  the rubric in `docs/09-evaluation.md`; no command settles it.

## Data rules (important)

This project derives palettes, proportions, retrieval cards, and exemplar
renders from community builds. It does not redistribute builds, and it
does not scrape sites that prohibit automated extraction. Exemplar renders
ship only with the builder's permission. If future code touches the
corpus, read `docs/05-data-strategy.md` first. When in doubt, ship the
derived artifact, not the source build.
