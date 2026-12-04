---
type: plan
title: Studio step 1, the index
date: 2026-11-29
status: draft
work-order: docs/work/studio.md, step 1
phase: Studio
upstream:
  - docs/work/studio.md, step 1
  - docs/decisions/2026-11-29-studio.md (D2, D3, D5; D7, D10, D11, D14 for what later steps need)
  - docs/11-studio-and-live.md
  - the operator's launch notes for studio-s01-index ("step 1: the index"), 2026-11-29
tags: [plan, studio, index, cli, benchmarks]
---

# Plan: Studio step 1, the index

After this step every `baumeister build` quietly adds its runs folder to a per-user list the
first time it builds there, `baumeister ui import <dir>` adds a folder that already holds runs
or benchmark sets, and `baumeister ui rebuild` turns that list into one SQLite index of every
run: what was asked, how it was built, its lint, the owner's marks and, for a benchmark set, the
set, the arm, the prompt id and the judge's line scores. The index is a disposable copy: delete
it and rebuild, and it comes back the same, because the owner's marks live in a `marks.json`
beside each run, not in the index. Nothing here serves a page; step 2's server reads this index
and writes marks through the module this step adds.

**Sources**: the decisions doc (D2, D3, D5) binds; the work order's step 1 is the scope and its
done line is the stop; `docs/11-studio-and-live.md` is the standing design. The launch notes
("step 1: the index") name the step and amend nothing. Where the work order and the decisions
doc disagree the decisions doc wins; they do not disagree here.

## Deviations from the decisions doc

None of D1 to D15 is departed from. Two readings of the work order are recorded so the builder
does not take the other one:

- **DV1, "manifest schemas 1 and 2" means the benchmark result manifest.** Every run directory's
  `manifest.json` is run manifest schema 1 (`src/baumeister/run.py:39`), on every run on buildbox
  (85 under the repo's `runs/` and the sealed roots, all twelve keys). Schemas 1 and 2 are the
  benchmark result manifest, `<set>/<prompt-id>/manifest.json` (`benchmarks/manifest.py:20`):
  schema 1 for `2026-09-24-p4-baseline`, schema 2 from P5 on. The index reads both result
  schemas, and the run inside each result (`<set>/<prompt-id>/run/`) through the strict run
  manifest reader.
- **DV2, the sealed benchmark sessions keep their own list.** D2 forbids sweeping up "the
  scratch runs inside sealed sessions", but a sealed session runs `baumeister build` from a
  wheel of this checkout with the owner's `HOME`, so once builds register themselves every
  benchmark session would list its scratch root in the owner's list. `benchmarks/run.py`
  `sealed_env` gains one line pointing `BAUMEISTER_DATA_DIR` into the sealed directory. This is
  benchmark tooling, not the pipeline that makes a build, and it changes nothing the seal
  records.

## Decisions made during planning

Made on the owner's behalf in a non-interactive planning pass; each is cheap to revisit before
step 2 lands.

- **PD1, the data directory** is `BAUMEISTER_DATA_DIR` when set, else `$XDG_DATA_HOME/baumeister`,
  else `~/.local/share/baumeister`: the same three-way rule `cache_root` uses for the asset cache
  (`src/baumeister/assets/cache.py:141`), so one shape of override covers both and tests isolate
  both the same way. The Mac gets `~/.local/share` like it gets `~/.cache` today.
- **PD2, the roots list is `<data>/roots.txt`**, one resolved absolute path per line, UTF-8.
  A text file appended to, not a JSON file rewritten, because two builds registering at the same
  moment can then at worst write the same line twice, which the reader drops, while a rewritten
  JSON list loses one of them. Blank lines and duplicates are ignored on read; order of first
  appearance is kept in the file but never matters to the index (PD6).
- **PD3, the marks sidecar is `marks.json` in the run directory** (D5 left the name to the
  plan): `{"schema": 1, "favorite": bool, "tags": [str], "note": str}`. A run with no file has
  no marks. This step owns both the reader and the writer, so the format is known in one place
  and step 2's server calls `write_marks` rather than writing JSON itself. In a benchmark set the
  sidecar goes in the result's `run/` directory, beside that run's own manifest.
- **PD4, the index is `<data>/index.sqlite`**, written to a temporary file in the same directory
  and moved into place with `os.replace`, so a reader (step 2's server) sees the old index or the
  new one, never half of one. It is rebuilt whole every time; there is no incremental update.
- **PD5, "deterministic" means the same logical content**: two rebuilds over the same tree give
  equal `Connection.iterdump()` text. Equal file bytes are not promised and not tested. The index
  stores no rebuild time, no mtimes and no autoincrement ids, and inserts in sorted order.
- **PD6, roots are indexed in sorted path order**, so the order of `roots.txt` never changes the
  index, and a run reachable from two roots (nested roots) is indexed once, under the first root
  in that order.
- **PD7, two commands under a new `ui` group**: `baumeister ui import <dir>` lists a folder and
  `baumeister ui rebuild` rebuilds the index and says what it found. Import does not rebuild:
  each command does one thing, and step 2's server rebuilds when it starts. In this step a bare
  `baumeister ui` prints the group's help; step 2 turns it into the serve command.
- **PD8, what a root is, by content, not by a recorded kind.** Each listed root is classified at
  rebuild by looking one and two levels down (Approach). `roots.txt` stores only paths.
- **PD9, the Studio reader of benchmark results is new code in the product, not an import of
  `benchmarks/manifest.py`.** `benchmarks/` is repository tooling and is not in the wheel
  (`pyproject.toml`, `only-include`), so the product cannot import it. Moving that reader into
  the product would touch the P5 instrument and its tests for no gain this step needs; Studio
  reads eleven fields and the judge's scores, and a second small reader of a documented format
  is the cheaper, safer choice. Recorded as a deliberate rebuild, per the planning rules.
- **PD10, a problem with one run never fails the rebuild.** An unreadable run manifest, result
  manifest, judgement or sidecar, or a listed root that is gone, becomes one line in the
  rebuild's report and the rebuild goes on. A run whose sidecar is unreadable is still indexed,
  with no marks, and the problem names the file, so a broken sidecar is seen rather than
  silently treated as empty.
- **PD11, registering a root never fails a build.** The build command registers after
  `build_run` succeeds; if the list cannot be written it prints one warning on stderr and the
  build still exits 0 with its usual output. A failed build registers nothing.

## Current state

- `baumeister build` writes `<runs root>/<stamp>-<slug>/` (`src/baumeister/run.py:309`), with
  the root from `--runs`, else `BAUMEISTER_RUNS_DIR`, else `./runs`
  (`src/baumeister/run.py:225`, `src/baumeister/cli.py:115`). Nothing records where roots are.
- The run manifest is schema 1 and read strictly by `read_manifest`
  (`src/baumeister/run.py:329`), which raises `ManifestInvalid` on anything off. Its `parent`
  field exists and is always null so far. `latest_iteration` (`run.py:254`) picks the greatest
  manifest row.
- Lint writes `iter_NN/lint.json` (`src/baumeister/lint/sidecar.py:28`): lint schema 2 carries
  `clean`, `findings`, `raw.share` and `carve.share`; schema 1 (the P4 baseline set) has no
  `carve` block. Runs built before lint have no `lint.json`.
- A benchmark results tree is `benchmarks/results/<set>/<prompt-id>/`: a result `manifest.json`
  (schema 1 or 2, with `set`, `index`, `id`, `prompt`, `status`, schema 2's `arm.name`,
  `started_at`, `finished_at`, `delivered.run`) and the delivered run copied to `run/`. The
  judge's records are `<set>/judge/<label>/<prompt-id>/judgement.json` (`benchmarks/judge.py:92`,
  `:359`), each with `kind`, `status`, `build.run` and `scores: {line: {score, reason}}` in line
  order; labels include repeats (`p5-opus-repeat-1`). The tree also holds `compare/`,
  `pairwise/`, `owner/` and probe directories that are not sets.
- `benchmarks/manifest.py` already reads both result schemas into one shape, but lives outside
  the package (PD9).
- `sealed_env` (`benchmarks/run.py:311`) builds the sealed session's environment from
  `clean_env`, which drops every `BAUMEISTER_*` variable (`benchmarks/session.py:64`).
- Tests isolate the asset cache with `BAUMEISTER_CACHE_DIR` (`tests/conftest.py:214`); nothing
  isolates a per-user data directory, because none exists. `tests/test_cli_build.py` runs the
  real build command with the fake renderer, so once builds register themselves, an unisolated
  suite would write the developer's real list.
- Fixtures that write runs without Node exist: `run_directory` and `rendered_run`
  (`tests/conftest.py:146`, `:318`), the latter drawing stub PNGs through
  `tests/fake_renderer.py`.
- `src/baumeister/studio/` and `studio/` do not exist yet.

## End state

- `uv run baumeister build fixtures/hut.py --runs <dir>` appends `<dir>` resolved to
  `<data>/roots.txt` the first time and leaves the file untouched (same bytes, same mtime) on
  every later build into `<dir>`.
- `uv run baumeister ui import <dir>` lists a runs root, a benchmark set or a results tree, says
  which it found and how many runs it holds, refuses a folder holding none of them with exit 1,
  and says "already listed" without writing when it is listed.
- `uv run baumeister ui rebuild` writes `<data>/index.sqlite` holding every run under every
  listed root that exists, with the columns in Approach, and prints a count line and one line
  per problem.
- Over a fixture tree of two plain roots, a results tree with a schema 2 set (with a judge
  record) and a schema 1 set, one run with a `marks.json` and one deleted run: two rebuilds give
  the same dump, the roots' order does not change it, the marks survive deleting the index and
  rebuilding, the sets read as collections with arm and prompt id, the judge's scores are the
  ones stored, and the deleted run and a deleted root are gone after the next rebuild.
- A sealed benchmark session's environment carries `BAUMEISTER_DATA_DIR` inside its sealed
  directory.
- `docs/11-studio-and-live.md` documents the data directory, `roots.txt`, `index.sqlite` and
  `marks.json`; `docs/03-architecture.md`'s run directory layout lists `marks.json`.
- The fast suite passes and stays free of Node and network.

## Not doing

- **Serving anything, or any HTTP route.** Step 2 (D7).
- **Picks and their file.** Step 2 documents the picks form (D8); this step adds no picks table.
- **Linking parent and child.** The index stores `parent` exactly as the manifest has it; what
  `parent` holds and how the index resolves it are step 6's (D4).
- **Removing a root from the list** (`ui forget`). Not asked; a gone root just indexes nothing.
- **Pruning `roots.txt` at rebuild.** The list is written only by `build` and `ui import`; a
  missing root is reported, not deleted, so a disk that is briefly unmounted does not lose roots.
- **Owner scores, pairwise judgements and sitting records** under `owner/` and `pairwise/`. D3
  asks for the judge's line scores on each build; the rest is the compare report's.
- **The scratch builds a benchmark session made** (the result manifest's `builds` list). Only
  the delivered run, `run/`, is in the set.
- **Teaching `benchmarks/compare.py` to read anything Studio writes.** P6's (D14).
- **Moving `benchmarks/manifest.py` into the product** (PD9).
- **Committing a fixture tree.** The tree is written by a test fixture into `tmp_path`.
- **Any change to the registry, the finalizer, the schematic writer, delivery or `build_run`.**
  The build hook sits in the CLI command, after `build_run` returns.

## Approach

Studio gets its own package, `src/baumeister/studio/`, which step 2's server joins (D7). This
step adds four modules to it, each the one place that knows one format:

| Module | Knows | Used by |
|---|---|---|
| `studio/roots.py` | the data directory, `roots.txt` | `cli.build`, `cli ui import`, `index` |
| `studio/marks.py` | `marks.json` | `index` (read), step 2's server (write) |
| `studio/sets.py` | benchmark result manifests and judgements | `index` |
| `studio/index.py` | what a root holds, the SQLite schema, the rebuild | `cli ui rebuild`, step 2 |

The run manifest stays known only to `run.py`: the index calls `read_manifest` and
`latest_iteration` and reads no run manifest JSON itself. `cli.py` gains a `ui` Typer group,
modelled on `assets_app` and `query_app` (`src/baumeister/cli.py:40`, `:318`), with errors
through the existing `cli_errors` context manager. Every new error is a `BaumeisterError`
subclass, like `ManifestInvalid`.

**What a root holds** (PD8). For a listed root `R` that is a directory, its children are read in
name order:

- a child whose `manifest.json` is a JSON object with string `set` and `id` keys is a benchmark
  result, so `R` is a set;
- otherwise a child holding a `manifest.json` is a run, read with `read_manifest`;
- otherwise a child some of whose own children are benchmark results is a set, so `R` is a
  results tree.

`R`'s kind is `results` when it holds a set, else `set` when it holds results, else `runs`; a
root holding any mix keeps everything it holds. A results tree's `compare/`, `pairwise/` and
probe directories hold no result and drop out by that rule. A set's runs are the `run/`
directories of its results; a result with no `run/manifest.json` (a failed prompt) is not a run.
Runs are direct children of a runs root because `write_run` puts them there; there is no deeper
walk.

**The index schema.** Index schema 1, created in one transaction:

```sql
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);  -- ('schema', '1') only
CREATE TABLE roots (
  path TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('runs', 'set', 'results'))
);
CREATE TABLE collections (            -- one per benchmark set (D3)
  path TEXT PRIMARY KEY,              -- the set directory, absolute
  root TEXT NOT NULL REFERENCES roots (path),
  name TEXT NOT NULL                  -- the set directory's name, as compare and judge use it
);
CREATE TABLE runs (
  path TEXT PRIMARY KEY,              -- the run directory, absolute and resolved
  root TEXT NOT NULL REFERENCES roots (path),
  name TEXT NOT NULL,                 -- directory name; in a set, delivered.run when it is a string
  prompt TEXT NOT NULL,
  style TEXT,
  seed INTEGER NOT NULL,
  drop_name TEXT NOT NULL,            -- manifest "drop" (DROP is an SQL keyword)
  data_version INTEGER NOT NULL,
  api_version INTEGER NOT NULL,
  baumeister_version TEXT NOT NULL,
  created_at TEXT NOT NULL,
  harness TEXT NOT NULL,
  parent TEXT,                        -- verbatim; step 6 resolves it
  iteration_count INTEGER NOT NULL,
  latest_iteration TEXT,              -- directory of the greatest row that exists, else NULL
  has_schematic INTEGER NOT NULL,     -- 0 or 1: final.schem is a file
  lint_clean INTEGER,                 -- from the latest iteration's lint.json; NULL when absent
  lint_findings INTEGER,
  lint_raw_share REAL,
  lint_carve_share REAL,              -- NULL under lint schema 1, never 0
  favorite INTEGER NOT NULL,          -- 0 or 1, from marks.json
  note TEXT NOT NULL,                 -- '' when none
  collection TEXT REFERENCES collections (path),  -- NULL for a plain run
  result_schema INTEGER,              -- set runs only, from here down
  prompt_id TEXT,
  prompt_index INTEGER,
  arm TEXT,                           -- schema 2 arm.name; NULL under schema 1
  result_status TEXT,
  started_at TEXT,
  finished_at TEXT
);
CREATE TABLE run_tags (
  run TEXT NOT NULL REFERENCES runs (path),
  position INTEGER NOT NULL,          -- the tag's place in marks.json
  tag TEXT NOT NULL,
  PRIMARY KEY (run, tag)
);
CREATE TABLE judge_scores (           -- read as stored (D3)
  run TEXT NOT NULL REFERENCES runs (path),
  label TEXT NOT NULL,                -- the judge directory: p5-opus, p5-opus-repeat-1
  position INTEGER NOT NULL,          -- the line's place in the judgement
  line TEXT NOT NULL,
  score INTEGER NOT NULL,
  reason TEXT NOT NULL,
  PRIMARY KEY (run, label, line)
);
```

Rows are inserted in sorted order (roots by path, runs by path, labels by name, tags and lines
by position), which is what makes `iterdump()` equal across rebuilds (PD5). A judgement is read
only when its `kind` is `score` and its `status` is `scored`, and is skipped with a problem when
its `build.run` and the result's `delivered.run` are both strings and differ, so a stale
judgement is never shown against the wrong build. The index never reads the clock.

**The public surface step 2 builds on** (signatures carry the decision; bodies are the
builder's):

```python
# studio/roots.py
DATA_DIR_ENV: Final = "BAUMEISTER_DATA_DIR"
ROOTS_NAME: Final = "roots.txt"
def data_dir() -> Path: ...
def roots_path() -> Path: ...
def read_roots(path: Path | None = None) -> tuple[Path, ...]: ...
def register_root(root: Path, path: Path | None = None) -> bool: ...  # True when it appended

# studio/marks.py
MARKS_NAME: Final = "marks.json"
MARKS_SCHEMA: Final = 1
class MarksInvalid(BaumeisterError): ...
@dataclass(frozen=True)
class Marks:
    favorite: bool = False
    tags: tuple[str, ...] = ()
    note: str = ""
def read_marks(run: Path) -> Marks: ...           # no file: Marks(); bad file: MarksInvalid
def write_marks(run: Path, marks: Marks) -> Path: ...  # temp file + os.replace; tags trimmed,
                                                       # empties dropped, first of duplicates kept

# studio/sets.py
class ResultUnreadable(BaumeisterError): ...
@dataclass(frozen=True)
class SetResult: ...       # directory, schema, set, index, id, prompt, status, arm,
                           # started_at, finished_at, delivered_run
@dataclass(frozen=True)
class LineScore: ...       # label, position, line, score, reason
def read_result(directory: Path) -> SetResult | None: ...  # None: no manifest or not a result
def read_line_scores(set_dir: Path, result: SetResult) -> tuple[tuple[LineScore, ...], tuple[str, ...]]: ...
                           # the scores and the problem lines

# studio/index.py
INDEX_SCHEMA: Final = 1
INDEX_NAME: Final = "index.sqlite"
def index_path() -> Path: ...
@dataclass(frozen=True)
class Problem:
    path: Path
    reason: str
@dataclass(frozen=True)
class RootContents: ...    # path, kind, runs, sets, problems
def survey(root: Path) -> RootContents: ...        # what `ui import` reports; reads, never writes
@dataclass(frozen=True)
class RebuildReport:
    roots: int
    runs: int
    collections: int
    problems: tuple[Problem, ...]
def rebuild(roots: Sequence[Path], path: Path) -> RebuildReport: ...
def dump(path: Path) -> str: ...                   # "\n".join(connection.iterdump())
```

`marks.json`'s reader checks `schema == 1` and the types of the three known keys and ignores
unknown keys, the same posture as `read_manifest` (strict on the schema number, reading only the
keys it knows). A non-object file, a missing or wrong schema, or a key of the wrong type is
`MarksInvalid` with the path in the message.

## Phase 1: the files Studio keeps

The data directory, the roots list, the marks sidecar, and `build` registering its root. First
because the index reads all three and because the suite must be isolated from the developer's
real list before any test builds.

### Changes

#### Studio package

**File**: `src/baumeister/studio/__init__.py`, `src/baumeister/studio/roots.py`,
`src/baumeister/studio/marks.py`
**Change**: new, with the surface in Approach. `register_root` resolves the root, reads the list,
returns False without opening the file for writing when the root is listed, and otherwise creates
the data directory and appends one line with the file opened in append mode. `read_roots`
returns resolved paths, duplicates and blank lines dropped, in first-appearance order, and an
empty tuple when the file is absent.

#### The build command

**File**: `src/baumeister/cli.py`
**Change**: after `build_run` returns in `build`, register the runs root it was given (the same
`runs or default_runs_root()` value). An `OSError` or `BaumeisterError` from registering prints
one warning on stderr naming the list and the error, and the command goes on to print its usual
lines and exit 0 (PD11). `build_run` and `pipeline.py` are not touched.

#### Test isolation

**File**: `tests/conftest.py`
**Change**: an autouse fixture setting `BAUMEISTER_DATA_DIR` to a directory under `tmp_path`
and deleting `XDG_DATA_HOME`, so no test can reach a real list or index.

#### The sealed session

**File**: `benchmarks/run.py`
**Change**: `sealed_env` sets `env[DATA_DIR_ENV] = str(sealed / "data")` after `clean_env`, with
the constant imported from `baumeister.studio.roots` (DV2). Its docstring says why in one
sentence.

#### Docs

**File**: `docs/11-studio-and-live.md`, `docs/03-architecture.md`
**Change**: in `11`, a short "What Studio keeps on disk" subsection under "The studio": the data
directory rule (PD1), `roots.txt` and who writes it (PD2, `build` once per root, `ui import`),
`index.sqlite` and that it is disposable (PD4), and `marks.json` with its exact shape (PD3) and
the rule that a run without one has no marks. Phase 2 adds the two commands to it. In `03`, one
line in the run directory layout: `marks.json  the owner's marks from Studio, when there are
any`.

#### Tests

**File**: `tests/test_studio_roots.py`, `tests/test_studio_marks.py`,
`tests/test_cli_build.py`, `tests/test_benchmark_run.py`
**Change**: see Testing.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_studio_roots.py tests/test_studio_marks.py tests/test_cli_build.py tests/test_benchmark_run.py` passes
- [x] In `test_cli_build.py`, two builds into one `--runs` directory leave `roots.txt` with one
      line, equal to the resolved directory, and the second build leaves its `st_mtime_ns`
      unchanged
- [x] A build whose roots list cannot be written (the data directory is a file) exits 0, prints
      the run path, and prints one warning on stderr
- [x] A build of a blueprint that fails leaves no `roots.txt`
- [x] `read_marks` of a run with no sidecar is `Marks()`; `write_marks` then `read_marks`
      round-trips favorite, tags in order, and a note with non-ASCII text
- [x] `read_marks` of a sidecar with schema 2, a non-object, or `"tags": "x"` raises
      `MarksInvalid` naming the file
- [x] `sealed_env` output carries `BAUMEISTER_DATA_DIR` under the sealed directory even when
      the base environment set its own
- [x] `uv run pyright` is clean; `uv run ruff check .` and `uv run ruff format --check .` are clean
- [x] `uv run pytest -m "not paste and not assets"` passes

Manual: none.

### Missions

- M1 · the files Studio keeps
  class: specified · deterministic
  taste: low · difficulty: low
  writes: `src/baumeister/studio/__init__.py`, `src/baumeister/studio/roots.py`,
  `src/baumeister/studio/marks.py`, `src/baumeister/cli.py`, `benchmarks/run.py`,
  `tests/conftest.py`, `tests/test_studio_roots.py`, `tests/test_studio_marks.py`,
  `tests/test_cli_build.py`, `tests/test_benchmark_run.py`, `docs/11-studio-and-live.md`,
  `docs/03-architecture.md`
  pattern: `src/baumeister/assets/cache.py` (`cache_root`'s override rule) and
  `src/baumeister/run.py` (strict reader, `BaumeisterError` subclasses, message style)
  forbid: `src/baumeister/pipeline.py`, `src/baumeister/run.py`, `src/baumeister/registry/`,
  `src/baumeister/finalize/`, `src/baumeister/schematic/`, `src/baumeister/delivery.py`,
  `benchmarks/results/`; no new dependency
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: the index and the `ui` commands

The benchmark result reader, the survey of a root, the SQLite rebuild, `ui import` and
`ui rebuild`, and the fixture tree the work order's done line names. It needs Phase 1's roots
list, marks reader and test isolation.

### Changes

#### Studio package

**File**: `src/baumeister/studio/sets.py`, `src/baumeister/studio/index.py`
**Change**: new, with the surface, the root rule and the schema in Approach. `read_result`
returns None for a directory with no `manifest.json` or one without string `set` and `id`, and
raises `ResultUnreadable` for unreadable JSON, a schema other than 1 or 2, or a wrong-typed
`index`, `id`, `prompt` or `status`. Optional fields are None when absent or of the wrong type,
as `benchmarks/manifest.py` does. `rebuild` creates the data directory when needed, writes a
temporary file beside `path`, fills it in one transaction, closes it and `os.replace`s it onto
`path`; an existing index is never opened. A listed root that is not a directory becomes a
`Problem` ("the listed root is gone") and contributes no rows. Every per-run failure in PD10 is
a `Problem` and the run either is skipped (manifest unreadable) or indexed without the failing
part (sidecar, lint, judgement). Lint is read from `latest_iteration`'s directory when the run
has one: integer `clean` and `findings`, number `raw.share` and `carve.share`, each None when
absent; an unreadable `lint.json` is a problem and leaves the four columns NULL.

#### The `ui` commands

**File**: `src/baumeister/cli.py`
**Change**: `ui_app = typer.Typer(no_args_is_help=True, help="Studio: the index of every run on
this machine.")`, added as `ui`. Two commands:

- `ui import DIR` (argument `exists=True, file_okay=False`): `survey`s the directory. Nothing
  found: exit 1 with "`<dir>` holds no run directory and no benchmark set; a run is a directory
  holding a manifest.json". Found and listed already: "already listed `<dir>`", no write. Found
  and new: `register_root`, then one line, "listed `<dir>`: a runs root with N runs", "a
  benchmark set with N runs" or "a results tree with S sets and N runs", then a hint line "run
  `baumeister ui rebuild` to index it". Survey problems print on stderr and do not stop the
  import.
- `ui rebuild`: `rebuild(read_roots(), index_path())`, then "indexed N runs in C collections from
  R roots into `<path>`" on stdout and one "`<path>`: `<reason>`" line per problem on stderr. Exit
  0 with problems; exit 1 only when the index itself cannot be written.

The command names are what step 2 keeps; step 2 makes the bare `ui` serve (PD7).

#### The fixture tree

**File**: `tests/conftest.py`, `tests/studio_tree.py`
**Change**: a `studio_tree` fixture, depending on `fake_renderer` and `fixture_grid`, that writes
under `tmp_path / "tree"` and returns a frozen dataclass of the paths a test needs:

- `plain_a/` with two runs (`hut`, `cottage`), each built like `rendered_run` (manifest with one
  iteration, schematic, `iter_01/` with stub renders and a `lint.json` written by
  `write_lint_json` over the fixture grid), the `hut` run carrying a `marks.json` (favorite,
  two tags, a note);
- `plain_b/` with two runs, one of which the test deletes when it needs "one deleted run";
- `results/2026-10-01-alpha/<id>/` for two prompt ids: schema 2 result manifests with
  `arm.name`, `delivered.run` and a real run copied to `run/`, plus
  `judge/p5-test/<id>/judgement.json` for one id with eight scored lines;
- `results/2026-09-24-beta/<id>/`: one schema 1 result manifest (no `arm`), its run at `run/`;
- `results/compare/` holding one `.md` file and `results/2026-10-01-probe-x/probe.json`, so the
  non-set directories are under test.

Result manifests and the judgement are written by the helper as minimal dicts carrying only the
keys the real files carry that Studio reads, copied in shape from
`benchmarks/results/2026-10-01-p4-skill/stone-cottage/manifest.json` and its judgement. Step 3's
browser lane reuses this fixture and may add to it.

#### Docs

**File**: `docs/11-studio-and-live.md`
**Change**: the subsection from Phase 1 gains the two commands, what a root can be (runs root,
set, results tree), and that a rebuild reports problems without stopping.

#### Tests

**File**: `tests/test_studio_sets.py`, `tests/test_studio_index.py`, `tests/test_cli_ui.py`
**Change**: see Testing.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_studio_sets.py tests/test_studio_index.py tests/test_cli_ui.py` passes
- [x] Over `studio_tree`, two `rebuild`s into two files give equal `dump`s, and a rebuild with the
      roots in reverse order gives the same `dump`
- [x] The `hut` run's favorite, tags (in order) and note are in the index; after deleting the
      index file and rebuilding they are still there
- [x] The alpha set is one `collections` row; its runs carry `collection`, `arm`, `prompt_id`,
      `prompt_index` and `result_schema` 2; the beta run carries `result_schema` 1 and a NULL
      `arm`; the judged run has eight `judge_scores` rows whose lines, scores, reasons and order
      equal the judgement file's
- [x] After deleting one run in `plain_b` and rebuilding, its row and its tags are gone and every
      other row is unchanged; after deleting `plain_b` itself the rebuild reports it as gone and
      indexes the rest
- [x] A run with an unreadable manifest is a problem and absent; a run with an unreadable
      `marks.json` is present with no marks and a problem naming the file; a judgement whose
      `build.run` differs from `delivered.run` contributes no scores and one problem
- [x] `compare/` and the probe directory contribute no rows
- [x] `baumeister ui import` on each of `plain_a`, the alpha set directory and `results/` prints
      the right kind and count and lists the path once; a second import says "already listed"
      and leaves `roots.txt`'s bytes unchanged; an empty directory exits 1 with the message
- [x] `baumeister ui rebuild` after those imports prints the count line and exits 0
- [x] `uv run pyright` is clean; `uv run ruff check .` and `uv run ruff format --check .` are clean
- [x] `uv run pytest -m "not paste and not assets"` passes

Manual:

- [ ] On buildbox, with `BAUMEISTER_DATA_DIR` pointed at a scratch directory, `uv run baumeister ui
      import benchmarks/results` reports a results tree with the real sets, and `uv run
      baumeister ui rebuild` indexes them with no problem lines for the P4 skill set (Manual test
      steps)

### Missions

- M2 · the index and the ui commands
  class: specified · deterministic
  taste: low · difficulty: med
  writes: `src/baumeister/studio/sets.py`, `src/baumeister/studio/index.py`,
  `src/baumeister/cli.py`, `tests/conftest.py`, `tests/studio_tree.py`,
  `tests/test_studio_sets.py`, `tests/test_studio_index.py`, `tests/test_cli_ui.py`,
  `docs/11-studio-and-live.md`
  pattern: `benchmarks/manifest.py` (reading both result schemas into one shape) and the
  `query_app` group in `src/baumeister/cli.py` (a Typer sub-app with `cli_errors`)
  forbid: `src/baumeister/run.py`, `src/baumeister/pipeline.py`, `src/baumeister/registry/`,
  `src/baumeister/finalize/`, `src/baumeister/schematic/`, `src/baumeister/delivery.py`,
  `benchmarks/` (read the real results for shape, never write them); no new dependency
  (`sqlite3` is the standard library)
  stop: Phase 2 Automated criteria
  depends on: M1

## Validation Commands

Fastest first. Any command that runs `baumeister build` or `baumeister ui` by hand sets
`BAUMEISTER_DATA_DIR` to a scratch directory, so validation never writes the owner's real list.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest tests/test_studio_roots.py tests/test_studio_marks.py tests/test_studio_sets.py tests/test_studio_index.py tests/test_cli_ui.py tests/test_cli_build.py tests/test_benchmark_run.py`
- `uv run pytest -m "not paste and not assets"` (the fast suite named in this run's policy; it
  also deselects nothing the step needs, and the render lane inside it skips without Node)
- `export BAUMEISTER_DATA_DIR=$(mktemp -d) && uv run baumeister ui import benchmarks/results && uv run baumeister ui rebuild && sqlite3 "$BAUMEISTER_DATA_DIR/index.sqlite" "select count(*) from collections; select count(*) from judge_scores;"`
  expects a results tree reported with its sets, a count line, and nonzero counts for both
  queries (skip the `sqlite3` part where the CLI is not installed;
  `uv run python -c "import sqlite3,os; c=sqlite3.connect(os.environ['BAUMEISTER_DATA_DIR']+'/index.sqlite'); print(c.execute('select count(*) from runs').fetchone())"`
  is the same check)

The paste lane is omitted: nothing here reaches the registry, the finalizer, the schematic
writer or delivery. The assets and render lanes are omitted: nothing touches the asset cache,
the version pin or the renderer. No expensive final-gate check is configured for this repo.

## Testing

Tests sit at the four module seams and the CLI, written before each module's body:

- `test_studio_roots.py`: the data directory rule under each of the three settings (override,
  XDG, home), `register_root` returning True then False with the file's bytes unchanged,
  `read_roots` dropping blanks and duplicates and resolving relative entries, an absent file
  reading as empty.
- `test_studio_marks.py`: the round trip, the defaults for a run with no file, tag trimming and
  de-duplication on write, each `MarksInvalid` case, unknown keys ignored, the write leaving no
  temporary file behind.
- `test_studio_sets.py`: a schema 1 and a schema 2 result read into the same shape, a non-result
  manifest (a run manifest) returning None, `ResultUnreadable` cases, line scores in stored
  order, a repeat label read as its own label, the stale-judgement problem, a judgement with
  `status` other than `scored` skipped.
- `test_studio_index.py`: every Phase 2 criterion over `studio_tree`, plus the root rule (a runs
  root, a set given directly, a results tree) and nested roots indexing a run once.
- `test_cli_ui.py`: the two commands through `CliRunner`, asserting on `help_text` for any help
  output (`tests/conftest.py`, the width rule), as `test_cli_query.py` does.
- `test_cli_build.py`: the registration criteria of Phase 1, using its existing `build_command`
  helper and the fake renderer.
- `test_benchmark_run.py`: one assertion added beside
  `test_sealed_env_points_every_child_at_the_sealed_directory`.

Prior art: `tests/test_benchmark_manifest.py` for result manifests written as dicts in a test,
`tests/test_cli_query.py` for a Typer sub-app under test.

## Migration notes

None in the repository. On buildbox the owner's list starts empty; step 7 imports the old roots by
hand (`docs/work/studio.md`, step 7). Marks written later into a benchmark set's `run/` will show
as untracked files under `benchmarks/results/`, because that tree is committed; whether they are
committed with the set is for P6 to rule, and is noted here so nobody is surprised.

## Manual test steps

1. On buildbox: `export BAUMEISTER_DATA_DIR=$(mktemp -d)`.
2. `uv run baumeister ui import benchmarks/results`: expect "a results tree with 4 sets and N
   runs" or close to it (the P4 baseline, the P3 protocol, the P4 skill and the OpenCode smoke
   sets; the probe, compare and pairwise directories are not sets).
3. `uv run baumeister ui import runs`: expect a runs root with the repo's runs.
4. `uv run baumeister build fixtures/hut.py --runs /tmp/studio-check` twice, then
   `cat $BAUMEISTER_DATA_DIR/roots.txt`: three lines, `/tmp/studio-check` once.
5. `uv run baumeister ui rebuild`: a count line; problem lines only for runs that really are
   broken. Open the index with `sqlite3` and check that a `2026-10-01-p4-skill` run has its arm,
   prompt id and eight `p5-opus` line scores.
6. Delete the index, rebuild, and compare `sqlite3 index.sqlite .dump` before and after: equal.
