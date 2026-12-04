---
type: plan
title: The renderer says why it stopped
date: 2026-09-18
status: approved
work-order: docs/work/p2.md, step 4
phase: P2
upstream:
  - docs/work/p2.md, step 4 (its done-condition, "the render lane green in CI", is what this run meets)
  - docs/decisions/2026-09-18-p2-renderer.md (D11, D13, D14)
  - docs/plans/2026-09-18-p2-s04-view-contract.md (the contract this repairs one half of)
  - The operator's launch note of 2026-09-18 (the failing Actions run, the reproduction, the fix)
tags: [plan, renderer, job-file, errors, ci]
---

# Plan: The renderer says why it stopped

When the renderer cannot draw, whoever asked should be told why. Today that reason travels on
stderr, and on a GitHub Actions runner something between Node and Python eats it: the process
exits 1 and the message is gone, so the only thing the engine can say is "the renderer refused
your job and said nothing". This plan moves the reason onto stdout, where every successful
render already reports itself and where the evidence says nothing is lost. Node catches its own
faults at the top level and prints a small JSON object saying what kind of failure it was, which
view was being drawn, and what the underlying error said; Python reads stdout first and uses that
reason when it is there, falling back to the stderr text it prints today only when stdout holds
nothing readable. Nothing about a successful render changes.

**Sources**:

- **The operator's launch note**, which is the highest authority here and names both the defect
  and the fix: catch at the top level in `renderer/src/headless.ts`, print a discriminated
  `ok:false` object on stdout before exiting non-zero, parse stdout first in
  `src/baumeister/render/runner.py`, keep `RenderFailed` and keep its message shape for the
  stdout-silent case, make sure the handler also covers a throw from the deepslate renderer
  constructor, and do not weaken the assertion instead. Scope is `renderer/src/`,
  `src/baumeister/render/` and `tests/test_render_lane.py`.
- `docs/decisions/2026-09-18-p2-renderer.md`: binding. **D11** already makes a JSON result on
  stdout the contract between Python and Node; this plan applies that same rule to the failing
  direction rather than inventing a channel. **D13** governs what the render lane asserts.
  **D14** is why the lane runs in `ci.yml` at all, and is untouched.
- `docs/work/p2.md` Ledger, 2026-09-18: the owed step-5 line about the render lane flaking at
  roughly one run in thirty inside the deepslate renderer constructor. That flake is not chased
  here; this channel is what will make it readable when it is.

## Current state

Measured on `feat/p2-s04-view-contract` today, in
`~/Projects/baumeister-p2-s04-view-contract`.

### What broke

GitHub Actions run 35401862281, job `render` on that branch: 7 of 8 render tests passed.
`tests/test_render_lane.py::test_a_job_pointed_at_an_empty_cache_is_a_render_failed` failed with

```
assert 'no blockstates' in 'the renderer refused .../job.json and exited 1; it said on stderr: (nothing)'
```

So Node exited 1 with an empty stderr and the reason was lost. Locally the same bad job prints
its message to stderr correctly through `xvfb-run -a node src/headless.ts <job>`,
`npm run --silent render -- <job>` and plain `node src/headless.ts <job>`, exit 1 each time
(reproduced here today, all three). Local `xvfb-run` is xvfb `2:21.1.22-1ubuntu1` and its script
runs the command with stderr inherited (`/usr/bin/xvfb-run:200`), so it is not the culprit on
this machine. **What eats stderr on the runner is not known and is not investigated here**: the
point of the fix is that the reason must not depend on the answer.

The decisive evidence for stdout is in the same run. The seven tests that passed all read the
renderer's JSON result off `finished.stdout`, through the identical
`npm run --silent render --` invocation, on that same runner. stdout survives; stderr does not.

### The Node half

- `renderer/src/headless.ts:137` is `main`. It reads and parses the job file outside any
  `try`, calls `renderJob`, writes the result JSON to stdout and returns 0. There is no `catch`
  anywhere in the file. Every failure leaves as an uncaught exception: Node prints a stack to
  stderr and sets exit 1 (`renderer/src/headless.ts:148`, `process.exitCode = main(...)`).
- `renderJob` throws a plain `Error` in two places before any drawing: a job schema that is not
  `SCHEMA` (`renderer/src/headless.ts:25`) and a missing `blockstates` directory under the
  assets root (`renderer/src/headless.ts:32`). The second is the throw the CI test provokes.
- `renderView` (`renderer/src/headless.ts:75`) has one `try`, and it exists only to destroy the
  GL context in a `finally`. A throw from `new OrthographicStructureRenderer(...)` at
  `renderer/src/headless.ts:91` propagates with no view name attached.
- Probed here today: a job whose block carries a palette index past the end of its palette
  throws from inside that constructor, with the stack
  `Structure.toPlacedBlock -> Structure.getBlocks -> ChunkBuilder.updateStructureBuffers ->
  new ChunkBuilder -> new StructureRenderer`. That is the same constructor named in the owed
  step-5 flake line, and it is a deterministic lever on it.
- `renderer/src/job.ts` is the wire, mirrored name for name by `src/baumeister/render/job.py`.
  `SCHEMA` is 2 and governs both directions. `JobResult` has no discriminant field.
- `renderer/src/errors.ts` does not exist. The Python half has
  `src/baumeister/render/errors.py`, fifteen lines, three classes.

### The Python half

- `src/baumeister/render/runner.py:111` is `run_job`. It runs the subprocess, and at
  `runner.py:131` it checks `returncode != 0` **before** looking at stdout at all, raising
  `RenderFailed(_what_went_wrong(path, finished))`. That function (`runner.py:177`) is where
  the `(nothing)` in the CI failure comes from: it can only quote stderr.
- `_payload` (`runner.py:161`) reads the **last** line of stdout and parses it, with two
  messages of its own: "printed nothing" and "last line is not readable JSON".
- `JobResult.of` (`src/baumeister/render/job.py:176`) is deliberately strict and by name: a
  wrong schema, a missing field or a wrong type is a `RenderFailed` naming the field.
- `RenderFailed` (`src/baumeister/render/errors.py:14`) carries a message and nothing else.
  `BaumeisterError` promises the CLI turns any of these into **one line** on stderr
  (`src/baumeister/errors.py:1`), which constrains what a message may contain.
- `RENDER_SCRIPT` (`runner.py:43`) is `("npm", "run", "--silent", "render", "--")`, run with
  `cwd=renderer_root()`. The `xvfb-run` wrapper lives in `renderer/package.json` on purpose, so
  Python never learns what an X display is.
- `tests/test_render_lane.py:270` is the failing test. It is correct as written and stays.

### The reproduction that makes this testable

Verified here today, from `renderer/`:

```
sh -c 'npm run --silent render -- "$0" 2>/dev/null' /tmp/bad.job.json
  -> exit 1, stdout empty, stderr empty          (exactly the Actions failure)
sh -c 'npm run --silent render -- "$0" 2>/dev/null' fixtures/hut_iso_045.job.json
  -> exit 0, the result JSON on stdout           (the success path is unaffected)
```

Monkeypatching `RENDER_SCRIPT` to that `sh -c` form reproduces the runner's condition on a
developer machine, which is what lets this fix be proved by a test rather than by a CI round
trip.

## End state

- `renderer/src/headless.ts` never exits non-zero without first printing a JSON failure object
  on stdout. The object is a discriminated `ok: false` carrying an error `kind`, a `message`,
  the `view` being drawn when there was one, and the original `stack`.
- A throw from the deepslate renderer constructor is caught, tagged `kind: "view"` with the
  view's name, and carries the constructor's own stack.
- `src/baumeister/render/runner.py` reads stdout before it reads the exit code. When the
  renderer named a reason, `RenderFailed` carries it in its message and on a new
  `failure` attribute. When it did not, the message is exactly what it is today.
- `tests/test_render_lane.py` proves the reason survives a wrapper that discards stderr, for
  both an assets failure and a constructor failure, and proves the stdout-silent fallback still
  reads the way it always did.
- `tests/test_render_lane.py::test_a_job_pointed_at_an_empty_cache_is_a_render_failed` passes on
  a GitHub Actions runner, unmodified, and the `render` job is green. Step 4's done-condition is
  met.

## Not doing

- **Chasing what eats stderr on the runner.** The launch note rules it out and the fix is
  designed not to need the answer. If it is ever found, nothing here has to change.
- **Chasing the one-in-thirty deepslate constructor flake.** It is owed to step 5 in the work
  order ledger. This plan makes its message survive; it does not retry, and it does not add a
  retry to `run_job`.
- **Retrying a crashed view.** Also step 5's, for the same reason: the retry belongs where the
  build knows a run directory is at stake.
- **Touching `.github/workflows/ci.yml` or `paste.yml`.** The launch note forbids it. The lane
  already runs; the test inside it is what was wrong.
- **Touching `views/`, the view grammar, or the `views.json` sidecar schema.** Out of scope by
  the launch note, and unrelated: nothing about a successful render changes.
- **Weakening the failing assertion.** Explicitly forbidden, and it would hide the defect rather
  than fix it.
- **Bumping the wire schema past 2.** See D-P1 below.
- **Adding fast-lane unit tests for the new parser.** The launch note scopes tests to
  `tests/test_render_lane.py`. See D-P8 and the owed line in Migration notes.

## Approach

The seam is the one D11 already drew: **the job file out, one JSON line back on stdout**. Python
and Node share no memory, no exceptions and no file handles; they share a job file and a line of
JSON. The defect is that the seam was only half specified. Success had a shape; failure had no
shape at all and fell back on an out-of-band channel that a wrapper is free to drop. The fix is
to finish the seam rather than to widen it: the same stream, the same schema number, one more
message kind on it.

That keeps three properties the package already has.

- **Node still knows nothing about levels, sections or view names beyond the string in the job.**
  Nothing in this change teaches it anything new; it learns only to say "I stopped, here is why".
- **Platform knowledge stays in `renderer/package.json`.** `RENDER_SCRIPT` is unchanged in
  production. The `sh -c` form appears only inside a test, as a monkeypatch.
- **`src/baumeister/render/` stays the only package in the engine that knows a subprocess
  exists.** The new value and the new attribute are exported from `render/__init__.py` and
  nothing outside reaches past it.

Two mirrored files gain a mirrored concept. `renderer/src/errors.ts` is created as the twin of
`src/baumeister/render/errors.py`, holding the one error class Node throws and the one function
that turns anything thrown into the wire object. The four failure kinds are spelled identically
on both sides, which is the same discipline `job.ts` and `job.py` already keep.

The prior art to follow is already in the repo: `JobResult.of` for a reader that refuses a
payload by name, `views/names.py` `CameraKind` for a `StrEnum` over a small closed set of wire
words, and `renderer/src/job.ts` for the comment-free, type-first shape of the wire file.

One invariant is new and matters more than the rest: **the failure channel must not be able to
fail.** `JobResult.of` is strict because a typo there becomes a silently wrong picture. The
failure reader is the opposite: a reason that cannot be parsed puts us back where this run
started, so anything unreadable becomes part of the message instead of an exception.

## Deviations from the decisions doc

None of D1 to D16 is contradicted. Two are extended by the launch note, which wins where it
amends an input:

- **D11** says Node "prints a JSON result with per-view facts on stdout". The launch note extends
  that to both outcomes: stdout carries a discriminated result, `ok: true` for a render and
  `ok: false` for a refusal. This is the decision applied to the case it did not spell out, not a
  departure from it.
- **D13** lists what the render lane asserts about pictures. The launch note adds assertions
  about the failure channel to the same lane. No golden is introduced and no existing assertion
  is relaxed.

## Decisions made during planning

The procedure is interactive and this run is not, so these were settled here rather than asked.

- **D-P1 · The wire schema stays 2.** The job direction is unchanged, and the success result
  gains one field (`ok: true`) that a by-name reader ignores. Python branches only on
  `ok is False`, so a new engine reading an old renderer and an old engine reading a new renderer
  both still work. Bumping would force every checked-in fixture job under `renderer/fixtures/`
  to be rewritten for a change that breaks nobody, and `renderer/fixtures/` is outside the
  launch note's scope.
- **D-P2 · Four failure kinds: `job`, `assets`, `view`, `renderer`.** They are the four places a
  throw can come from and they are what a caller would branch on. `view` is the one that earns
  its keep: step 5 must tell "one picture crashed, draw it again" from "this job is wrong, stop",
  and matching on a kind is honest where matching on message text is not.
- **D-P3 · `renderJob` keeps throwing; only `main` catches.** `renderer/test/render.test.ts`
  asserts `assert.throws(() => renderJob(lost), /no blockstates .../)`, and that test is outside
  this run's scope and must keep passing unchanged. Keeping the throw in the library and the
  catch at the entry point is also the right shape: the entry point owns the process, so the
  entry point owns the exit code and the report.
- **D-P4 · `RenderFailed` gains an optional `failure` attribute.** The type is kept, as the
  launch note requires, and every existing construction still works. The attribute is what lets
  step 5 read `failure.kind` and `failure.view` without parsing English.
- **D-P5 · The stack rides on the wire, but only one frame of it reaches the message.**
  `BaumeisterError` promises the CLI turns it into one line on stderr, so a multi-line message
  would break a contract the whole engine keeps. The message carries the first `at ...` frame,
  which names the fault site (`at new StructureRenderer (...StructureRenderer.js:67:29)`) and is
  what makes the owed flake searchable in a CI log. The whole stack stays on
  `RenderFailure.stack` for anyone who wants it.
- **D-P6 · The regression test wraps the real renderer in a shell that discards stderr.** It is
  the only way to reproduce the runner's condition here, it was verified today to reproduce it
  exactly, and it tests the property that actually matters: the reason arrives without stderr.
  It assumes a POSIX `sh`; the render lane already only runs on Linux and macOS.
- **D-P7 · The stdout-silent fallback names a signal when the exit code is negative.** The
  message shape is kept for every ordinary exit code, as the launch note requires; a negative
  code only ever meant "killed", and "killed by SIGSEGV" is the difference between a diagnosable
  GL crash and a number. This is the one case where no JSON can be printed, so the fallback is
  all there is.
- **D-P8 · Every new test goes in `tests/test_render_lane.py`.** The launch note scopes tests to
  that file. It means the new tolerant parser has no fast-lane coverage; it is covered in CI by
  the `render` job on every push (D14). Recorded as owed, below.
- **D-P9 · Node still writes the human message to stderr too.** Someone running
  `npm run render -- job.json` by hand should still see a readable error, and a second copy costs
  nothing. stdout is written first, so if the stderr write fails the reason is already out.

## Phase 1: Node prints why it stopped

The Node half is first because the Python half cannot be proved without it, and because on its
own it is safe: Python's behaviour is unchanged, since stderr still carries the message on this
machine.

### Changes

#### The wire

**File**: `renderer/src/job.ts`
**Change**: Add the failure half of the contract and make the result discriminated. `SCHEMA`
stays 2 (D-P1). The four kind strings are the wire's closed set and are spelled the same in
Python.

```ts
export type ErrorKind = 'job' | 'assets' | 'view' | 'renderer'

export type JobFailure = {
  schema: 2
  ok: false
  error: {
    kind: ErrorKind
    message: string
    view?: string
    stack?: string
  }
}

export type JobResult = {
  schema: 2
  ok: true
  // ...every field it has today, unchanged
}

export type JobOutcome = JobResult | JobFailure
```

#### What Node throws, and what it prints

**File**: `renderer/src/errors.ts` (new, the twin of `src/baumeister/render/errors.py`)
**Change**: One error class that carries a kind and, when there is one, a view name; and one
function that turns anything at all into the wire object. `failureOf` is total: it is handed
whatever was thrown, including a string, `null`, or a value with a hostile getter, and it always
returns a `JobFailure`. It never throws, because the thing it exists to prevent is a reason that
does not arrive.

```ts
export class RenderError extends Error {
  readonly kind: ErrorKind
  readonly view: string | undefined
  constructor(kind: ErrorKind, message: string, view?: string, options?: { cause?: unknown })
}

export function failureOf(thrown: unknown): JobFailure
```

`failureOf` rules:

- a `RenderError` gives its own `kind` and `view`; every other value gives kind `renderer`.
- `message` is the error's message, or `String(thrown)` when it is not an `Error`, or a fixed
  `'the renderer stopped and said nothing'` when even that is empty.
- `stack` prefers the `cause`'s stack over the wrapper's, because the cause is the fault site.
  Omitted when there is none.

**File**: `renderer/src/headless.ts`
**Change**: four edits.

1. The two `throw new Error(...)` in `renderJob` become `RenderError`s, kind `job` for the
   schema mismatch and kind `assets` for the missing blockstates. **The message text is not
   changed**, because `renderer/test/render.test.ts` matches both by regex and that file is out
   of scope.
2. `renderJob`'s returned object gains `ok: true`.
3. `renderView` wraps its body so a throw is tagged with the view it was drawing, and the GL
   context is still destroyed. The `catch` must sit outside the existing `try`/`finally` so it
   also covers `sideFor`, `new Structure`, the PNG encode and the file write, not only the draw.

```ts
function renderView(view: JobView, loaded: LoadedResources, budget: ImageBudget, outDir: string): ViewResult {
  try {
    // ...the body it has today, unchanged, including its try/finally around the GL context
  } catch (thrown) {
    throw new RenderError('view', messageOf(thrown), view.name, { cause: thrown })
  }
}
```

4. `main` becomes the one place that catches, and the one place that decides an exit code. Every
   non-zero exit prints a `JobFailure` on stdout first, then the human text on stderr (D-P9).
   `process.exitCode` is still what sets the code, so Node flushes both streams before it goes.

```ts
function main(argv: string[]): number {
  const jobPath = argv[0]
  if (jobPath === undefined) {
    return report(new RenderError('job', 'usage: node src/headless.ts <job file>'), 2)
  }
  try {
    const job = JSON.parse(readFileSync(jobPath, 'utf8')) as Job
    process.stdout.write(`${JSON.stringify(renderJob(job))}\n`)
    return 0
  } catch (thrown) {
    return report(thrown, 1)
  }
}

function report(thrown: unknown, code: number): number {
  const failure = failureOf(thrown)
  process.stdout.write(`${JSON.stringify(failure)}\n`)
  process.stderr.write(`${failure.error.stack ?? failure.error.message}\n`)
  return code
}
```

No `process.on('uncaughtException')` handler is added: everything in this entry point is
synchronous and `main`'s `catch` covers all of it, so a global handler would be unreachable.

### Success criteria

Automated (run from the repository root; the renderer lane needs `renderer/node_modules` and a
populated asset cache):

- [x] `npm --prefix renderer run check` is clean
- [x] `BAUMEISTER_REQUIRE_ASSETS=1 npm --prefix renderer test` passes with `renderer/test/` and
      `renderer/fixtures/` unmodified, which is what proves `renderJob` still throws the same two
      messages and still returns the same result fields
- [x] The implementer writes `/tmp/failure_channel.py` and `uv run python /tmp/failure_channel.py`
      prints `ok` and exits 0. It must, from `renderer/`, using
      `sh -c 'npm run --silent render -- "$0" 2>/dev/null'` so **stderr is discarded**, and with
      `out_dir` pointed at a temporary directory in every case:
      - take `renderer/fixtures/hut_iso_045.job.json` with `assets_root` replaced by
        `/nowhere/minecraft`, and assert exit 1, stderr empty, and the last stdout line parses as
        JSON with `ok is False`, `error["kind"] == "assets"` and `"no blockstates"` in
        `error["message"]`
      - take the same fixture with one block's palette index replaced by `len(palette) + 5`, and
        assert exit 1, stderr empty, `error["kind"] == "view"`, `error["view"] == "iso_045"`,
        `"invalid palette index"` in `error["message"]` and `"StructureRenderer"` in
        `error["stack"]`
      - take the same fixture with `schema` replaced by `1`, and assert `error["kind"] == "job"`
      - take the fixture unchanged, and assert exit 0 and a last stdout line with `ok is True`
        and one view named `iso_045`

Manual (needs a human):

- [ ] `cd renderer && npm run render -- fixtures/hut_iso_045.job.json` with an empty cache still
      reads as a plain error in the terminal, not only as a line of JSON

### Missions

- M1 · The failure object on stdout
  class: specified · deterministic
  taste: med · difficulty: med
  writes: renderer/src/errors.ts, renderer/src/job.ts, renderer/src/headless.ts
  pattern: src/baumeister/render/errors.py (the shape and voice of a small errors module, which
  this mirrors in TypeScript), renderer/src/job.ts (the type-first, comment-free wire file it
  extends), renderer/src/context.ts (a tiny module with one job and one exported function)
  forbid: src/**; tests/**; fixtures/**; docs/**; .github/**; scripts/**; renderer/test/**;
  renderer/fixtures/**; renderer/package.json; renderer/package-lock.json; renderer/README.md;
  renderer/tsconfig.json; any change to the two existing throw messages in `renderJob`; any
  change to `SCHEMA`; any new dependency; any `import ... from 'gl'` outside
  renderer/src/context.ts; any retry of a failed view; any clipping, level detection or view
  name parsing in TypeScript
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: Python reads the reason

With the reason on stdout, the engine reads it. This phase is where the CI test turns green, and
where the fallback the launch note asked to preserve is pinned by a test so nobody quietly
rewrites it later.

### Changes

#### The wire, Python side

**File**: `src/baumeister/render/job.py`
**Change**: Add the mirror of `JobFailure`. `FailureKind` is a `StrEnum` over the same four
words as `ErrorKind`, following `views/names.py`'s `CameraKind`. `RenderFailure.of` is the
tolerant twin of `JobResult.of`: strict reading is right for a result and wrong for a reason.

```python
FRAME_LIMIT: Final = 200


class FailureKind(StrEnum):
    JOB = "job"
    ASSETS = "assets"
    VIEW = "view"
    RENDERER = "renderer"


@dataclass(frozen=True)
class RenderFailure:
    """The renderer's own account of why it stopped, read off stdout."""

    kind: FailureKind
    message: str
    view: str | None
    stack: str | None

    @classmethod
    def of(cls, payload: object) -> RenderFailure | None:
        """This payload read as a failure, or None when it is not one.

        Tolerant where `JobResult.of` is strict. A reason that cannot be parsed puts the caller
        back where it started, so an unreadable field becomes part of the message rather than an
        exception, and only `ok is False` decides that this is a failure at all.
        """

    def frame(self) -> str | None:
        """The first `at ...` line of the stack, trimmed to FRAME_LIMIT.

        One line, because `BaumeisterError` promises the CLI turns a message into one line on
        stderr. It is enough to name the fault site, which is what a low-rate crash in the GL
        stack needs from a CI log.
        """
```

`of` rules, in order:

- not a `dict`, or `payload.get("ok")` is not exactly `False`: return `None`.
- `kind`: the matching `FailureKind` when `error["kind"]` is one of the four, else
  `FailureKind.RENDERER`.
- `message`: `error["message"]` when it is a non-empty `str`, else `repr(payload)`.
- `view`, `stack`: the value when it is a `str`, else `None`.
- an `error` that is not a `dict` is not a refusal to parse: kind `renderer`, message
  `repr(payload)`.

#### What `RenderFailed` carries

**File**: `src/baumeister/render/errors.py`
**Change**: `RenderFailed` keeps its name, its base and its one-argument construction, and gains
an optional structured reason. The import is under `TYPE_CHECKING` with
`from __future__ import annotations`, because `job.py` already imports `RenderFailed` from here
and a runtime import would close the cycle.

```python
class RenderFailed(RenderError):
    """The renderer ran and did not come back with a result.

    `failure` is the reason the renderer named on stdout, and None when the reason had to be read
    off stderr or there was none.
    """

    def __init__(self, message: str, failure: RenderFailure | None = None) -> None:
        super().__init__(message)
        self.failure = failure
```

#### Reading stdout first

**File**: `src/baumeister/render/runner.py`
**Change**: `run_job` looks for a named reason before it looks at the exit code. Everything after
that is exactly what it does today, including both of `_payload`'s messages and the text of
`_what_went_wrong`.

```python
def run_job(path: Path) -> JobResult:
    """Run the renderer over one job file and read the JSON it prints on stdout."""
    finished = _finished(path)
    failure = _failure(finished.stdout)
    if failure is not None:
        raise RenderFailed(_why_it_refused(path, failure), failure)
    if finished.returncode != 0:
        raise RenderFailed(_what_went_wrong(path, finished))
    return JobResult.of(_payload(path, finished))
```

- `_finished(path)` is the existing `subprocess.run` call with its two `except` clauses, lifted
  out unchanged so `run_job` reads as four lines. The timeout path is untouched.
- `_failure(stdout)` takes the last non-blank line, tries `json.loads`, and returns
  `RenderFailure.of(payload)`. Empty stdout, a last line that is not JSON, and a payload without
  `ok: False` all return `None` and change nothing: the old behaviour is what follows. Its
  docstring says why stdout is read first, naming the Actions run.
- `_why_it_refused(path, failure)` composes one line:
  `the renderer refused <path> (<kind>): <message>`, with ` while drawing <view>` before the
  bracket when there is a view, and `; it broke at <frame>` appended when `failure.frame()` is
  not None. `"no blockstates"` still appears in it, so the CI test passes unmodified.
- `_what_went_wrong` keeps its wording, with the exit code rendered through a new `_exited(code)`
  that returns the number for any code at or above zero and `"<code> (SIGSEGV)"` for a negative
  one, falling back to the bare number when the signal number is not one `signal.Signals` knows
  (D-P7).

**File**: `src/baumeister/render/__init__.py`
**Change**: export `FailureKind` and `RenderFailure` and add both to `__all__`, so step 5 reads
the kind through the package's import surface rather than reaching into a module.

#### Tests

**File**: `tests/test_render_lane.py`
**Change**: five tests added, the existing eight unchanged. A module-level constant holds the
wrapper that reproduces the runner:

```python
DEAF_TO_STDERR: Final = ("sh", "-c", 'npm run --silent render -- "$0" 2>/dev/null')
"""The renderer with its stderr thrown away.

Actions run 35401862281 exited 1 from the `render` job with an empty stderr and the reason lost.
What eats it there is not known; this is the condition, reproduced, so the tests below prove the
reason arrives without it.
"""
```

1. `test_the_reason_survives_a_wrapper_that_eats_stderr`: monkeypatch
   `baumeister.render.runner.RENDER_SCRIPT` to `DEAF_TO_STDERR`, render a cobblestone solid
   against `AssetCache(root=tmp_path / "nowhere", drop=DROP)`, and assert the raised
   `RenderFailed` has `"no blockstates"` in its message and `failure.kind is FailureKind.ASSETS`.
   This is the regression test for the CI failure.
2. `test_a_view_that_crashes_names_the_view_and_where_it_broke`: write a job with `write_job`,
   then rewrite `job.json` so one block of `iso_045` carries a palette index past the end of its
   palette, monkeypatch `RENDER_SCRIPT` to `DEAF_TO_STDERR`, and call `run_job` on it. Assert
   `failure.kind is FailureKind.VIEW`, `failure.view == "iso_045"`, `"invalid palette index"` in
   the message, `"StructureRenderer"` in `failure.stack`, and that `failure.frame()` appears in
   `str(exc)` so the fault site reaches a CI log.
3. `test_a_good_job_still_comes_back_with_stderr_thrown_away`: the same monkeypatch, a small
   solid, one `iso_045`. One view, one file, `failure` never raised. This is what proves the fix
   did not move the success path onto a channel that is also at risk.
4. `test_a_renderer_that_says_nothing_on_stdout_still_quotes_stderr`: monkeypatch
   `RENDER_SCRIPT` to `("sh", "-c", 'echo "the wrapper fell over" >&2; exit 1')` and assert the
   message is the old shape, `"exited 1"` and
   `"it said on stderr: the wrapper fell over"`, with `failure is None`. This pins the shape the
   launch note asked to keep.
5. `test_a_renderer_that_says_nothing_at_all_still_says_so`: `("sh", "-c", "exit 1")`, and assert
   `"(nothing)"` is in the message and `failure is None`.

### Success criteria

Automated:

- [x] `uv run ruff check .` and `uv run ruff format --check .` are clean
- [x] `uv run pyright` is clean
- [x] `uv run pytest -m "not paste and not assets and not render"` passes, unchanged in count
- [x] `BAUMEISTER_REQUIRE_RENDERER=1 BAUMEISTER_REQUIRE_ASSETS=1 uv run pytest
      tests/test_render_lane.py -v` passes, all thirteen tests, including
      `test_a_job_pointed_at_an_empty_cache_is_a_render_failed` **with its assertion unmodified**
- [x] `git diff --stat` touches no file outside `renderer/src/`, `src/baumeister/render/` and
      `tests/test_render_lane.py`
- [x] `uv run python scripts/render_views.py fixtures/hut.py /tmp/p2s4fix --seed 1` still writes
      seven PNGs and `views.json`, unchanged in behaviour

Manual (needs a human or a browser):

- [ ] The pull request for this branch is opened and the `render` job on GitHub Actions is green,
      with `test_a_job_pointed_at_an_empty_cache_is_a_render_failed` passing on the runner. This
      is step 4's done-condition and it is the only check that cannot be run here.

### Missions

- M2 · Reading the reason, and the lane that proves it
  class: specified · deterministic
  writes: src/baumeister/render/job.py, src/baumeister/render/errors.py,
  src/baumeister/render/runner.py, src/baumeister/render/__init__.py,
  tests/test_render_lane.py
  taste: med · difficulty: med
  pattern: src/baumeister/render/job.py (`JobResult.of`, the strict reader this one is the
  deliberate opposite of, and the `as_dict`/`of` shape), src/baumeister/views/names.py
  (`CameraKind`, a `StrEnum` over a small closed set of wire words),
  tests/test_render_lane.py (the module's existing voice, its `renderer` fixture and its
  `pytest.raises` style)
  forbid: renderer/**; .github/**; docs/**; fixtures/**; scripts/**; src/baumeister/views/**;
  src/baumeister/cli.py; src/baumeister/pipeline.py; src/baumeister/run.py; pyproject.toml;
  tests/test_render_job.py; tests/conftest.py; any change to the assertion in
  `test_a_job_pointed_at_an_empty_cache_is_a_render_failed`; any change to the wording of
  `_what_went_wrong` or of either message in `_payload`; any change to `RENDER_SCRIPT` outside a
  monkeypatch inside a test; any retry of a failed view; any new dependency; any change to
  `JOB_SCHEMA`
  stop: Phase 2 Automated criteria
  depends on: M1

## Validation Commands

In order, fastest first. Real commands for this repository.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest -m "not paste and not assets and not render"` (the fast suite; seconds, no
  container, no Node, no network)
- `npm --prefix renderer run check` (the renderer type-checks)
- `BAUMEISTER_REQUIRE_ASSETS=1 npm --prefix renderer test` (the renderer's own invariants, none
  of which this change may move; needs the asset cache)
- `BAUMEISTER_REQUIRE_RENDERER=1 BAUMEISTER_REQUIRE_ASSETS=1 uv run pytest -m render -v` (the
  render lane, the one that was red in CI; needs Node, `renderer/node_modules` and the asset
  cache; about a minute)
- `uv run python scripts/render_views.py fixtures/hut.py /tmp/p2s4fix --seed 1` (writes seven
  PNGs and `views.json`; proves the success path is untouched end to end)

Not run, and why:

- `uv run pytest -m paste` is omitted. Nothing here touches the registry, the finalizer, the
  schematic writer or delivery; no file under `src/baumeister/schematic/`,
  `src/baumeister/finalize/`, `src/baumeister/registry/` or `delivery.py` is in either mission's
  write set.
- `uv run pytest -m assets` is omitted. The render lane reads the asset cache, but nothing here
  changes what is fetched or extracted; the drop pin and the expected counts are untouched.
- There is no production build or final-gate check configured in this repository.

Never `uv run pytest` unqualified: it pulls in the paste lane and the render lane and turns a
seconds-long gate into a multi-minute one.

## Testing

The tests sit at the seam, in `tests/test_render_lane.py`, and every one of them drives a real
subprocess. That is deliberate. The defect was never in either half on its own; both halves were
correct and the message died between them. A unit test on either side would have stayed green
through the whole outage. The only test that could have caught this is one that runs the real
renderer through a wrapper behaving the way the runner's did, which is what
`DEAF_TO_STDERR` is.

Prior art in the repo for this kind of test: the module's existing
`test_a_job_pointed_at_an_empty_cache_is_a_render_failed`, which already drives the real
renderer at a bad job and asserts on the message; and `tests/conftest.py`'s `renderer` fixture,
whose skip-or-fail rule under `BAUMEISTER_REQUIRE_RENDERER` is what stops CI silently skipping
the lane.

Phase 1's proof is deliberately a script rather than a Node test, because
`renderer/test/render.test.ts` is outside this run's scope and because what needs proving is what
comes out of the process, not what `renderJob` returns.

## Migration notes

Nothing on disk changes. No job file, no `views.json` and no run directory written by the current
code is read differently.

Both directions of the wire stay compatible during the phase gap: a schema 2 result without `ok`
is still read as a result, and a schema 2 result with `ok: true` is read by a reader that ignores
unknown fields. So M1 landing before M2 breaks nothing, and a stale `renderer/node_modules` or an
old checkout of one half never produces a wrong picture.

Add one line to the Ledger of `docs/work/p2.md` when this lands, in the run that commits it:

- owed (step 5): `RenderFailure.of` is a pure parser with no fast-lane coverage, because this run
  was scoped to `tests/test_render_lane.py`. Move its cases into `tests/test_render_job.py` when
  step 5 next touches that file.

## Manual test steps

1. From `renderer/`, with a populated asset cache, run
   `npm run render -- fixtures/hut_iso_045.job.json`. It should print a JSON line ending in
   `"ok":true` (or beginning with it) and write `out/iso_045.png`. Open the PNG: it is the hut,
   unchanged.
2. Copy that fixture to `/tmp/bad.job.json` with `assets_root` set to `/nowhere/minecraft`, and
   run `npm run render -- /tmp/bad.job.json`. Exit code 1, a readable error in the terminal, and
   a JSON line on stdout with `"ok":false` and `"kind":"assets"`. Pipe it through
   `2>/dev/null | tail -1` and the JSON is still there with nothing else.
3. `uv run python scripts/render_views.py fixtures/hut.py /tmp/p2s4fix --seed 1`. Seven PNGs and
   a `views.json`, same as before this change.
4. Open the pull request for this branch and watch the `render` job on GitHub Actions. It must be
   green, and `test_a_job_pointed_at_an_empty_cache_is_a_render_failed` must pass on the runner.
   That is step 4's done-condition; nothing on this machine can stand in for it.

## Status notes

- 2026-09-18 Approved as written, non-interactively, inside a Factory `plan` phase. The
  procedure's questions were settled against the launch note and the code and are recorded under
  Decisions made during planning; the launch note's scope was followed exactly, and the one place
  it costs something (no fast-lane coverage for the new parser) is recorded as owed to step 5.
