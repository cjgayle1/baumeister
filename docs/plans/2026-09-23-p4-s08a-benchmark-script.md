---
type: plan
title: P4 step 8a, the benchmark loop script
date: 2026-09-23
status: approved
work-order: docs/work/p4.md, step 8 (the script half, per the ledger's 2026-09-23 split)
phase: P4
upstream:
  - docs/work/p4.md, step 8 and the ledger lines "Step 8 is split" and "The sealed recipe"
  - docs/decisions/2026-09-22-p4-skill.md (D4, D7, D10, D15)
  - docs/09-evaluation.md, "The benchmark set" and "The batch runner"
  - the operator's launch notes for p4-s08a-benchmark-script
tags: [plan, benchmarks, harness, sealed]
---

# Plan: P4 step 8a, the benchmark loop script

A script under `benchmarks/` that runs the ten frozen benchmark prompts through headless Claude
Code, one sealed directory per prompt, and collects what each session produced into
`benchmarks/results/<date>-<label>/<prompt-id>/` with a manifest, the session's cost and turn
count, and a summary of the whole set. This step builds and proves the loop without spending on
it: the ten-prompt run is step 8b, held until the owner has scored the step 6 re-run. The loop is
deliberately thin (stdlib plus PyYAML, no scoring, no SDK), because P5 grows it into the scored
runner and needs the collection format more than it needs the orchestration.

**Sources**: the operator's launch notes are the spec for what the loop does and wins over every
other input where they differ. The P4 decisions doc (D4, D10) binds the rest. The work order's
ledger holds the step split and the sealed recipe proved by hand for step 6. `09-evaluation.md`
holds the ten prompts, verbatim.

## Deviations from the decisions doc

- **D4 and work-order step 8: the run is not part of this step.** D4 and step 8 say "then run
  once". From the launch notes ("do NOT run the ten prompts: the work order holds that spend
  until the owner has scored the re-run") and the ledger's 2026-09-23 split, this step builds
  the loop only. Nothing in any phase of this plan starts a Claude session against a real
  model. Step 8b runs it.
- **D10's sealed protocol, the user-level configuration.** D10 defines sealed as a fresh
  directory outside the repository with the wheel, the renderer, the assets and the skill
  installed through `init`. It says nothing about the operator's user-level Claude Code
  configuration (`~/.claude/CLAUDE.md`, user skills, plugins, MCP servers), and a
  `claude -p` session in a fresh directory still loads it. The step 6 re-run, now in flight,
  was launched with the operator's exact command and loads it too. The loop uses the same
  command (launch notes), so the benchmark and the re-run are sealed the same way and stay
  comparable. The leak is recorded in the README and in Not doing, and the script accepts extra
  `claude` arguments (`--claude-arg`, repeatable) so step 8b or P5 can tighten it without a code
  change. This is not a change to D10's words; it is a gap in them, named.

## Decisions made during planning

Made on the owner's behalf in a non-interactive planning pass; each is cheap to reverse.

- **P1. The script is `benchmarks/run.py`.** `09-evaluation.md` already names that path for P5's
  batch runner, and D4 says P5 grows this script into it, so the path is claimed now rather
  than renamed later. One sentence is added to "The batch runner" saying P4's loop lives there.
- **P2. PyYAML in the dev dependency group** (`pyyaml`, `types-pyyaml`). The file is named
  `prompts.yaml` by `09-evaluation.md` and the launch notes, the project has no YAML parser, and
  a hand-rolled parser for a frozen file is worse than a dev dependency. The script runs from
  the checkout under `uv run`, so the dev group is enough; nothing in the wheel changes.
- **P3. Each prompt carries an explicit, frozen `id`** that names its result directory
  (`stone-cottage`, not a slug derived from the text), so an id never moves when the list grows.
- **P4. `--session-id <uuid>` is added to the operator's command.** The script generates the
  id, so a session that times out (and so prints no JSON) can still be found in
  `~/.claude/projects/*/<uuid>.jsonl`. It changes nothing the model sees. Everything else in
  the argv is the launch notes' command verbatim.
- **P5. What is collected.** The delivered run directory whole, the session's whole
  `blueprints/` directory (blueprint and notes), `session.json` and `session.err` verbatim, and
  for every other build the session made only its name and lint numbers in the manifest. Every
  run directory whole would be about 2.4 MB a build, roughly 190 MB a set at the eight-build
  budget, which is too much to commit; the delivered one is what the owner scores. The session
  transcript is not copied (the renders it read are inlined in it) and its path is recorded.
- **P6. Which run is "delivered".** In order: the last `runs/<name>/final.schem` path in the
  session's final message (finish checklist item 6 makes it the last line printed); else the
  `runs/<name>` under the notes file's `## Delivered` heading; else the newest run directory.
  The manifest records which rule chose it.
- **P7. Re-runnable means resumable.** Running the script again with the same label and date
  skips every prompt whose manifest says `delivered` and re-runs every other one in a freshly
  rebuilt sealed directory; `--force` re-runs delivered ones too; `--only` picks prompts.
  Every session attempt, including superseded ones, is appended to the set's `costs.jsonl`, so
  a retry never hides what the failed attempt cost.
- **P8. The wheel is built fresh into `dist/` by default** (`uv build --wheel`), because the
  wheel carries the hand-written skill and a stale one would benchmark an old `SKILL.md`.
  `--wheel PATH` uses a given wheel instead. The manifest records the wheel's name and sha256
  and the checkout's commit and dirty flag.
- **P9. Sequential, one prompt at a time.** Parallelism is two invocations with disjoint
  `--only` lists on the same label; appends to `costs.jsonl` are single lines and the summary is
  rebuilt from the manifests, so they do not collide.
- **P10. A per-set spend stop, off by default.** `--stop-at-usd N` stops starting new prompts
  once the set's recorded spend reaches N, and marks the rest `skipped`. The ledger's $150 cap
  counts step 6 and step 7 as well, which the script cannot see, so step 8b sets the number.
- **P11. `--provision-only`.** Builds every selected sealed directory and runs `init`, and
  stops before `claude`. It is how this step proves the sealed recipe end to end with zero
  spend, and how step 8b can check all ten directories before it spends.
- **P12. The sealed root defaults to `~/sealed/`**, beside the step 6 directory
  `~/sealed/p4-s06-rerun/`, as `~/sealed/<date>-<label>/<id>/`. The script refuses a sealed root
  inside any git work tree, and only ever deletes a sealed directory that carries its own
  marker file.
- **P13. The session timeout defaults to 180 minutes**, overridable. On timeout the whole
  process group is killed, the manifest says `timeout`, the cost is recorded as unknown, and the
  set moves on.

## Current state

- No `benchmarks/` directory exists. `docs/09-evaluation.md:9-26` holds the ten prompts and the
  frozen rule; `docs/09-evaluation.md` "The batch runner" names `benchmarks/run.py` and
  `benchmarks/results/<date>-<label>/` for P5.
- The sealed recipe (`docs/work/p4.md`, ledger line "The sealed recipe"): a directory outside
  any repository; `uv venv --python 3.12` (the system python is 3.14 with no ensurepip, so
  `python -m venv` fails); the wheel from `dist/`; a copy of `renderer/` with its
  `node_modules` (72 MB); `BAUMEISTER_RENDERER` exported at it; the shared asset cache under
  `~/.cache/baumeister`; `baumeister init --claude` in a working subdirectory, which reports
  three prerequisites complete and prints `ready to build`.
- Step 6's sealed directory, provisioned by hand and running as this plan is written:
  `~/sealed/p4-s06-rerun/{.venv, renderer, build/, session.json, session.err}`, launched as
  `claude -p '<prompt>' --model opus --permission-mode bypassPermissions --output-format json`
  from `build/`, stdout to `session.json`, stderr to `session.err`. This is the layout the loop
  mirrors.
- `baumeister init` (`src/baumeister/cli.py:272-315`) writes the skill into
  `.claude/skills/baumeister/` and the critic into `.claude/agents/`, scaffolds `blueprints/`,
  `.gitignore` and `AGENTS.md`, prints the prerequisite lines to stderr, and exits 1 with
  `not ready to build: ...` when one is missing. The script trusts the exit code, not the text.
- The renderer is found by `BAUMEISTER_RENDERER`, else `renderer/` beside the package
  (`src/baumeister/render/runner.py:43,137`); from a wheel the fallback misses, so the variable
  is required.
- `BAUMEISTER_RUNS_DIR` (`src/baumeister/run.py:55`) redirects where builds land, and
  `BAUMEISTER_HARNESS` overrides the harness the manifest records. Both must be absent from a
  sealed session's environment.
- Under `uv run`, `PATH` starts with the checkout's `.venv/bin` and `VIRTUAL_ENV` points at it,
  so a bare `baumeister` in a child process resolves to the editable checkout install unless
  the sealed venv is put first and the checkout's is removed.
- A run directory (`src/baumeister/run.py`, sample `runs/20260923-160645-swatch/`):
  `manifest.json`, `prompt.txt`, `events.jsonl`, `final.schem`, `iter_01/{blueprint.py,
  lint.json, views.json, renders/*.png}`. Names are `YYYYMMDD-HHMMSS-<slug>`, so they sort by
  time. About 2.4 MB each.
- `lint.json` (schema 1): top-level `clean`, `findings` (the total count), `checks` (nine,
  each with `count`), and `raw` with `share`, `ceiling`, `over`.
- The skill (`skills/baumeister/SKILL.md`) makes the session write `blueprints/<slug>.py` and
  `blueprints/<slug>.notes.md`, name the delivered run under `## Delivered` in the notes, and
  print `runs/<run>/final.schem` as its last line. The budget is eight builds.
- `claude -p --output-format json` (Claude Code 2.1.280, probed on this box) prints one object
  with `type`, `subtype` (`success` or an error subtype), `is_error`, `num_turns`,
  `total_cost_usd`, `duration_ms`, `session_id`, `result` (the final message text),
  `modelUsage` (per model, with `costUSD`, `costBasis`), `subagent_stats`,
  `permission_denials`. On a subscription `costBasis` is `list`: the dollar figure is the list
  price equivalent, not a bill.
- Prior art: `scripts/render_views.py` (argparse `main(argv) -> int`, module docstring as the
  usage), `fixtures/` imported by tests as a package because `pythonpath = ["."]` and it has an
  `__init__.py`; the `renderer` fixture in `tests/conftest.py:245` skips the render lane with a
  message, or fails under `BAUMEISTER_REQUIRE_RENDERER`.
- `pyproject.toml`: pyright `include = ["src", "tests", "scripts", "fixtures"]`; ruff covers the
  whole tree except `docs` and `skills`; no YAML parser in any dependency group.
- `renderer/node_modules` is gitignored, so a Factory worktree has none. Anything that copies
  the renderer from a worktree must be pointed at the main checkout's.

## End state

- `benchmarks/prompts.yaml` holds the ten prompts of `09-evaluation.md` verbatim and in order,
  each with a frozen id, the first being `a stone cottage with a mossy roof`, under a comment
  saying prompts are appended and never edited. A test holds the file and the doc to the same
  list.
- `uv run python benchmarks/run.py --label <label>` would run every prompt: fresh wheel, one
  sealed directory each, `init --claude`, the headless session, collection into
  `benchmarks/results/<date>-<label>/<id>/`, a manifest per prompt, `costs.jsonl` and
  `summary.md` per set. One prompt failing in any way does not stop the others. Re-running with
  the same label resumes.
- `--provision-only --only stone-cottage` against the main checkout's renderer builds a sealed
  directory in which `init` says `ready to build` and a bare `baumeister` resolves to the
  sealed venv, and records it, spending nothing.
- The fast suite covers the loop end to end against a fake `claude` and a fake provisioner:
  delivered, session error, timeout, resume, `--force`, `--stop-at-usd`, the delivered-run
  rules, the sealed environment. The render lane covers real provisioning.
- `benchmarks/README.md` says how to run the set again, resume it, run it in two halves, check
  provisioning without spending, and read a result directory and the summary.
- No Claude session was run against a real model by this step.

## Not doing

- **Running the ten prompts, or any prompt against a real model.** Step 8b, after the owner's
  step 6 scores (launch notes, ledger).
- **Scoring, pairwise comparison, the Agent SDK.** P5 (D4, `09-evaluation.md`).
- **Tightening the sealed session's user-level configuration by default.** Comparability with
  the step 6 re-run wins in P4; `--claude-arg` is the lever for whoever decides otherwise. The
  candidate flags (`--setting-sources`, `--strict-mcp-config`) are unverified for what they
  exclude and are not asserted anywhere.
- **Collecting every build's run directory whole, or the transcript.** Size (P5 of the planning
  decisions); the transcript's path is recorded.
- **Parallel sessions inside one invocation.** P9 of the planning decisions.
- **Editing `docs/work/p4.md`.** The status table and the ledger are the driving session's at
  landing.
- **A `.gitignore` rule for `benchmarks/results/`.** Whether step 8b commits the set is 8b's
  call; about 25 MB of renders a set is the number it decides on.
- **The OpenCode harness in the loop.** Step 7 is a single sealed session run by hand (D5).

## Approach

A standalone developer script, outside `src/`, like `scripts/`: it never ships in the wheel and
touches the engine only through the CLI inside the sealed directory. No module of the engine
changes, so no seam of the building API, the pipeline or delivery is touched; the paste lane and
the assets lane are not implicated.

The script is a package (`benchmarks/__init__.py`) so the tests import it as `benchmarks.run`,
the same way they import `fixtures.coverage`. Its shape is five plain functions and one loop,
with two seams the tests replace: the provisioner (a callable that turns an empty sealed
directory into a ready one and returns the session environment) and the `claude` executable (a
path, so a test points it at a fake script). Everything between them, the session call, the
timeout, collection, the manifest, the costs and the summary, is real code under test.

```python
PROMPTS_FILE: Final = Path(__file__).with_name("prompts.yaml")
RESULTS_DIR: Final = Path(__file__).with_name("results")
MANIFEST_SCHEMA: Final = 1
MARKER: Final = ".baumeister-bench"


@dataclass(frozen=True)
class Prompt:
    index: int  # 1-based position in prompts.yaml; frozen with the list
    id: str     # the result directory's name
    text: str   # verbatim, passed to claude -p unchanged


class Status(StrEnum):
    DELIVERED = "delivered"                # session ended, a run with final.schem was collected
    NO_RUN = "no-run"                      # session ended, no run directory exists
    SESSION_ERROR = "session-error"        # nonzero exit, is_error, or stdout not the JSON object
    TIMEOUT = "timeout"                    # killed at --timeout-minutes; cost unknown
    PROVISION_FAILED = "provision-failed"  # venv, wheel, renderer copy or init failed; no session
    PROVISIONED = "provisioned"            # --provision-only stopped here
    SKIPPED = "skipped"                    # --stop-at-usd reached before this prompt started
    INTERRUPTED = "interrupted"            # Ctrl-C; the set stops after recording it


Provisioner = Callable[[Path, "Config", TextIO], dict[str, str]]
"""(sealed directory, config, log) -> the session environment; raises ProvisionFailed."""


def load_prompts(path: Path = PROMPTS_FILE) -> tuple[Prompt, ...]: ...
def sealed_env(base: Mapping[str, str], sealed: Path, checkout: Path) -> dict[str, str]: ...
def provision(sealed: Path, config: Config, log: TextIO) -> dict[str, str]: ...
def run_session(work: Path, prompt: Prompt, env: Mapping[str, str], config: Config,
                result: Path) -> SessionOutcome: ...
def collect(work: Path, outcome: SessionOutcome, result: Path) -> Collected: ...
def run_set(prompts: Sequence[Prompt], config: Config,
            provisioner: Provisioner = provision) -> int: ...
def main(argv: list[str]) -> int: ...
```

The sealed environment is a pure function so it can be tested without a venv:

- starts from the invoking environment;
- removes `VIRTUAL_ENV`, every `BAUMEISTER_*` key, `CLAUDECODE` and `CLAUDE_CODE_ENTRYPOINT`
  (a set launched from a Claude Code session and one launched from a terminal must look the
  same to the session), and every `PATH` entry that is the checkout's `.venv/bin`;
- sets `VIRTUAL_ENV=<sealed>/.venv`, prepends `<sealed>/.venv/bin` to `PATH`, and sets
  `BAUMEISTER_RENDERER=<sealed>/renderer`.

Provisioning, in order, each command's argv and output appended to `provision.log`, any failure
raising `ProvisionFailed` with the command that failed:

1. refuse unless `<sealed>` is empty or missing, or carries `MARKER` (then remove it whole);
   create it with `MARKER` inside;
2. `uv venv --python 3.12 <sealed>/.venv`;
3. `uv pip install --python <sealed>/.venv/bin/python <wheel>`;
4. copy `<renderer>` to `<sealed>/renderer`, `node_modules` included, `out/` excluded,
   symlinks preserved;
5. create `<sealed>/work` and run `baumeister init --claude` there under the sealed environment;
   a nonzero exit is a failure (it names the missing prerequisite);
6. check that `shutil.which("baumeister", path=env["PATH"])` is `<sealed>/.venv/bin/baumeister`,
   and log `baumeister --version`.

The session:

```python
argv = [config.claude, "-p", prompt.text, "--model", config.model,
        "--permission-mode", "bypassPermissions", "--output-format", "json",
        "--session-id", session_id, *config.claude_args]
```

run with `cwd=<sealed>/work`, the sealed environment, stdout to `<result>/session.json`, stderr
to `<result>/session.err`, `start_new_session=True`, and on timeout `os.killpg` of the group
(then a short wait and `SIGKILL`). The outcome carries the exit code, whether it timed out, the
parsed object when stdout is one JSON object, and the start and end times.

Collection reads `<sealed>/work` and writes the result directory:

```
benchmarks/results/<date>-<label>/
  summary.md             one row per prompt in prompts.yaml order, and the totals; rebuilt
                         from the manifests and costs.jsonl after every prompt
  costs.jsonl            one line per session attempt, appended, never rewritten
  <id>/
    manifest.json        what ran, what it cost, what came out (schema below)
    session.json         claude -p stdout, verbatim
    session.err          claude -p stderr, verbatim
    provision.log        every provisioning command and its output
    blueprints/          the session's blueprints/ directory, whole: <slug>.py, <slug>.notes.md
    run/                 the delivered run directory, whole
```

The per-prompt manifest, schema 1. Every path in it is relative to the result directory, and
each manifest stands alone, so the set-wide facts are repeated in every one:

```json
{
  "schema": 1,
  "set": "2026-09-24-p4-baseline",
  "index": 1,
  "id": "stone-cottage",
  "prompt": "a stone cottage with a mossy roof",
  "status": "delivered",
  "error": null,
  "started_at": "2026-09-24T10:00:00-05:00",
  "finished_at": "2026-09-24T11:12:00-05:00",
  "sealed_dir": "~/sealed/2026-09-24-p4-baseline/stone-cottage",
  "baumeister": {"wheel": "baumeister-0.1.0-py3-none-any.whl", "wheel_sha256": "...",
                 "commit": "a96245f...", "dirty": false},
  "harness": {"claude_version": "2.1.280 (Claude Code)", "model": "opus",
              "argv": ["claude", "-p", "..."], "session_id": "...",
              "transcript": "~/.claude/projects/.../<session_id>.jsonl"},
  "session": {"exit_code": 0, "timed_out": false, "subtype": "success", "is_error": false,
              "num_turns": 57, "cost_usd": 12.34, "duration_ms": 4321000},
  "delivered": {"run": "20260924-104501-stone-cottage", "chosen_by": "session",
                "schematic": "run/final.schem", "lint": "run/iter_01/lint.json",
                "blueprint": "run/iter_01/blueprint.py",
                "lint_findings": 0, "lint_clean": 9, "raw_share": 0.012},
  "notes": ["blueprints/stone-cottage.notes.md"],
  "builds": [{"run": "20260924-101502-stone-cottage", "lint_findings": 7, "raw_share": 0.03}]
}
```

Invariants: `delivered` is null unless `status` is `delivered`; `session` is null when no
session started; `cost_usd` is null when unknown (timeout, unparseable stdout), never zero;
`builds` lists every run directory under `<sealed>/work/runs/` in name order, delivered one
included; `chosen_by` is one of `session`, `notes`, `latest`; `transcript` is the first match of
`~/.claude/projects/*/<session_id>.jsonl` or null.

A `costs.jsonl` line: `{"set", "id", "started_at", "status", "cost_usd", "num_turns",
"duration_ms", "session_id"}`, appended once per attempt that started a session.

`summary.md`: a table (index, id, status, turns, cost, minutes, delivered run, lint findings,
raw share) and three totals: the latest attempts' cost, all attempts' cost from `costs.jsonl`,
and the number of attempts whose cost is unknown.

The command line (argparse, `main(argv) -> int`, the pattern of `scripts/render_views.py`):

| Option | Default | Meaning |
|---|---|---|
| `--label` | required | the set's name; the directory is `<date>-<label>` |
| `--date` | today | resume a set started on another day |
| `--only` | all | comma-separated ids; an unknown id is a usage error |
| `--force` | off | re-run prompts already `delivered` |
| `--provision-only` | off | build the sealed directories and run `init`, then stop |
| `--model` | `opus` | passed to `claude --model` (ledger: all ten on Opus) |
| `--timeout-minutes` | 180 | per session |
| `--stop-at-usd` | none | stop starting prompts once the set's recorded spend reaches it |
| `--claude-arg` | none | repeatable, appended to the `claude` argv |
| `--claude` | `claude` | the executable; tests point it at a fake |
| `--wheel` | build fresh | use this wheel instead of `uv build --wheel` into `dist/` |
| `--renderer` | `<checkout>/renderer` | the renderer copied into each sealed directory |
| `--sealed-root` | `~/sealed` | refused when inside a git work tree |
| `--results-root` | `benchmarks/results` | where the set directory goes |

Exit codes: 0 when every prompt this invocation attempted ended `delivered` (or `provisioned`
under `--provision-only`), 1 otherwise, 2 for a usage error or a refused sealed root, 130 on
Ctrl-C after the interrupted prompt is recorded. A prompt's failure of any kind is caught,
recorded in its manifest with `error` set to one line, and the loop moves to the next prompt;
only Ctrl-C stops the set.

## Phase 1: The frozen prompt set

The list comes first because everything downstream is keyed by its ids, and because the one
property that must never break (the file equals the doc) is cheap to pin before any loop exists.

### Changes

#### Dependencies

**File**: `pyproject.toml`, `uv.lock`
**Change**: `uv add --dev pyyaml types-pyyaml`; add `"benchmarks"` to pyright's `include`.

#### The prompt set

**File**: `benchmarks/__init__.py` (empty), `benchmarks/prompts.yaml`
**Change**: a header comment, then a list of mappings with `id` and `prompt`, in the doc's order:

```yaml
# The benchmark set of docs/09-evaluation.md, frozen. New prompts are appended as new entries
# with new ids and are never edited, reordered or removed, so results stay comparable across
# phases. An id names the prompt's result directory and never changes.
- id: stone-cottage
  prompt: a stone cottage with a mossy roof
- id: timber-house
  prompt: a two-story timber-framed house with an attic
- id: chapel
  prompt: a small chapel with a bell tower
- id: blacksmith
  prompt: a blacksmith's workshop with a chimney
- id: farmhouse
  prompt: a farmhouse with an attached barn
- id: watchtower
  prompt: a watchtower with an interior spiral stair
- id: tavern
  prompt: a tavern with a ground-floor common room and rooms above
- id: well-house
  prompt: a well house and a small storage shed
- id: mill
  prompt: a mill by a stream, water excluded
- id: gatehouse
  prompt: a gatehouse with a walkway
```

Quote a prompt only where YAML needs it (the comma in the mill prompt does not).

#### The loader

**File**: `benchmarks/run.py`
**Change**: the module docstring (what the script is, the one-line usage, that it never ships
in the wheel and never calls a model itself), `Prompt`, `load_prompts`. `load_prompts` refuses,
with a message naming the entry, anything that is not a list of mappings with exactly a string
`id` matching `^[a-z0-9]+(-[a-z0-9]+)*$` and a non-empty string `prompt`, and duplicate ids.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_benchmark_run.py -k prompts` passes, including: the prompts in
      file order equal the bullet list under `## The benchmark set` in `docs/09-evaluation.md`
      (parsed from the doc, not copied into the test); the first is
      `a stone cottage with a mossy roof`; there are ten; ids are unique and slug-shaped; a
      malformed file (a missing `prompt`, a duplicate id) is refused naming the entry.
- [x] `uv run pyright` is clean with `benchmarks` included.
- [x] `uv sync --locked` succeeds.

### Missions

- M1 · the frozen prompt set and its loader
  class: specified · deterministic
  taste: low · difficulty: low
  writes: `benchmarks/__init__.py`, `benchmarks/prompts.yaml`, `benchmarks/run.py`,
  `tests/test_benchmark_run.py`, `pyproject.toml`, `uv.lock`
  pattern: `scripts/render_views.py` for the module shape; `tests/test_reference_prose.py` for a
  test that reads a doc
  forbid: editing any prompt's words; editing `docs/09-evaluation.md`'s list
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: The loop, collection and the set record

The whole loop against fakes: after this phase every behaviour the launch notes ask for is
proved in seconds, with only real provisioning left.

### Changes

#### The loop

**File**: `benchmarks/run.py`
**Change**: `Status`, `Config` (a frozen dataclass of the options table), `sealed_env`,
`run_session`, `collect`, `run_set`, `main`, the manifest, `costs.jsonl` and `summary.md` as
specified under Approach. `provision` exists with its signature and raises `NotImplementedError`
until Phase 3; `main` wires it. Specifics that carry decisions:

- `run_set` computes the set directory, reads each selected prompt's existing manifest, and
  skips a `delivered` one unless `--force`, printing one line per prompt either way.
- Before each prompt, when `--stop-at-usd` is set and the sum of known costs in `costs.jsonl`
  for this set is at or above it, the prompt and every later one get a `skipped` manifest
  (only when they have no `delivered` one already) and the loop ends.
- A prompt's old result directory is removed and rewritten whole when the prompt runs again;
  its earlier attempts survive only as `costs.jsonl` lines, by design.
- Each prompt runs inside one `try`: `ProvisionFailed` gives `provision-failed`, any other
  exception gives `session-error` with the exception's one-line text in `error`, and in every
  case the manifest, the costs line (when a session started) and `summary.md` are written
  before the next prompt. `KeyboardInterrupt` kills the session's process group, writes an
  `interrupted` manifest and the summary, and returns 130.
- Status after a session: `timeout` when it timed out; `session-error` when the exit code is
  nonzero, stdout is not one JSON object, or `is_error` is true; else `delivered` when a
  delivered run was found and holds `final.schem`, else `no-run`. Collection runs in every case
  where a session started, so a failed session still leaves its blueprints and whatever run it
  managed.
- The delivered-run rules of planning decision P6. The `result` regex is
  `runs/([^/\s`'"]+)/final\.schem` and the last match wins; the notes rule reads the first
  `runs/<name>` under `## Delivered` in the notes file; a named run that does not exist under
  `<sealed>/work/runs/` falls through to the next rule.
- `claude --version` is read once per invocation, before the first prompt, in the invoking
  environment; a failure there records `null`, not an abort.
- The checkout's commit and dirty flag come from `git rev-parse HEAD` and
  `git status --porcelain` in the script's own checkout.

**File**: `tests/test_benchmark_run.py`
**Change**: tests against a fake provisioner (creates `<sealed>/work`, writes the marker,
returns `sealed_env` of the test environment) and a fake `claude`: an executable Python script
written into `tmp_path` with `#!<sys.executable>`, whose behaviour is chosen by the prompt text
or an environment variable the test sets. Its delivering mode writes
`blueprints/<slug>.py`, `blueprints/<slug>.notes.md` with a `## Delivered` section, two run
directories under `runs/` with `manifest.json`, `final.schem` and `iter_01/lint.json` in the
real schema-1 shape, and prints a JSON object shaped like the probe above whose `result` ends
on `runs/<second>/final.schem`.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_benchmark_run.py` passes in seconds, covering at least:
  - a delivering session: the result directory holds `manifest.json`, `session.json`,
    `session.err`, `provision.log`, `blueprints/` with both files and `run/` with
    `final.schem` and `iter_01/lint.json`; the manifest has `status: delivered`,
    `chosen_by: session`, the fake's cost and turns, both builds in `builds`, relative paths
    that exist;
  - the delivered-run fallbacks: no path in `result` picks the notes' run (`notes`); neither
    picks the newest run (`latest`); a named run that does not exist falls through;
  - a failing session (exit 1, garbage stdout) is `session-error` with `cost_usd` null, and the
    next prompt in the same set still runs and delivers;
  - a session that exits 0 with no `runs/` is `no-run`;
  - a sleeping fake with a timeout of a fraction of a second (the timeout is taken in seconds
    internally, so the test can set it small) is `timeout`, and no child process survives it;
  - a provisioner that raises is `provision-failed`, with no costs line;
  - a second invocation skips the delivered prompt and re-runs the failed one; `--force`
    re-runs both; `costs.jsonl` then holds one line per attempt and `summary.md` totals all of
    them;
  - `--stop-at-usd` below the first prompt's cost marks every later prompt `skipped`;
  - `--only` with an unknown id exits 2 before anything runs;
  - a sealed root inside a `git init`ed directory is refused with exit 2;
  - `sealed_env` removes `VIRTUAL_ENV`, `BAUMEISTER_RUNS_DIR`, `BAUMEISTER_HARNESS`,
    `CLAUDECODE` and the checkout's `.venv/bin` from `PATH`, puts the sealed `.venv/bin` first
    and sets `BAUMEISTER_RENDERER`;
  - the argv the fake receives is the launch notes' command plus `--session-id <uuid>` and any
    `--claude-arg` values, in that order.
- [x] `uv run pyright` and `uv run ruff check .` are clean.

### Missions

- M2 · the loop against fakes
  class: specified · deterministic
  taste: med · difficulty: med
  writes: `benchmarks/run.py`, `tests/test_benchmark_run.py`
  pattern: `scripts/render_views.py` for the argparse main; `src/baumeister/run.py` for the
  manifest's `as_dict` and schema style; `tests/test_cli_init.py` for tmp-directory tests
  forbid: invoking the real `claude` anywhere, in code paths the tests reach or in the
  implementer's own shell; touching anything under `src/`
  stop: Phase 2 Automated criteria
  depends on: M1

## Phase 3: Real provisioning, the README, and the proof

Provisioning is the one piece the fakes cannot prove, and the README is how step 8b and P5 use
the loop without reading its code.

### Changes

#### Provisioning

**File**: `benchmarks/run.py`
**Change**: `provision` per the six steps under Approach, and the wheel step of `main`: unless
`--wheel` is given, `uv build --wheel --out-dir <checkout>/dist` once per invocation, then the
newest `baumeister-*.whl` in `dist/`; its sha256 is computed once.

**File**: `tests/test_benchmark_run.py`
**Change**: one `@pytest.mark.render` test using the `renderer` fixture from
`tests/conftest.py` (so it skips, or fails under `BAUMEISTER_REQUIRE_RENDERER`, exactly as the
lane does): builds the wheel into `tmp_path`, provisions a sealed directory under `tmp_path`,
and asserts `init` exited 0, `provision.log` contains `ready to build`, the returned
environment resolves `baumeister` to the sealed venv, and the sealed directory holds the
marker, `.venv`, `renderer/node_modules` and `work/.claude/skills/baumeister/SKILL.md`.

#### The README

**File**: `benchmarks/README.md`
**Change**: plain prose, no em dashes, in this order:

1. What this is: the P4 loop of D4 over the frozen set; it runs headless Claude Code with the
   skill, one sealed directory per prompt, and scores nothing; P5 grows it.
2. Before a run: the prerequisites on the running machine (`uv`, Node, `renderer/node_modules`
   in the checkout or `--renderer`, `baumeister assets fetch` done, `claude` logged in), and
   `--provision-only` as the zero-spend check.
3. Running a set, resuming it (same `--label`, and `--date` across midnight), `--only`,
   `--force`, running two halves side by side, `--stop-at-usd`, `--timeout-minutes`.
4. What sealed means here, with the recipe, and the named gap: the session still loads the
   operator's user-level Claude Code configuration, as the step 6 re-run did, and
   `--claude-arg` is how to change that.
5. Reading a result: the directory tree, every manifest field with its meaning, the status
   values, which rule chose the delivered run, where the transcript is, and that the render set
   to score is under `run/iter_01/renders/`.
6. Reading the set: `summary.md`, `costs.jsonl`, and that `cost_usd` is the list-price figure
   Claude Code reports, which on a subscription is not what was billed.
7. Adding a prompt: append to `prompts.yaml` and to `09-evaluation.md`'s list, with a new id;
   never edit one.

#### The doc

**File**: `docs/09-evaluation.md`
**Change**: one sentence at the start of "The batch runner": P4's thin loop lives at
`benchmarks/run.py` already, over headless Claude Code with no scoring, and
`benchmarks/README.md` says how to run it. The prompt list is not touched.

### Success criteria

Automated:

- [x] `uv run pytest -m render tests/test_benchmark_run.py` passes on a machine with the
      renderer's `node_modules` and the asset cache (it skips with the lane's message in a
      worktree without them).
- [x] The zero-spend proof, from the worktree, against the main checkout's renderer:
      `uv run python benchmarks/run.py --label validate --only stone-cottage --provision-only --renderer ~/Projects/baumeister/renderer --sealed-root /tmp/p4s08a-sealed --results-root /tmp/p4s08a-results`
      exits 0; `/tmp/p4s08a-results/<today>-validate/stone-cottage/manifest.json` has
      `status: provisioned` and a `baumeister.wheel_sha256`; its `provision.log` contains
      `ready to build`; `/tmp/p4s08a-sealed/<today>-validate/stone-cottage/work/.claude/skills/baumeister/SKILL.md`
      exists. Running the same command again rebuilds the sealed directory and exits 0.
- [x] `grep -c '—' benchmarks/README.md` prints 0.

Manual:

- [ ] Read `benchmarks/README.md` cold and check that a reader could run step 8b from it alone.

### Missions

- M3 · real provisioning, the README and the proof
  class: specified · deterministic
  taste: med · difficulty: med
  writes: `benchmarks/run.py`, `benchmarks/README.md`, `tests/test_benchmark_run.py`,
  `docs/09-evaluation.md`
  pattern: the ledger's sealed recipe in `docs/work/p4.md` and `~/sealed/p4-s06-rerun/` for the
  layout; `README.md` and `docs/12-rendering.md` for prose register
  forbid: running `benchmarks/run.py` without `--provision-only`; any `claude` session; editing
  `docs/work/p4.md`; writing into `benchmarks/results/` of the checkout (use `--results-root`)
  stop: Phase 3 Automated criteria
  depends on: M2

## Validation Commands

Fastest first. No expensive final-gate check (a production build) is configured for this repo,
so none runs.

- `uv sync --locked`
- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run baumeister reference --check` (untouched by this step, cheap, and CI runs it)
- `uv run pytest tests/test_benchmark_run.py` (the new tests; seconds)
- `uv run pytest -m "not paste and not assets"` (the fast suite plus the render lane, which
  skips in a worktree without `renderer/node_modules`)
- `uv run pytest -m render tests/test_benchmark_run.py` (real provisioning; skips without the
  renderer's `node_modules` and the asset cache)
- `uv run python benchmarks/run.py --label validate --only stone-cottage --provision-only --renderer ~/Projects/baumeister/renderer --sealed-root /tmp/p4s08a-sealed --results-root /tmp/p4s08a-results`
  exits 0 and writes a `provisioned` manifest (the zero-spend end-to-end proof; no session
  starts)

The paste lane is omitted: nothing here reaches the registry, the finalizer, the schematic
writer or delivery. The assets lane is omitted: the asset cache is read by `init` inside the
sealed directory and never changed.

Never run `benchmarks/run.py` without `--provision-only` in validation: that starts Opus
sessions, which is step 8b's spend.

## Testing

The seams are the provisioner and the `claude` executable; everything between them is real.
Fast tests drive `run_set` end to end with a fake of each, in `tmp_path`, so they are outside
any repository by construction and take seconds. The fake `claude` writes real schema-1
`lint.json` and run manifests, so collection is tested against the shapes the engine actually
writes, and its JSON matches the fields probed from Claude Code 2.1.280. The one test that
needs the real world (uv, a wheel, the renderer's `node_modules`, the asset cache) sits in the
render lane behind the existing `renderer` fixture, and the provision-only command proves the
same thing from the command line with nothing faked. The prompt-set test parses
`09-evaluation.md` rather than copying its list, so an edit to either side fails it.

## Migration notes

A new dev dependency (`pyyaml`, `types-pyyaml`); `uv sync` after pulling. Nothing else.

## Manual test steps

1. From the main checkout: `uv run python benchmarks/run.py --label smoke --provision-only`.
   Expect ten `provisioned` lines, `~/sealed/<today>-smoke/<id>/` for each id, and
   `benchmarks/results/<today>-smoke/summary.md` listing ten `provisioned` rows. Then
   `rm -rf ~/sealed/<today>-smoke benchmarks/results/<today>-smoke`.
2. In one sealed directory: `cd ~/sealed/<today>-smoke/stone-cottage/work`,
   `PATH=../.venv/bin:$PATH BAUMEISTER_RENDERER=../renderer baumeister init --claude` prints
   `nothing to write` and `ready to build`, and `git rev-parse` fails (no repository).
3. Optional, spends about a dollar or two, and is the driving session's call rather than the
   implement phase's: one real prompt on a cheap model to see collection against a real
   session, `--label smoke-haiku --only stone-cottage --model haiku --timeout-minutes 20`.
   Expect a manifest with a numeric `cost_usd` and `num_turns`, and a `delivered` or `no-run`
   status depending on how far the small model gets.

## Status notes

- 2026-09-23 Approved in the non-interactive plan phase of `p4-s08a-benchmark-script` after one
  pass; the planning decisions P1 to P13 were made on the owner's behalf and are listed above.
