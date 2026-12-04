---
type: plan
title: The engine reads the renderer's stdout a line at a time
date: 2026-09-18
status: approved
work-order: docs/work/p2.md, step 4
phase: P2
upstream:
  - docs/work/p2.md, step 4 (its done-condition, "the render lane is green in CI", is what this run meets)
  - docs/decisions/2026-09-18-p2-renderer.md (D11, D13, D14)
  - docs/plans/2026-09-18-p2-s04-fix-failure-channel.md (the previous fix, whose Python half this corrects)
  - The operator's launch note of 2026-09-18 (the measurement on an Actions runner, and the fix it names)
tags: [plan, renderer, runner, errors, ci]
---

# Plan: The engine reads the renderer's stdout a line at a time

When the renderer cannot draw, whoever asked should be told why, and when it can draw, the
picture should come back. On a GitHub Actions runner neither happens today, and the reason has
now been measured rather than guessed: the `xvfb-run` build on `ubuntu-latest` folds the child's
stderr into its stdout, so what the engine reads is the renderer's one-line JSON answer followed
by a human-readable stack trace, with stderr empty. The engine reads only the last line of
stdout, so it reads a stack frame, fails to parse it, and falls back to quoting an empty stderr.
This plan makes the engine read stdout a line at a time, take the one line that is the contract,
and keep every other line as diagnostic text. It does this for a good result as well as for a
refusal, because the same merge can put Xvfb's own chatter in front of a successful render and
would break a passing build exactly as easily. Nothing about the renderer changes; it was writing
to the right stream all along.

**Sources**:

- **The operator's launch note of 2026-09-18**, which is the highest authority here. It carries
  the measurement (on `ubuntu-latest` with xvfb `2:21.1.12-1ubuntu1.6`, `xvfb-run -a node
  src/headless.ts <bad job>` gives exit 1, stdout holding the JSON failure object followed by the
  stack, and stderr empty; the same command without `xvfb-run` on the same runner separates the
  streams correctly; on this development machine, xvfb `2:21.1.22-1ubuntu1`, the streams stay
  separate under `xvfb-run` too; `subprocess.run` called exactly as `runner.py` calls it confirms
  rc 1, stdout JSON plus stack, stderr empty). It also names the fix, the scope
  (`src/baumeister/render/` and `tests/test_render_lane.py`) and what must not be touched
  (`ci.yml`, `renderer/src/`, `paste.yml`, `views/`, no retry, no diagnostic scripts).
- **`docs/decisions/2026-09-18-p2-renderer.md`**, D11 (one Node process per call, a JSON result
  on stdout), D13 (what the render lane asserts) and D14 (the render lane runs in `ci.yml` on
  every push). The launch note wins on any disagreement; there is none.
- **`docs/plans/2026-09-18-p2-s04-fix-failure-channel.md`**, the previous fix. Its Node half was
  right and stays. Its Python half read the last line of stdout, which is the defect this plan
  removes.

## Current state

The renderer's entry point prints exactly one line of JSON on stdout and then, when it failed,
the human-readable stack on stderr:

- `renderer/src/headless.ts:155` writes `JSON.stringify(renderJob(job))` and a newline on stdout
  for a good render, returning 0.
- `renderer/src/headless.ts:162-166`, `report`, writes `JSON.stringify(failureOf(thrown))` and a
  newline on stdout, then `failure.error.stack ?? failure.error.message` and a newline on stderr,
  returning 1.
- `renderer/src/job.ts:39-64`: both `JobResult` and `JobFailure` carry `schema: 2`. `JobResult`
  carries `ok: true`, `JobFailure` carries `ok: false`. That shared `schema` key is the only
  thing common to both, and it is what makes one line pickable out of many.

The engine reads that stdout twice, and both times it reads only the last line:

- `src/baumeister/render/runner.py`, `_failure(stdout)`: `lines = stdout.strip().splitlines()`
  then `json.loads(lines[-1])`. Under the merge, `lines[-1]` is a stack frame
  (`    at ModuleJob.run (node:internal/modules/esm/module_job:274:25)`), `json.loads` raises
  `ValueError`, and the function returns `None`.
- `src/baumeister/render/runner.py`, `_payload(path, finished)`: the same `lines[-1]` on the
  success path, so a single line of Xvfb chatter printed after a good result would raise
  "the renderer's last line ... is not readable JSON" on a render that worked.
- `src/baumeister/render/runner.py`, `run_job`: asks `_failure` first, then the exit code, then
  `_payload`. With `_failure` returning `None` and the exit code 1, it lands in
  `_what_went_wrong`, whose message quotes `finished.stderr.strip() or '(nothing)'`. On the
  runner stderr is empty, so CI prints "the renderer refused <job> and exited 1; it said on
  stderr: (nothing)" and the reason, which was sitting in `finished.stdout` all along, is thrown
  away.

The existing regression tests reproduce the wrong condition. `tests/test_render_lane.py:73`,
`DEAF_TO_STDERR = ("sh", "-c", 'npm run --silent render -- "$0" 2>/dev/null')`, **discards**
stderr. The runner **merges** it. Discarding leaves stdout holding one clean JSON line, which
`lines[-1]` reads correctly, which is why those tests passed on the runner in the same CI run
that failed. That gap is the whole reason this is fix 2 and not a green build.

Two constraints shape the change:

- `BaumeisterError` (`src/baumeister/errors.py`) promises "the CLI turns any of these into one
  line on stderr". `cli.py`'s `cli_errors` prints `str(error)` verbatim, so a message that
  carries a multi-line stack breaks that promise. `RenderFailure.frame()`
  (`src/baumeister/render/job.py`) exists for exactly this reason: one `at ...` line, capped at
  200 characters.
- `tests/test_render_lane.py` is marked `render` at module level, and CI's fast `test` job runs
  `-m "not paste and not assets and not render"`. A test added to that file runs in the `render`
  job on every push and pull request (D14), not in the fast job.

## End state

- `src/baumeister/render/runner.py` splits the renderer's stdout into the one line that parses as
  a JSON object carrying `schema`, and everything else. The split happens once per call and both
  the success path and the failure path use it.
- A failure object anywhere in stdout, at any position, with any number of stack or Xvfb lines
  around it, produces a `RenderFailed` whose message names the kind, the view, the renderer's own
  message and the fault site, exactly as it does today.
- A good result anywhere in stdout, with noise before or after it, produces the `JobResult` it
  produces today.
- When no line parses, the `RenderFailed` message says so and quotes the whole of both channels,
  because either one may now be carrying everything.
- Every message `RenderFailed` carries is still one line.
- `tests/test_render_lane.py` holds a test that feeds the runner a stdout buffer shaped exactly
  as the runner produced it, and a wrapper that merges stderr into stdout the way the runner's
  `xvfb-run` does, applied to both a refusal and a good render. The `DEAF_TO_STDERR` tests are
  untouched and still pass.
- The `render` job in CI is green on the pull request for this branch.

## Not doing

- **No change to `renderer/src/`.** The measurement says the renderer writes to the correct
  streams. Nothing there is wrong and nothing there is touched.
- **No change to `.github/workflows/ci.yml`.** Making the runner stop merging (dropping
  `xvfb-run`, or pinning a different xvfb) would fix this instance and leave the engine as
  fragile as it is. The engine should survive a wrapper that merges. The owed step-4 line about
  `upload-artifact` taking an absolute path stays owed; this run does not open `ci.yml` to pay
  it, because the launch note forbids touching the file.
- **No retry of a crashed view.** That is owed to step 5 and is recorded in the `docs/work/p2.md`
  Ledger.
- **No `scripts/diag_render.sh` or `scripts/diag_sub.py`.** They were diagnostic, they are not on
  this branch, and they are not added.
- **No new test module.** The launch note scopes tests to `tests/test_render_lane.py`. See D-P4.
- **No change to `views/`, `paste.yml`, or anything in the paste lane.**

## Approach

The seam does not move. `src/baumeister/render/runner.py` is already the only place in the engine
that starts a subprocess for a picture, and the only place that turns the bytes a subprocess
printed into a Python object. The change is entirely inside it, and it is a change of one idea:
**stdout is a stream of lines, not a document.**

Today that idea is absent twice, once in `_failure` and once in `_payload`, and both spellings
guess at which line matters by taking the last one. Replacing both with one reading is the whole
fix. The reading is:

> Walk stdout line by line. The first line that strips to a JSON object carrying a `schema` key
> is the renderer's answer. Every other line, in order, is diagnostic text.

`schema` is the right discriminator because `renderer/src/job.ts` puts it on both `JobResult` and
`JobFailure` and on nothing else, so one rule picks the answer out whichever outcome it is. The
selector deliberately does **not** check the value of `schema`: a mismatched number must still
reach `JobResult.of`, whose `_check_schema` raises "the Node package and the engine are out of
step", which is a much better message than "nothing parsed".

That reading is expressed as one small frozen dataclass, `Spoken`, with the `of` classmethod the
package already uses everywhere (`JobResult.of`, `RenderFailure.of`, `ImageBudget.of`,
`BuildSpace.of`). `run_job` calls it once and then branches on what it holds, so the order the
three outcomes are decided in is visible in one function instead of spread across two parsers.

The diagnostic lines then have somewhere to go. They are joined into one line and quoted in the
error message, because the whole point of the measurement is that on a runner they are the only
copy of the reason in plain English. They are capped only in the one case where the reason has
already arrived by other means; where nothing parsed, the whole of both channels goes in, since
one of them is carrying everything.

Modules and seams, in the vocabulary of `docs/glossary.md`: no new module, no new interface, no
new seam, no change in depth. `render/job.py` (the wire) and `render/errors.py` (what the package
refuses) are not opened. `render/__init__.py`, the package's import surface, is not opened either,
because `Spoken` is a detail of how the runner reads a pipe and nothing outside the package has a
use for it.

## Deviations from the decisions doc

None. D1 to D16 are followed as written, and the launch note does not contradict any of them.

Two decisions are applied to a case they did not spell out, which is recorded here so nobody
reads the plan as reinterpreting them:

- **D11** says Node "prints a JSON result with per-view facts on stdout". It assumes stdout holds
  that and nothing else. The measurement says a wrapper outside our control can put other lines
  on the same stream. Reading stdout line-wise is D11 honoured under a condition it did not
  anticipate, not a departure from it. The wire is unchanged: one JSON object, on stdout, per
  call.
- **D13** lists what the render lane asserts about pictures. The launch note adds assertions
  about how the answer is found in a merged stream to the same lane. No golden is introduced and
  no existing assertion is relaxed or removed.

One thing in the previous plan is superseded:

- `docs/plans/2026-09-18-p2-s04-fix-failure-channel.md` decided that Python reads "the last line"
  of stdout. That was reasonable when the only known hazard was something eating stderr; it is
  wrong under a merge, and it is the defect this plan removes. Its D-P5 (only one stack frame
  reaches the message, because `BaumeisterError` is one line) is **kept** and shapes the cap
  decided in D-P3 below.

## Decisions made during planning

The procedure is interactive and this run is not, so these were settled here rather than asked.
Each is auto-approved after one pass, per the phase contract.

- **D-P1 · The discriminator is the presence of a `schema` key, not its value.** Both outcomes in
  `renderer/src/job.ts` carry it and nothing else in the stream will. Matching on the value would
  turn a version skew between the engine and the Node package into "nothing the renderer printed
  is readable", when `JobResult._check_schema` already has the exact words for it. Matching on
  `ok` instead was rejected: it is a boolean whose absence and whose `true` value mean different
  things, and `schema` is the one key both shapes are guaranteed to have.
- **D-P2 · The first matching line wins, and later ones become noise.** The renderer prints one
  answer per process, so a second is already a contract violation; picking the first is
  deterministic, makes the rule one sentence, and means a stack frame that somehow parses cannot
  displace a real answer that came before it. Preferring a failure over a result was considered
  and rejected: it makes the rule two sentences and defends against something the entry point
  cannot do.
- **D-P3 · The noise is capped in the message only when a reason has already arrived.** When the
  failure object parsed, its `message` and its first stack frame are already in the error, and
  the leftover lines are usually that same stack echoed back by the merge, so they are joined,
  truncated to `NOISE_LIMIT` (400 characters, roughly three frames) and appended. When nothing
  parsed, there is no cap: the launch note asks for the whole of stdout and stderr, and that case
  is the one where the whole of it is the only evidence there is. Either way the message is one
  line, because every channel is joined with `" | "` before it goes in. That is what keeps
  `BaumeisterError`'s promise, which the current `_what_went_wrong` already breaks by inlining
  raw multi-line stderr.
- **D-P4 · The tests stay in `tests/test_render_lane.py`, and the fast-lane gap stays owed.** The
  launch note scopes tests to that file. The consequence is that the new parser, like
  `RenderFailure.of` before it, is proved only in the `render` job. That job runs on every push
  and every pull request (D14), so coverage is not lost, only feedback latency. The owed line the
  previous run wrote against step 5 is extended rather than a second one added. A new unmarked
  module (`tests/test_render_runner.py`) would have run in the seconds-long fast job and is the
  better long-term home; it is out of this run's scope and is named in the owed line.
- **D-P5 · The canned-buffer test does not take the `renderer` fixture.** It needs no Node, no
  `node_modules` and no asset cache; it needs `renderer/package.json` to exist so `renderer_root`
  resolves, and that is in every checkout. Taking the fixture would make the one test that can
  run anywhere skip everywhere the renderer is not installed. It still carries the module's
  `render` marker, which is a small lie about what it needs and the price of D-P4.
- **D-P6 · A wrapper that merges the streams is added beside `DEAF_TO_STDERR`, not instead of
  it.** `2>/dev/null` and `2>&1` are different failure conditions and the first one is the reason
  fix 1 passed its own tests and still failed CI. Both stay. `MERGED_INTO_STDOUT` reproduces the
  runner's topology against the real renderer on a machine whose `xvfb-run` does not merge, which
  is the only way this development box can prove the thing the runner does.
- **D-P7 · The success path gets its own noise test, with noise on both sides of the answer.**
  The launch note calls this out ("would break a passing render just as easily") and it is the
  half that no existing test touches. Noise before the answer is what Xvfb would produce; noise
  after it is what a merged stderr write would produce. One test covers both.
- **D-P8 · `Spoken` lives in `runner.py` and is not exported.** `job.py` is "the wire between
  Python and Node, both directions"; how a pipe's bytes are split into lines is not the wire, it
  is the transport, and the transport is `runner.py`'s subject. `render/__init__.py` is the
  package's import surface and nothing outside the package needs this type.

## Phase 1: One reading of stdout, and the lane that proves it

One phase, because the change is one idea in one file and the tests that prove it cannot be
written against anything else. There is nothing to sequence.

### Changes

#### How stdout is read

**File**: `src/baumeister/render/runner.py`
**Change**: Add the constants, the `Spoken` dataclass and the line quoter. Delete `_failure` and
`_payload`; their two spellings of `lines[-1]` are the defect.

```python
NOTHING: Final = "(nothing)"
JOIN: Final = " | "
NOISE_LIMIT: Final = 400
SCHEMA_KEY: Final = "schema"
OBJECT_START: Final = "{"


@dataclass(frozen=True)
class Spoken:
    """Everything the renderer printed on stdout, split into the answer and the rest.

    stdout is a stream of lines, not a document. On an Actions runner the `xvfb-run` build folds
    the child's stderr into its stdout, so a refusal arrives as the JSON object followed by the
    human-readable stack, with stderr empty; measured 2026-09-18 on ubuntu-latest, xvfb
    2:21.1.12-1ubuntu1.6. Reading the last line reads a stack frame.

    `answer` is the first line that is a JSON object carrying `schema`, which is the one key
    `JobResult` and `JobFailure` both have in `renderer/src/job.ts`, so one rule finds either.
    Its value is not checked here: a schema the engine does not read must still reach
    `JobResult.of`, which says that the Node package and the engine are out of step.
    """

    answer: dict[str, object] | None
    noise: str
    """Every other line, in the order it arrived, newline joined."""

    @classmethod
    def of(cls, stdout: str) -> Spoken: ...
```

```python
def _answer(text: str) -> dict[str, object] | None:
    """This one line read as the renderer's answer, or None.

    The `{` test is not decoration: a merged stack can be hundreds of lines and none of them are
    worth handing to a JSON parser.
    """


def _quoted(text: str, limit: int | None = None) -> str:
    """Any number of lines as one, capped when asked, or NOTHING when there were none.

    `BaumeisterError` promises the CLI turns a message into one line on stderr, and both channels
    can now hold a stack, so every channel that reaches a message comes through here.
    """
```

**Change**: `run_job` reads stdout once and branches on what it holds. The order of the three
outcomes is unchanged: a named reason beats an exit code, and an exit code beats a missing result.

```python
def run_job(path: Path) -> JobResult:
    """Run the renderer over one job file and read the one JSON line it printed on stdout."""
    finished = _finished(path)
    spoken = Spoken.of(finished.stdout)
    failure = RenderFailure.of(spoken.answer)
    if failure is not None:
        raise RenderFailed(_why_it_refused(path, failure, spoken), failure)
    if finished.returncode != 0:
        raise RenderFailed(_what_went_wrong(path, finished, spoken))
    if spoken.answer is None:
        raise RenderFailed(_said_nothing_readable(path, finished, spoken))
    return JobResult.of(spoken.answer)
```

`RenderFailure.of` is already total over `object` and returns `None` for anything that is not a
dict with `ok is False`, so `spoken.answer` being `None` needs no guard of its own.

#### What the messages say

**File**: `src/baumeister/render/runner.py`
**Change**: The three message builders take the split stdout. The substrings the existing tests
match on do not move: `_what_went_wrong` keeps `exited {code}` and
`it said on stderr: {...}` word for word, and `_why_it_refused` keeps its kind, message and
frame in the same order.

```python
def _why_it_refused(path: Path, failure: RenderFailure, spoken: Spoken) -> str:
    """The reason the renderer named, plus whatever else landed on the same stream.

    Capped at NOISE_LIMIT, because the reason is already here: the leftover lines are usually the
    merge echoing back the stack that `failure.stack` holds in full.
    """


def _what_went_wrong(path: Path, finished: subprocess.CompletedProcess[str], spoken: Spoken) -> str:
    """A renderer that exited non-zero and named no reason the engine could read.

    Both channels are quoted whole and uncapped. Either one can now be carrying everything, and
    when neither parsed, all there is to go on is all of it.
    """


def _said_nothing_readable(
    path: Path, finished: subprocess.CompletedProcess[str], spoken: Spoken
) -> str:
    """Exit zero, and no schema line: the renderer says it worked and never said what it drew."""
```

Suggested wording, so the three cases read as one family:

- refused with a reason: `the renderer refused {path}{ while drawing X} ({kind}): {message}{; it
  broke at {frame}}{; it also printed: {noise}}`
- refused with no reason: `the renderer refused {path} and exited {code}; it said on stderr:
  {stderr} and on stdout: {noise}`
- finished with no result: `the renderer finished {path} without printing a schema {JOB_SCHEMA}
  result on stdout, so there is nothing to read; it said on stdout: {noise} and on stderr:
  {stderr}`

**Change**: `_exited` is untouched, including the signal name for a negative code.

#### The lane that proves it

**File**: `tests/test_render_lane.py`
**Change**: Two new wrappers beside `DEAF_TO_STDERR`, two that replay a canned buffer, and the
measured buffer itself.

```python
MERGED_INTO_STDOUT: Final = ("sh", "-c", 'npm run --silent render -- "$0" 2>&1')
"""The renderer with its stderr folded into its stdout.

The condition measured on ubuntu-latest, xvfb 2:21.1.12-1ubuntu1.6: that `xvfb-run` build merges
the child's streams and this box's 2:21.1.22-1ubuntu1 does not. DEAF_TO_STDERR discards stderr,
which leaves one clean JSON line and is why it passed on the runner that failed.
"""

NOISY_STDOUT: Final = (
    "sh",
    "-c",
    'echo "Xvfb: before"; npm run --silent render -- "$0" 2>&1; rc=$?; echo "Xvfb: after"; exit $rc',
)

REPLAYS: Final = ("sh", "-c", 'cat "$0"')
REPLAYS_AND_FAILS: Final = ("sh", "-c", 'cat "$0"; exit 1')
"""Print a canned buffer in place of running the renderer.

The runner passes the job path as `$0`, so the "job file" these are handed is the buffer, and
the test needs no Node, no node_modules and no asset cache.
"""
```

The canned buffer is the shape the runner produced: one JSON object on its own line, then the
stack, and nothing on stderr. Paths and line numbers are illustrative; the shape is not.

```python
MERGED_FAILURE: Final = """\
{"schema":2,"ok":false,"error":{"kind":"assets","message":"no blockstates under /tmp/nowhere/26.2/assets/minecraft: fill the asset cache with \\"uv run baumeister assets fetch\\"","stack":"RenderError: no blockstates under /tmp/nowhere/26.2/assets/minecraft\\n    at renderJob (file:///home/runner/work/baumeister/baumeister/renderer/src/headless.ts:37:11)\\n    at main (file:///home/runner/work/baumeister/baumeister/renderer/src/headless.ts:155:38)"}}
RenderError: no blockstates under /tmp/nowhere/26.2/assets/minecraft: fill the asset cache with "uv run baumeister assets fetch"
    at renderJob (file:///home/runner/work/baumeister/baumeister/renderer/src/headless.ts:37:11)
    at main (file:///home/runner/work/baumeister/baumeister/renderer/src/headless.ts:155:38)
    at file:///home/runner/work/baumeister/baumeister/renderer/src/headless.ts:173:24
    at ModuleJob.run (node:internal/modules/esm/module_job:274:25)
"""
```

Five tests, added at the end of the module:

1. `test_a_stack_merged_into_stdout_still_names_the_reason`. Writes `MERGED_FAILURE` to a file,
   patches `SCRIPT` to `REPLAYS_AND_FAILS`, calls `run_job` on it. Asserts `RenderFailed`;
   `failed.value.failure is not None`; `failure.kind is FailureKind.ASSETS`; `"no blockstates" in
   str(failed.value)`; and that the message is one line (`"\n" not in str(failed.value)`). Takes
   no `renderer` fixture (D-P5). This is the operator's named test and the one that fails against
   today's code.
2. `test_a_result_behind_merged_noise_is_still_read`. A buffer holding a noise line, then a good
   `ok: true` result built with `JOB_SCHEMA` and one `iso_045` view, then another noise line;
   `REPLAYS`; asserts `run_job` returns a `JobResult` whose single view is `iso_045`. No
   `renderer` fixture. This is the half that would break a passing render.
3. `test_a_stream_with_no_schema_line_quotes_both_channels`. Patches `SCRIPT` to a shell that
   prints unparseable text on stdout and something else on stderr and exits 0; asserts the
   message says there is nothing to read and holds text from both channels.
4. `test_the_reason_survives_a_wrapper_that_merges_stderr_into_stdout`. `MERGED_INTO_STDOUT`
   against the real renderer with an empty asset cache, the twin of the existing
   `test_the_reason_survives_a_wrapper_that_eats_stderr`. Takes the `renderer` fixture. Asserts
   `"no blockstates"` and `FailureKind.ASSETS`.
5. `test_a_good_job_survives_noise_merged_into_stdout`. `NOISY_STDOUT` against the real
   renderer, one `iso_045` of a cobblestone solid; asserts the view name comes back and the file
   exists. Takes the `renderer` fixture.

The three existing `DEAF_TO_STDERR` tests are not edited. If any of them needs editing to pass,
the change to `runner.py` is wrong.

### Success criteria

Automated (run from the repository root):

- [x] `uv run ruff check .` and `uv run ruff format --check .` are clean
- [x] `uv run pyright` is clean, in strict mode, with no new `# type: ignore`
- [x] `uv run pytest -m "not paste and not assets and not render"` passes, unchanged in count
- [x] `uv run pytest tests/test_render_lane.py -k "merged or behind_merged or no_schema_line" -v`
      passes **on a checkout with no `renderer/node_modules` and no asset cache**: the three
      canned-buffer tests do not skip
- [x] `git stash` the `runner.py` change and rerun that same command: it **fails**. A regression
      test that passes against the defect is not a regression test, and that is exactly how fix 1
      shipped green tests over a red runner.
- [x] `BAUMEISTER_REQUIRE_RENDERER=1 BAUMEISTER_REQUIRE_ASSETS=1 uv run pytest
      tests/test_render_lane.py -v` passes whole, all eighteen tests, none skipped
- [x] `uv run python scripts/render_views.py fixtures/hut.py /tmp/p2s4fix2 --seed 1` writes seven
      PNGs and a `views.json`, proving the success path end to end is untouched

Manual (needs a human):

- [ ] The pull request for this branch shows the `render` job green on `ubuntu-latest`. Nothing
      on this machine substitutes for it: the merge is a property of the runner's xvfb build.

### Missions

- M1 · Reading stdout a line at a time
  class: specified · deterministic
  taste: med · difficulty: med
  writes: src/baumeister/render/runner.py, tests/test_render_lane.py
  pattern: src/baumeister/render/job.py (`RenderFailure.of`, the tolerant reader whose shape and
  voice `Spoken.of` follows, and the `_problem`/`_said` message helpers), tests/test_render_lane.py
  (the existing `DEAF_TO_STDERR` tests and their `monkeypatch.setattr(SCRIPT, ...)` idiom, which
  the new wrappers extend line for line)
  forbid: renderer/**; .github/**; scripts/**; fixtures/**; docs/** (the plan's own Status notes
  excepted); src/baumeister/views/**; src/baumeister/render/job.py;
  src/baumeister/render/errors.py; src/baumeister/render/sidecar.py;
  src/baumeister/render/__init__.py; any other file under tests/; no retry of a failed view; no
  new dependency
  stop: Phase 1 Automated criteria
  depends on: none

## Validation Commands

In order, fastest first. Real commands for this repository.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest -m "not paste and not assets and not render"` (the fast suite, the one CI's
  `test` job runs; seconds, no container, no Node, no network)
- `uv run pytest -m "not paste and not assets" -v` (the same plus the render lane; on a machine
  without Node or the asset cache the renderer-driven tests skip and the three canned-buffer
  tests added by this plan still run and must pass)
- `uv run pytest tests/test_render_lane.py -v` (the changed file, named explicitly)
- `BAUMEISTER_REQUIRE_RENDERER=1 BAUMEISTER_REQUIRE_ASSETS=1 uv run pytest -m render -v` (the
  render lane against the real renderer, the lane that is red in CI; needs Node,
  `renderer/node_modules` and the asset cache; about a minute)
- `uv run python scripts/render_views.py fixtures/hut.py /tmp/p2s4fix2 --seed 1` (writes seven
  PNGs and `views.json` into `/tmp/p2s4fix2`; proves the success path end to end)

Not run, and why:

- `uv run pytest -m paste` is omitted. Nothing here touches the registry, the finalizer, the
  schematic writer or delivery; the mission's write set is two files, neither of which is
  reachable from the paste lane.
- `uv run pytest -m assets` is omitted. The render lane reads the asset cache, but nothing here
  changes what is fetched or extracted; the drop pin and the expected counts are untouched.
- `npm --prefix renderer run check` and `npm --prefix renderer test` are omitted. No file under
  `renderer/` is in the write set, and the launch note forbids touching `renderer/src/`.
- There is no production build or final-gate check configured in this repository, so no expensive
  final check runs.

Never `uv run pytest` unqualified: it pulls in the paste lane and turns a seconds-long gate into
a multi-minute one.

## Testing

The tests sit at the same seam as the change, in `tests/test_render_lane.py`, and they come in
two kinds on purpose, because the previous fix had only one of them and that is why it shipped.

**Canned-buffer tests** drive `run_job` against a stdout buffer written by hand to the exact
shape the runner produced. They need no Node, no `node_modules` and no asset cache, they pin the
observed bytes rather than a guess at them, and they fail loudly against the current code. Their
weakness is that they can only ever be as true as the measurement behind them, which is why the
measurement is quoted in the docstring with the xvfb version it came from.

**Wrapper tests** drive the real renderer through a shell that reproduces the runner's stream
topology. `DEAF_TO_STDERR` (`2>/dev/null`) already exists and stays; `MERGED_INTO_STDOUT`
(`2>&1`) and `NOISY_STDOUT` are added. These are the ones that would have caught this: the
difference between discarding stderr and merging it is the whole difference between fix 1 passing
its tests and CI staying red. They assume a POSIX `sh`, which the render lane already assumes and
already only runs on Linux and macOS.

Prior art in the repo: the module's own `test_the_reason_survives_a_wrapper_that_eats_stderr` and
`test_a_view_that_crashes_names_the_view_and_where_it_broke`, which are the shape the new tests
copy, and `tests/conftest.py`'s `renderer` fixture, whose skip-or-fail rule under
`BAUMEISTER_REQUIRE_RENDERER` is what stops CI silently skipping the lane.

The one test that matters most is the stash check in the success criteria: run the new tests
against the unmodified `runner.py` and watch them fail. A regression test never seen red proves
nothing.

## Migration notes

Nothing on disk changes. No job file, no `views.json` and no run directory written by the current
code is read differently, and nothing about the wire in `renderer/src/job.ts` moves, so an engine
with this change and a renderer without it, or the reverse, behave exactly as they do today on a
machine whose streams stay separate.

This run is stacked on `feat/p2-s04-fix`, which is ready to land and not yet on `main`. Branch
from `feat/p2-s04-fix`, not from `main`, and open the pull request against the same base so the
`render` job runs with both halves of the fix present. The pull request is what produces the CI
signal at all: `ci.yml` runs on pushes to `main` and on pull requests only, which the Ledger
already records.

Update the owed line the previous run wrote in the Ledger of `docs/work/p2.md`, in the run that
commits this, rather than adding a second one:

- owed (step 5): `RenderFailure.of` and `Spoken.of` are pure parsers with no fast-lane coverage,
  because both runs were scoped to `tests/test_render_lane.py` and that module is marked `render`.
  Move their cases into `tests/test_render_job.py`, or into a new unmarked
  `tests/test_render_runner.py`, when step 5 next touches the render package.

Add one Ledger line for the measurement itself, because it is a fact about the runners that will
outlive this fix:

- 2026-09-18 The `xvfb-run` build on `ubuntu-latest` (xvfb 2:21.1.12-1ubuntu1.6) folds a child's
  stderr into its stdout; this box's 2:21.1.22-1ubuntu1 does not. Measured on a diagnostic
  workflow, both through `node` directly and through `subprocess.run` as `runner.py` calls it.
  Anything the engine reads off a renderer stream must therefore tolerate foreign lines on
  stdout. If a future run ever shows a JSON line **split** by the merge rather than merely
  surrounded by other lines, the answer is to stop merging in `ci.yml`, not to add a scanner that
  reassembles JSON out of a byte stream.

## Manual test steps

1. `BAUMEISTER_REQUIRE_RENDERER=1 BAUMEISTER_REQUIRE_ASSETS=1 uv run pytest -m render -v`. All
   eighteen tests pass, none skipped. The five new ones are named in the output.
2. `uv run python scripts/render_views.py fixtures/hut.py /tmp/p2s4fix2 --seed 1`. Seven PNGs and
   a `views.json`. Open `iso_045.png`: it is the hut, unchanged from before this run.
3. Reproduce the runner's condition by hand. Copy `renderer/fixtures/hut_iso_045.job.json` to
   `/tmp/bad.job.json` with `assets_root` set to `/nowhere/minecraft`, then from `renderer/` run
   `npm run --silent render -- /tmp/bad.job.json 2>&1 | cat`. The JSON line comes first, the
   stack after it. Now run the same job through the engine with the streams merged and read the
   error: it must name `assets`, quote "no blockstates", and be one line.
4. Open the pull request for this branch, based on `feat/p2-s04-fix`, and watch the `render` job
   on GitHub Actions. It must be green, and
   `test_the_reason_survives_a_wrapper_that_merges_stderr_into_stdout` must pass on the runner.
   That is step 4's done-condition, and nothing on this machine can stand in for it.
5. If it is red again, read the job log before changing anything: the new
   `_said_nothing_readable` and `_what_went_wrong` messages now quote both channels whole, so the
   log itself carries the next measurement.

## Status notes

- 2026-09-18 Approved as written, non-interactively, inside a Factory `plan` phase. The
  procedure's questions were settled against the launch note, the measurement it carries and the
  code, and are recorded under Decisions made during planning. The launch note's scope was
  followed exactly. Three things it did not ask for were added and are argued above: a merged
  stream wrapper against the real renderer (D-P6), a noise test on the success path (D-P7), and a
  stash check that proves the new tests fail against the current code. The one place the scope
  costs something, no fast-lane coverage for the new parser, is recorded as owed to step 5.
- 2026-09-18 Phase 1 implemented on `feat/p2-s04-fix2` in one commit. Every Automated criterion
  passed, including the stash check: the three canned-buffer tests fail against the unmodified
  `runner.py` and pass against the new one, and the full render lane is eighteen tests with none
  skipped under `BAUMEISTER_REQUIRE_RENDERER` and `BAUMEISTER_REQUIRE_ASSETS`. Two adaptations,
  both cosmetic: `MERGED_FAILURE` is assembled from its parts rather than pasted as one literal,
  because the JSON line is 454 characters and ruff caps a line at 100; and the Ledger lines the
  Migration notes ask for were written, which the mission's `forbid` list reads as off limits.
  The owed step-5 line was added rather than extended, because the previous run never wrote one.
  The Manual criterion, the `render` job green on the pull request, is the only thing left.
