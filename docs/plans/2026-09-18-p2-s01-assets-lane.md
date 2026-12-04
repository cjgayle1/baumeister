---
type: plan
title: Assets lane and cache widening
date: 2026-09-18
status: approved
work-order: docs/work/p2.md, step 1
phase: P2
upstream:
  - docs/work/p2.md, step 1
  - docs/decisions/2026-09-18-p2-renderer.md (D9, D14)
  - docs/08-decisions.md (ADR-013, ADR-015, ADR-023)
  - docs/plans/2026-09-16-p1-s02-assets.md (the shape this step widens)
tags: [plan, assets, cache, ci]
---

# Plan: Assets lane and cache widening

The renderer that P2 builds needs one thing the asset cache does not hold yet: the colormap
textures the game uses to tint grass and leaves. Without them every leaf block renders grey and
the owner cannot tell a healthy oak from a dead one at the gate. This step teaches
`baumeister assets fetch` to extract `assets/minecraft/textures/colormap/` alongside the three
trees it already takes, counts those files the same way the others are counted, and puts the
whole assets lane into CI on every push and pull request with the extracted cache kept between
runs. Nothing about rendering exists yet; this is the shelf the spike in step 2 reaches for.

**Sources**:

- `docs/decisions/2026-09-18-p2-renderer.md`: binding. D9 says the cache widens to
  `textures/colormap` and that grass and leaf tint come from a fixed plains colormap. D14 says
  `ci.yml` caches `~/.cache/baumeister/<drop>` keyed by drop and runs the lanes on every push and
  pull request. On any disagreement this document wins, except where the operator's launch note
  amends it (see Deviations).
- The operator's launch note at this run's launch: the step is the assets lane and the cache
  widening only, a test counts the colormap files, and `paste.yml` is not touched. It wins over
  D14's wider wording.
- `docs/work/p2.md`, step 1: the done-condition ("the assets lane is green in CI and a test
  counts the colormap files") and the dependency (step 1 before step 2).
- `docs/08-decisions.md`: ADR-013 (no vanilla asset is ever committed, the cache is fetched at
  first run, users may point at their own jar), ADR-015 (one drop, one DataVersion), ADR-023 (the
  cache serves both the registry cross-check and the renderer).

## Current state

The asset cache is a value over a directory with no network and no writes
(`src/baumeister/assets/cache.py:1-8`), filled by one entry point
(`src/baumeister/assets/fetch.py:1-11`). It knows about exactly three asset trees.

- `src/baumeister/assets/fetch.py:59-63` is the extraction table: three `ExtractRule` rows for
  `blockstates/`, `models/block/` and `textures/block/`. A rule that extracts nothing raises
  `JarIncomplete` (`src/baumeister/assets/fetch.py:171-176`), so every rule is load-bearing and
  every synthetic test jar must satisfy all of them.
- `src/baumeister/assets/cache.py:27-30` is `AssetCounts`, a three-field `NamedTuple`. It is the
  shape of the counts in the completion marker (`cache.py:44-58`), the shape `counts()` reads off
  disk (`cache.py:76-81`), and the shape the pin in `src/baumeister/drop.py:17-19` is compared
  against.
- `src/baumeister/drop.py:11-19` holds the pin: `DROP = "26.2"`, `DATA_VERSION = 4903`, and the
  three expected counts, read off the client jar with sha1
  `2dc72797acbc1b63fc16a11c4ac393605f453754`. The docstring says these counts exist so a stale
  pin shows up as a failing assets-lane test rather than as silent drift. That is the contract
  the colormap count joins.
- `src/baumeister/cli.py:76-85` prints one line per counted tree after a fetch that did work.
- `.github/workflows/ci.yml` has one job. Its last line is
  `uv run pytest -m "not paste and not assets"`, so the assets lane has never run in CI. There is
  no asset cache step in any workflow. `paste.yml` caches the fixture server and is untouched
  here.
- `tests/test_assets_counts.py:14-20` and `tests/test_registry_assets.py:19-24` each define the
  same `populated_cache` fixture, which **skips** when the cache is incomplete. Five assets-lane
  tests pass locally against a populated cache (`uv run pytest -m assets -q`: 5 passed, 1051
  deselected).

Constraints discovered that shape the design:

- **A skip is green.** The `populated_cache` fixture skips rather than fails when the cache is
  incomplete, which is right on a contributor's laptop and wrong in CI. As it stands, a CI job
  whose fetch silently put the cache somewhere unexpected would report five skips and a green
  check, and the step's done-condition ("the assets lane is green in CI") would mean nothing.
  The lane needs a way to say "here, a missing cache is a failure".
- **A GitHub Actions cache entry is immutable for its key.** If the key were the drop alone, as
  D14 words it, then the first cache saved under `baumeister-assets-26.2` would be restored
  forever. The next time the extraction shape widens (D9 leaves entity textures open pending the
  coverage sheet in step 8) the restored marker would no longer match, every run would
  re-download the jar, and no run would ever save a fresh entry, because the key already hits.
  The key has to move when the code that fills the cache moves.
- **The marker has no room for a fourth count.** `_counts_of` (`cache.py:159-166`) returns `None`
  when a count field is missing, so an existing `fetch.json` written by P1 reads as unreadable
  the moment a fourth field is required, and the cache re-fetches. That is the behaviour we want;
  the question is only whether it happens for a legible reason (a schema bump) or as a side
  effect of a missing key.
- **The jar is kept but never reused.** `fetch_assets` with `jar=None` always resolves the
  manifest and downloads (`fetch.py:224-230`), even when `cache.jar_path` is already on disk. The
  decisions doc's finding "the jar is kept, so widening is cheap" is true of disk and of the
  registry cross-check, not of bandwidth: every machine with a populated cache re-downloads the
  client jar once when this lands. See Not doing.
- The real jar for 26.2 holds exactly three files under `assets/minecraft/textures/colormap/`:
  `dry_foliage.png`, `foliage.png`, `grass.png`. No `.mcmeta` sidecars. Read off
  `~/.cache/baumeister/26.2/client.jar`, sha1 `2dc72797acbc1b63fc16a11c4ac393605f453754`, the same
  jar the three existing counts were read off.

## End state

- `baumeister assets fetch` extracts four trees, not three, and prints `3 colormaps` as a fourth
  count line.
- `~/.cache/baumeister/26.2/assets/minecraft/textures/colormap/` holds `grass.png`,
  `foliage.png` and `dry_foliage.png`, and `AssetCache.colormaps_dir` is the one way anything
  reaches them.
- `fetch.json` carries a fourth count and `schema: 2`. A schema-1 marker left by P1 reads as
  absent, so an existing cache re-fetches once and then settles.
- `src/baumeister/drop.py` names `EXPECTED_COLORMAPS = 3` beside the three counts it already
  pins, and a stale pin shows up as a failing assets-lane test.
- `uv run pytest -m assets` asserts the colormap count and that the three files are there by
  name, because the renderer will ask for `grass.png` and `foliage.png` by name and a rename in a
  future drop should fail with a filename, not with an off-by-one.
- With `BAUMEISTER_REQUIRE_ASSETS` set, an incomplete cache fails the assets lane instead of
  skipping it. Without it, the lane still skips with the message naming
  `uv run baumeister assets fetch`, so a contributor's fast laptop run is unchanged.
- `.github/workflows/ci.yml` has a second job, `assets`, that runs on every push to `main` and
  every pull request, alongside the existing fast lane: it restores the extracted cache for the
  pinned drop, runs `baumeister assets fetch`, runs `uv run pytest -m assets` with the require
  flag set, and saves the cache only when all of that succeeded.
- The fast lane job is byte-for-byte what it was. It still runs
  `pytest -m "not paste and not assets"`, still touches no network, and a Mojang outage cannot
  turn it red.
- `paste.yml` is unchanged.

## Not doing

- **The render lane in CI, and the Node, Mesa and `xvfb-run` install.** D14 names them in the same
  breath as the assets lane, but there is no `renderer/` directory and no render marker yet. They
  land with steps 2 and 4, which is what the work order's dependency line already says. Recorded
  under Deviations.
- **Reusing the kept `client.jar` instead of re-downloading.** It would make this widening free in
  bandwidth and it is tempting, but it is a behaviour change with its own design surface (what
  provenance to record when the marker that named it is unreadable, what to do when the kept jar
  is truncated, whether the sha1 is still checked against the manifest) and it is not what the
  step was scoped to. The cost of leaving it is one ~25 MB download per machine, once. Worth
  raising as its own step if the extraction shape widens again.
- **Entity textures.** D9 excludes them from P2 and defers the ruling to the coverage sheet in
  step 8.
- **Extracting anything else under `textures/`.** The new rule is a prefix under `textures/`, and
  the decoy `assets/minecraft/textures/entity/creeper/creeper.png` in `tests/conftest.py:31`
  already proves sibling texture trees are still dropped.
- **Widening the `ci.yml` triggers.** They stay `push: branches: [main]` and `pull_request`, which
  is what D14's "every push and pull request" means in this repository.
- **Updating the step 1 row in `docs/work/p2.md`.** The landing convention fills in status, run
  slug and commit after the step lands, and the commit sha is not knowable from inside the run.
  It is in Manual test steps.
- **Touching `paste.yml`.** Stated explicitly in the launch note.

## Approach

The asset cache has two seams and this step widens one of them and adds nothing new.

The lower seam is `cache.py`: a value over a directory, no network, no writes, the module the
registry cross-check and (from step 2) the renderer import. Widening it means one more field on
`AssetCounts`, one more directory property, and the marker schema that describes them. The upper
seam is `fetch.py`: one entry point, `fetch_assets`, with the extraction shape declared as data in
`EXTRACT_RULES`. Widening it means one more row in that table. Because the table is data and the
counts are a `NamedTuple` whose fields line up with it positionally, a fourth tree is a fourth row
and a fourth field, and everything downstream (the marker, the warnings, the CLI's printed lines,
the tests) follows the same rhythm it already has. No new module, no new import surface, no new
concept. That is the whole point of the P1 shape and it is the pattern to follow here: if the diff
starts inventing a colormap-specific code path, it has gone wrong.

The CI side has one real design call: one job or two. The fast lane's promise, made in the P1 plan
and kept since, is that it never touches the network. The assets lane needs Mojang on a cold cache.
Putting them in one job would mean a Mojang hiccup hides a lint or a type error behind a red check
that has nothing to do with the change. So the assets lane is a **second job in `ci.yml`**,
running in parallel with the fast lane. This also gives step 2 the pattern to copy: the render job
will want the same drop-resolution step and the same cache restore, and it can lift them from
here rather than inventing them.

The cache key is the second call. D14 says "keyed by drop", and the path and the key both carry
the drop, but the key also carries a hash of the code that decides what goes in the cache
(`src/baumeister/drop.py` and `src/baumeister/assets/**`). That is what stops an immutable entry
saved under an older extraction shape from being restored forever. Restore and save are split
(`actions/cache/restore` and `actions/cache/save`) so a half-finished fetch or a red lane never
saves a poisoned entry, and the save is skipped entirely on an exact hit.

## Deviations from the decisions doc

- **D14, the render lane.** D14 reads: "`ci.yml` caches `~/.cache/baumeister/<drop>` keyed by
  drop, installs Node with Mesa and `xvfb-run`, and runs the assets and render lanes on every push
  and pull request." This step lands only the caching and the assets lane. The operator's launch
  note scopes it that way ("ci.yml caches ~/.cache/baumeister/<drop> keyed by drop and runs the
  assets lane on every push and pull request"), and the work order agrees: step 2 is the spike
  that first needs Node, Mesa and `xvfb-run`, and step 4 is where the render marker and its lane
  exist. Nothing here blocks either from being added to the same file later.
- **D14, "keyed by drop".** The cache key is `baumeister-assets-<drop>-<hash of the drop pin and
  the assets package>`, not the drop alone. The drop is still in the key and in the path. The hash
  is there because a GitHub Actions cache entry is immutable for its key: with the drop alone, the
  entry saved before this widening (or before the next one) is restored forever, its marker never
  matches, and every run re-downloads the jar without ever saving a fresh entry. This is what D14
  wanted, spelled so it survives the next widening.
- **D14, one lane or two jobs.** D14 does not say. The assets lane is a second job rather than
  four more steps on the existing one, so the fast lane keeps its no-network promise and a Mojang
  outage cannot mask a lint or type failure.

## Decisions made during planning

This plan was written non-interactively. These calls were made on the user's behalf and are
recorded here rather than asked.

- **D-P1: `MARKER_SCHEMA` goes to 2.** The counts object in `fetch.json` gains a key, so the
  marker's shape changed and the version that describes it should say so. Either way an existing
  cache re-fetches (a schema-1 marker with three counts already fails `_counts_of`); bumping makes
  the reason legible in the file rather than implicit in a missing key. Cost: one constant and no
  test churn, because the tests reference `MARKER_SCHEMA` symbolically.
- **D-P2: the field is `colormaps`, the directory property is `colormaps_dir`.** It sits beside
  `blockstates`, `block_models` and `block_textures` and reads the same way. The tree on disk is
  singular (`textures/colormap/`) and the count is plural, which matches how `blockstates` already
  works.
- **D-P3: `colormaps` is the last field of `AssetCounts` and the last row of `EXTRACT_RULES`.**
  The two are zipped positionally in `_count_warnings`; appending to both keeps every existing
  position untouched.
- **D-P4: no `colormap_names()` method on the cache.** `blockstate_names()` exists because
  production code (the registry cross-check) needs it. Nothing in production needs colormap names
  until step 4 builds the resource loader, and what that will want is a path to `grass.png`, not a
  set of names. `colormaps_dir` is enough; the test that names the three files reads the directory
  directly.
- **D-P5: the `populated_cache` fixture moves to `tests/conftest.py` and gains
  `BAUMEISTER_REQUIRE_ASSETS`.** It is currently duplicated verbatim in two test files, and the
  step's done-condition ("the assets lane is green in CI") is unfalsifiable while a missing cache
  reports as a skip. The env var is a test-lane concern, so it lives in `tests/conftest.py` and
  not in `src/`.
- **D-P6: `EXPECTED_COLORMAPS = 3`.** Read off the same client jar the three existing counts were
  read off, sha1 `2dc72797acbc1b63fc16a11c4ac393605f453754`: `dry_foliage.png`, `foliage.png`,
  `grass.png`, no `.mcmeta` sidecars.

## Phase 1: The colormap tree in the cache

Everything in Python: the fourth extraction rule, the fourth count, the pin, the marker schema,
the CLI line, and the tests that hold them. It comes first because the CI job in phase 2 has
nothing to prove until the cache actually holds colormaps, and because this half is what step 2
imports.

### Changes

#### The pin

**File**: `src/baumeister/drop.py`
**Change**: one more expected count, and the docstring's account of what the counts are for grows
by the fourth tree. Same jar, same sha1, same reason: a stale pin fails an assets-lane test rather
than drifting silently.

```python
EXPECTED_BLOCKSTATES: Final = 1198
EXPECTED_BLOCK_MODELS: Final = 2657
EXPECTED_BLOCK_TEXTURES: Final = 1269
EXPECTED_COLORMAPS: Final = 3
```

#### The cache value

**File**: `src/baumeister/assets/cache.py`
**Change**: a fourth path constant, a fourth field on `AssetCounts`, a fourth directory property,
a fourth line in `counts()`, `as_dict()` and `_counts_of()`, and the marker schema to 2.

```python
MARKER_SCHEMA: Final = 2

COLORMAP_PATH: Final = ("assets", "minecraft", "textures", "colormap")


class AssetCounts(NamedTuple):
    blockstates: int
    block_models: int
    block_textures: int
    colormaps: int
```

`colormaps_dir` is a property in the same shape as `block_textures_dir`, and `counts()` counts
`.png` under it. Nothing else in the module changes.

#### The extraction table

**File**: `src/baumeister/assets/fetch.py`
**Change**: a fourth row, appended. The module docstring says "the three asset trees"
(`fetch.py:5`) and becomes four. `extract_jar` returns a four-field `AssetCounts` and
`_count_warnings` grows a fourth label.

```python
EXTRACT_RULES: Final = (
    ExtractRule("assets/minecraft/blockstates/", (".json",), ".json"),
    ExtractRule("assets/minecraft/models/block/", (".json",), ".json"),
    ExtractRule("assets/minecraft/textures/block/", (".png", ".mcmeta"), ".png"),
    ExtractRule("assets/minecraft/textures/colormap/", (".png",), ".png"),
)
```

The `JarIncomplete` guard (`fetch.py:171-176`) now covers the colormap tree too, which is what we
want: a jar with no colormaps is not a client jar for this drop.

Build the returned counts by explicit index rather than unpacking a list, so pyright in strict
mode is satisfied:

```python
    return AssetCounts(counted[0], counted[1], counted[2], counted[3])
```

#### The CLI

**File**: `src/baumeister/cli.py`
**Change**: a fourth `typer.echo` line in `assets_fetch`, `f"{result.counts.colormaps} colormaps"`,
before the `cached at` line.

#### The shared fixture

**File**: `tests/conftest.py`
**Change**: `jar_members()` gains two colormap PNGs (two, not three, so the synthetic counts stay
deliberately unlike the real pin and the count-warning test keeps testing what it tests).
`synthetic_jar` returns a four-field `AssetCounts`. The `populated_cache` fixture moves here from
the two test files that duplicate it, and an incomplete cache becomes a failure when
`BAUMEISTER_REQUIRE_ASSETS` is set:

```python
REQUIRE_ASSETS_ENV = "BAUMEISTER_REQUIRE_ASSETS"


@pytest.fixture
def populated_cache() -> AssetCache:
    cache = default_cache()
    if cache.is_complete():
        return cache
    message = f"asset cache for {DROP} is empty; run: uv run baumeister assets fetch"
    if os.environ.get(REQUIRE_ASSETS_ENV):
        pytest.fail(message)
    pytest.skip(message)
```

#### The tests

**File**: `tests/test_assets_cache.py`
**Change**: `COUNTS` gains a colormap count, `populate()` gains the colormap directory,
`test_cache_paths_hang_off_the_root` asserts `colormaps_dir`, and
`test_counts_on_an_empty_root_are_zero` compares against a four-zero tuple.

**File**: `tests/test_assets_fetch.py`
**Change**: `test_fetch_extracts_the_three_trees` becomes the four-tree test and asserts the
colormap directory is populated. `test_fetch_warns_when_the_counts_miss_the_pin` expects four
warnings, one of them naming colormaps.

**File**: `tests/test_cli.py`
**Change**: the fetch-reports-its-counts tests assert the fourth line.

**File**: `tests/test_assets_counts.py`
**Change**: drops its local `populated_cache` (now in conftest), asserts the four-field counts
against the pin, and adds the test the work order asks for by name:

```python
COLORMAP_FILES = frozenset({"grass.png", "foliage.png", "dry_foliage.png"})


def test_the_colormaps_are_there_by_name(populated_cache: AssetCache) -> None:
    found = {path.name for path in populated_cache.colormaps_dir.iterdir() if path.is_file()}
    assert found == COLORMAP_FILES
    assert len(found) == EXPECTED_COLORMAPS
```

The names matter and not just the count: step 4's resource loader will open `grass.png` and
`foliage.png` by name for the plains tint D9 fixes, and a drop that renames one should fail with
the filename in the message.

**File**: `tests/test_registry_assets.py`
**Change**: drops its local `populated_cache` (now in conftest). Nothing else.

### Success criteria

Automated:

- [x] `uv run ruff check .` and `uv run ruff format --check .` are clean
- [x] `uv run pyright` reports 0 errors
- [x] `uv run pytest -m "not paste and not assets"` passes, with no test skipped that was not
      skipped before
- [x] `uv run pytest tests/test_assets_cache.py tests/test_assets_fetch.py tests/test_cli.py`
      passes
- [x] `uv run baumeister assets fetch` prints a line ending in `colormaps` and exits 0 (this
      re-downloads the jar once on a machine whose cache was written by P1; see Migration notes)
- [x] `BAUMEISTER_REQUIRE_ASSETS=1 uv run pytest -m assets -v` passes with 0 skipped
- [x] `ls ~/.cache/baumeister/26.2/assets/minecraft/textures/colormap/` lists exactly
      `dry_foliage.png`, `foliage.png`, `grass.png`
- [x] With the cache moved aside (`BAUMEISTER_CACHE_DIR=$(mktemp -d) uv run pytest -m assets`),
      the lane skips with the message naming `uv run baumeister assets fetch` and exits 0, so a
      contributor without the cache is not blocked

Manual:

- [ ] `~/.cache/baumeister/26.2/fetch.json` reads `"schema": 2` and its `counts` object has four
      keys

### Missions

- M1 · Colormap tree in the asset cache
  class: specified · deterministic
  taste: low · difficulty: low
  writes: src/baumeister/drop.py, src/baumeister/assets/cache.py,
  src/baumeister/assets/fetch.py, src/baumeister/cli.py, tests/conftest.py,
  tests/test_assets_cache.py, tests/test_assets_fetch.py, tests/test_assets_counts.py,
  tests/test_registry_assets.py, tests/test_cli.py
  pattern: src/baumeister/assets/fetch.py (the existing `EXTRACT_RULES` rows and
  `_count_warnings`), tests/test_assets_counts.py (the shape of a pin assertion)
  forbid: .github/**, fixtures/**, docs/**, src/baumeister/registry/**,
  src/baumeister/finalize/**; no new dependency; no colormap-specific code path (a fourth tree is
  a fourth rule and a fourth field, nothing else); no vanilla asset committed
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: The assets lane in CI

The lane the work order's done-condition names. It comes second because it has nothing to assert
until the cache holds colormaps, and it leaves the fast lane exactly as it found it.

### Changes

#### The workflow

**File**: `.github/workflows/ci.yml`
**Change**: the existing `test` job is untouched. A second job, `assets`, is added below it. The
drop is read from the pin rather than written into the workflow, so bumping the drop stays an edit
to `src/baumeister/drop.py` and nothing else (ADR-015).

```yaml
  assets:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    env:
      NO_COLOR: "1"
      TERM: dumb
      COLUMNS: "200"
      BAUMEISTER_REQUIRE_ASSETS: "1"
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
        with:
          enable-cache: true
      - run: uv python install
      - run: uv sync --locked
      - name: Resolve the pinned drop and the cache key
        run: |
          drop=$(uv run python -c 'from baumeister.drop import DROP; print(DROP)')
          echo "BAUMEISTER_DROP=$drop" >> "$GITHUB_ENV"
          echo "ASSETS_CACHE_KEY=baumeister-assets-$drop-${{ hashFiles('src/baumeister/drop.py', 'src/baumeister/assets/**') }}" >> "$GITHUB_ENV"
      - name: Restore the extracted vanilla assets for the drop
        id: assets-cache
        uses: actions/cache/restore@v4
        with:
          path: ~/.cache/baumeister/${{ env.BAUMEISTER_DROP }}
          key: ${{ env.ASSETS_CACHE_KEY }}
      - run: uv run baumeister assets fetch
      - run: uv run pytest -m assets -v
      - name: Save the extracted vanilla assets for the drop
        if: steps.assets-cache.outputs.cache-hit != 'true'
        uses: actions/cache/save@v4
        with:
          path: ~/.cache/baumeister/${{ env.BAUMEISTER_DROP }}
          key: ${{ env.ASSETS_CACHE_KEY }}
```

Three things carry decisions and should not be simplified away:

- `BAUMEISTER_REQUIRE_ASSETS: "1"` is what makes a green check mean the lane ran. Without it, a
  cache that failed to land would report skips and pass.
- The key carries the drop **and** `hashFiles('src/baumeister/drop.py', 'src/baumeister/assets/**')`.
  A cache entry is immutable for its key; the hash is what lets the next widening save a fresh
  entry instead of restoring a stale one forever.
- Restore and save are split, and the save is a step that only runs on success and only on a
  miss. A half-finished fetch or a red lane saves nothing.

`paste.yml` is not touched.

### Success criteria

Automated:

- [x] `python3 -c "import yaml,pathlib; yaml.safe_load(pathlib.Path('.github/workflows/ci.yml').read_text())"`
      parses (any yaml on the machine; the workflow is not otherwise machine-checkable locally)
- [x] `grep -c 'not paste and not assets' .github/workflows/ci.yml` is 1, and
      `git diff main -- .github/workflows/paste.yml` is empty
- [x] The job's own commands, run locally in order, reproduce the lane:
      `uv run baumeister assets fetch` then `BAUMEISTER_REQUIRE_ASSETS=1 uv run pytest -m assets -v`
      passes with 0 skipped
- [x] `uv run python -c 'from baumeister.drop import DROP; print(DROP)'` prints `26.2` on one
      line with no extra output, which is what the cache path and key are built from

Manual:

- [ ] The pull request for this step shows two checks, `ci / test` and `ci / assets`, and both are
      green. The `assets` job log shows a cache miss on the first run, a jar download, and
      `6 passed` (not skips) from `pytest -m assets`.
- [ ] A second run on the same branch shows a cache hit, no download, `asset cache for 26.2 is
      already populated` from the fetch step, and the save step skipped.

### Missions

- M2 · Assets job in ci.yml
  class: specified · deterministic
  taste: low · difficulty: low
  writes: .github/workflows/ci.yml
  pattern: .github/workflows/paste.yml (a second job with its own cache step),
  .github/workflows/ci.yml (the existing job's uv setup steps, copied verbatim)
  forbid: .github/workflows/paste.yml; src/**; tests/**; the existing `test` job (its steps,
  its triggers and the `-m "not paste and not assets"` selector are unchanged); no third-party
  action beyond `actions/checkout`, `astral-sh/setup-uv` and `actions/cache`
  stop: Phase 2 Automated criteria
  depends on: M1 (the lane has nothing to assert until the cache holds colormaps, and the require
  flag it sets is added in M1)

## Validation Commands

In order, fastest first.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest -m "not paste and not assets"` (the fast suite; seconds, no container, no
  network)
- `uv run pytest tests/test_assets_cache.py tests/test_assets_fetch.py tests/test_cli.py`
  (the changed offline tests, named explicitly)
- `uv run baumeister assets fetch` (needs network on the first run after this change: the marker
  schema bump invalidates a P1-era cache, so the jar is re-downloaded once. On a machine with no
  network, report this and the next command as not run and treat the `ci / assets` check on the
  pull request as the authority)
- `BAUMEISTER_REQUIRE_ASSETS=1 uv run pytest -m assets -v` (the five tests that pass today plus
  the new colormap test: **6 passed, 0 skipped**. This is the exact pair the CI job runs)
- `python3 -c "import yaml,pathlib; yaml.safe_load(pathlib.Path('.github/workflows/ci.yml').read_text())"`
- `git diff --stat main -- .github/workflows/paste.yml` (must be empty)

Not run, and why:

- `uv run pytest -m paste` is omitted. This step touches no registry, finalizer, schematic writer
  or delivery code, and no fixture the paste lane uses. The diff is the assets package, the CLI's
  fetch command, their tests, and one workflow file.
- No production build check is configured for this repository, so there is no expensive final gate
  to run.

## Testing

The tests sit at the two seams named in Approach and no new test file is created.

- **`tests/test_assets_cache.py`** tests `cache.py` as a pure value over a directory: paths,
  counts, marker round trip. The colormap additions are one more directory in the `populate()`
  helper and one more field in the `COUNTS` constant, so every existing assertion keeps its shape.
- **`tests/test_assets_fetch.py`** tests `fetch_assets()` with the network stubbed and a synthetic
  jar built in-process (ADR-013 forbids a real jar in the repository, including as a fixture).
  The colormap rule is covered by the four-tree extraction test and by the count-warning test,
  which now expects four warnings.
- **`tests/test_assets_counts.py`** is the assets-lane test: it runs only against a real populated
  cache and is the one place the pin in `drop.py` is checked against what the drop actually
  shipped. The new `test_the_colormaps_are_there_by_name` is the work order's "a test counts the
  colormap files", written to fail with a filename rather than with a number.
- **`tests/conftest.py`** holds the shared `populated_cache` fixture after this step. Its prior
  art is the `paste_session` fixture in the same file: a fixture that skips with a message naming
  the command that would fix it. The new behaviour is that `BAUMEISTER_REQUIRE_ASSETS` turns that
  skip into a failure, which is what CI sets.

Nothing here needs tests written before the implementation; this is a widening of an existing
shape, not an architectural phase.

## Migration notes

Every machine with a cache populated by P1 re-fetches once when this lands. The marker gains a
fourth count and goes to `schema: 2`, so the old `fetch.json` reads as absent, `is_complete()`
returns false, and the next `baumeister assets fetch` downloads the client jar again (about 25 MB)
and re-extracts all four trees. There is nothing to run by hand and no data to convert: the fetch
is idempotent and the cache directory is not tracked by git. The one visible consequence is that
an assets-lane test run **before** the re-fetch skips rather than passes, with the message naming
the command to run.

No rollback is needed. Reverting the commit leaves a schema-2 cache on disk that the reverted code
reads as absent, and the next fetch rewrites it as schema 1.

## Manual test steps

1. `uv run baumeister assets fetch`. It should download the jar (not print "already populated"),
   then print four count lines ending with `3 colormaps` and the cache path.
2. `cat ~/.cache/baumeister/26.2/fetch.json`. It should read `"schema": 2` and its `counts` object
   should have four keys, with `"colormaps": 3`.
3. `ls ~/.cache/baumeister/26.2/assets/minecraft/textures/colormap/`. Exactly `dry_foliage.png`,
   `foliage.png`, `grass.png`. Open `grass.png`: it is a 256x256 triangle of greens, which is what
   step 4 will sample the plains tint out of.
4. `BAUMEISTER_REQUIRE_ASSETS=1 uv run pytest -m assets -v`. Every test passes, nothing skips.
5. Push the branch and open the pull request. Both `ci / test` and `ci / assets` should appear and
   go green. Read the `assets` job log: cache miss, jar downloaded, `pytest -m assets` reports
   passes and no skips, and the save step at the end reports a cache saved.
6. Push an empty commit to the same branch and watch the `assets` job again: cache hit, the fetch
   step prints `asset cache for 26.2 is already populated`, no download, and the save step is
   skipped.
7. After the step lands, fill in the step 1 row of `docs/work/p2.md` with `landed`, the run slug
   and the squashed commit sha.

## Status notes

- 2026-09-18 Written and approved in one non-interactive pass as the plan phase of the
  `p2-s01-assets-lane` Factory run. No question was left open: the six calls the procedure would
  have asked about are recorded under Decisions made during planning, and the three places this
  plan reads D14 more narrowly or more precisely than it is written are under Deviations from the
  decisions doc.
