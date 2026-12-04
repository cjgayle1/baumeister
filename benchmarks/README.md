# Benchmarks

The benchmark runner of P5 (D4 and D5 in
`docs/decisions/2026-09-26-p5-evaluation.md`, D5 as amended). It runs the
frozen prompt set in `prompts.yaml` on one **arm** through headless Claude
Code, one sealed directory per prompt, and collects what each session
produced. A set run scores nothing: lint numbers are copied out of the runs,
and the rubric is judged afterwards, by the owner or by the model judge ("The
judge" below). It grew out of the thin
loop of P4 (D4 in `docs/decisions/2026-09-22-p4-skill.md`), and the P4
baseline in `results/2026-09-24-p4-baseline/` is that loop's output.

Public snapshots include build outputs, structured scores and comparison
reports. Historical session records, probes and owner sittings are private.
The file descriptions below cover what a fresh run can produce locally.

The script never calls a model itself. The model is the `claude -p` session it
starts, and every session spends. `--provision-only` spends nothing; `--probe`
spends a few cents.

## Arms

An arm is a named configuration, one YAML file under `arms/`. A set runs
exactly one. Two ship:

- `p4-skill`: the baumeister skill and its critic, installed by `baumeister
  init --claude`, as the P4 baseline ran. The session is given the prompt
  verbatim.
- `p3-protocol`: the known-worse arm of D3. The same wheel and renderer, the
  reference that wheel generates as `reference.md`, the eight rubric lines as
  `rubric.md` (frozen as they read before P5 added anchors), and no skill,
  style file or critic. The session prompt says to build the prompt with the
  `baumeister` tool, names the two files, and says how to finish: notes with a
  `## Delivered` heading, and the delivered run's `final.schem` path as the
  last line, so its delivered run is chosen the same way the skill arm's is.

The fields, all required:

| Field | Meaning |
|---|---|
| `name` | the file's name without `.yaml`, a lowercase slug |
| `description` | one paragraph saying what the arm is |
| `ref` | the checkout ref the wheel is built from; it must be the checkout's HEAD |
| `protocol` | `skill` (`init --claude` in `work/`) or `reference` (`reference.md`, the arm's files and `blueprints/`, no skill) |
| `harness` | `claude-code`, the only one the runner drives |
| `model` | the model the session asks for, an alias such as `opus` |
| `session_prompt` | the text the session is given, with `{prompt}` exactly once where the benchmark prompt goes |
| `files` | file name to text, written into `work/`; empty for `skill`, and holding `rubric.md` for `reference` |

To add an arm, add a file; the runner refuses a malformed one with the file
and the field named. Never edit an arm a stored set ran on: a manifest cites
its arm by name and by the sha256 of the file's bytes, so the hash covers the
prompt wording and the files as well as the four settings, and an edited arm
is a different arm. A new configuration is a new name.

An arm's `ref` names a commit, and the runner refuses to run an arm whose ref
is not the checkout's HEAD. To run an arm at another commit, run from a
worktree checked out at it.

## The seal

Every session runs under the seal `project-settings-only`
(`seal.py`), three flags on the `claude -p` command:

- `--setting-sources project` loads project settings only, which is where
  `init` puts the skill and the critic. User settings, and with them
  `~/.claude/CLAUDE.md`, user skills, user agents and the plugins they enable,
  are not read.
- `--strict-mcp-config` with no `--mcp-config` leaves out every MCP server:
  user, project and the claude.ai connectors.
- `--settings '{"autoMemoryEnabled":false}'` turns auto-memory off, so a
  resumed or forced attempt cannot read notes an earlier attempt in the same
  sealed path left.

The flags are not the whole seal. Claude Code also walks from the working
directory up to the filesystem root and loads `CLAUDE.md`, `.claude/CLAUDE.md`
and `.claude/rules/` from every ancestor as the project's own instructions. A
sealed directory under the home directory would load `~/.claude/CLAUDE.md`
that way, so the sealed root is `/var/tmp/baumeister-sealed`, and a
`--sealed-root` with an instructions file (`CLAUDE.md`, `CLAUDE.local.md`,
`AGENTS.md`, `.claude/CLAUDE.md` or `.claude/rules`) anywhere above it is
refused.

What stays is Claude Code's own: its bundled skills, its built-in agents and
its built-in plugins. They are part of the harness version a manifest records.

`--bare` is not used. It reads auth only from `ANTHROPIC_API_KEY` or an
apiKeyHelper and never OAuth, so on a subscription box the session never
reaches the model, and it stops the project's own instructions loading too.
`--safe-mode` drops project skills, `--restricted` removes Bash, and
`--disable-slash-commands` turns every skill off: each removes what the arm
needs.

**The probe.** The seal is proved, not assumed:

```
uv run python -m benchmarks.run --arm p4-skill --probe
```

provisions one sealed directory for the arm and asks one question twice on
Haiku (`--probe-model` changes it): which instructions files are in your
context. The first session is a control without the seal flags, the second is
sealed. Each runs with `--output-format stream-json --verbose`, whose first
event lists the MCP servers, skills, plugins, agents and memory paths Claude
Code gave the session; the model plays no part in it. It prints seven checks
and a verdict, and exits 0 only for `sealed`. The probe runs without any
`--claude-arg`.

Its result lands in `results/<date>-probe-<arm>/`: `probe.json`, the two
streams verbatim (`probe-control.jsonl`, `probe-sealed.jsonl`) and
`provision.log`. In `probe.json`, `operator` is what the probe read from the
home directory (the path of `~/.claude/CLAUDE.md`, the names of user skills
and agents, never their contents), `control` and `sealed` are the two
inventories with the model's reply, and `checks` are:

| Check | Passes when |
|---|---|
| `instructions` | the sealed reply names no path outside the sealed directory |
| `skills` | no sealed skill is one of the operator's, and none is namespaced (`plugin:skill`) |
| `plugins` | every sealed plugin is built in |
| `mcp` | the sealed session has no MCP server |
| `memory` | the sealed session has no memory path |
| `arm` | `skill`: the `baumeister` skill and `baumeister-critic` agent are there; `reference`: neither is |
| `control` | the control saw something to exclude: it named the operator's `CLAUDE.md`, or had a skill or MCP server the sealed session lacks |

The verdict is `sealed` when all pass, `inconclusive` when only `control`
fails (the probe could not see what it should exclude), and `leaks`
otherwise. Run the probe again whenever Claude Code updates or an arm changes:
a set records in its manifest the newest sealed probe for its arm's hash and
the running Claude Code version, and prints a warning naming this command
when there is none.

## Before a run

On the machine that runs the set:

- `uv` on `PATH`, and Python 3.12 available to it (`uv venv --python 3.12`
  fetches one if needed).
- Node, and `renderer/node_modules` installed in the checkout
  (`npm ci --prefix renderer`), or another renderer given with `--renderer`.
  A Factory worktree has no `node_modules` of its own; point `--renderer` at
  the main checkout's `renderer/`.
- The asset cache: `uv run baumeister assets fetch` done once, so
  `~/.cache/baumeister/<drop>/` is complete.
- `claude` on `PATH` and logged in.

The runner imports its sibling modules, so it runs as a module from the
checkout root, `uv run python -m benchmarks.run`; as a file path it fails at
the first import.

A set refuses a checkout with uncommitted changes outside
`benchmarks/results/`: the wheel is built from the working tree, so a dirty
tree would make the recorded commit untrue. Commit first, or pass
`--allow-dirty`, and the manifest says `dirty: true`. `--provision-only` and
`--probe` never refuse.

Then check every sealed directory without spending:

```
uv run python -m benchmarks.run --arm p4-skill --provision-only
```

Each prompt should print `provisioned`, and each result directory's
`provision.log` ends with `ready to build`. For `p3-protocol` the
prerequisites are checked by the sealed Python calling the same three checks
`init` runs, so the skill is written nowhere. A prompt that prints
`provision-failed` names the command that failed in its manifest's `error`,
and its `provision.log` holds that command's output.

## Running a set

```
uv run python -m benchmarks.run --arm p4-skill
```

This builds the wheel fresh into `/var/tmp/baumeister-sealed/<set>/dist/` (the
wheel carries the skill, so a stale one would benchmark an old `SKILL.md`;
each set builds its own, so two sets started side by side never share one;
`--wheel PATH` uses a given one instead), then runs the ten prompts one after
another. Each session gets up to three hours; `--timeout-minutes N` changes
that, and the manifest records it. Nothing limits turns. The set lands in
`benchmarks/results/<date>-<arm>/`; `--label X` names it `<date>-X` instead.

A prompt that fails in any way (provisioning, a session error, a timeout, no
run built) is recorded and the set moves on to the next prompt. Only Ctrl-C
stops the set: the running session is killed, its prompt is recorded as
`interrupted`, and the script exits 130.

The exit code is 0 when every prompt this invocation attempted was delivered
(or provisioned, under `--provision-only`), 1 otherwise, and 2 for a usage
error.

**One arm, one commit.** A set holds exactly one arm, at one hash, built at
one commit. Running into a set that holds another arm, another hash of the
same arm, another commit or a schema 1 manifest is a usage error; use another
`--label` or `--date`.

**Resuming.** Run the same command again. Prompts whose manifest says
`delivered` are skipped; every other prompt runs again in a freshly rebuilt
sealed directory and its result directory is rewritten. A set is named by date
and label, so a set started before midnight is resumed with `--date
YYYY-MM-DD`. `--force` re-runs delivered prompts too.

**Some prompts.** `--only stone-cottage,chapel` runs just those ids, in file
order. An unknown id is a usage error and nothing runs.

**Two arms side by side.** Two invocations with different `--arm`s run at the
same time into two sets, each with its own sealed directories and wheel. Two
invocations of the same arm with disjoint `--only` lists can share a set, one
after the other: each writes only its own prompts' directories, `costs.jsonl`
takes one appended line per session, and `summary.md` is rebuilt from the
manifests after every prompt. Do not start two on one set at the same time:
each rebuilds the set's wheel in `<set>/dist/` first, and the second rebuild
would take the wheel file out from under the first.

**A spend stop.** `--stop-at-usd N` starts no further prompt once the costs
recorded for the set reach N. The prompts it did not start get a `skipped`
manifest, unless they already have a result from an earlier invocation, which
is kept. It is off by default, and it cannot see spend outside the set.

**The session command.** Each session is exactly

```
claude -p '<the arm's session prompt>' --model <the arm's model> \
  --permission-mode bypassPermissions --output-format json \
  --session-id <uuid> --setting-sources project --strict-mcp-config \
  --settings '{"autoMemoryEnabled":false}'
```

run from the sealed `work/` directory. The arm owns the prompt and the model.
`--claude-arg ARG`, repeatable, appends arguments to that command and is
recorded in the manifest; a flag the seal or the arm owns (`--model`,
`--setting-sources`, `--strict-mcp-config`, `--settings`, `--mcp-config`,
`--plugin-dir`, `--add-dir`, `--agents`, the system prompt flags, `--bare`,
`--safe-mode`) is a usage error. Pass a flag with a value as
`--claude-arg=--effort --claude-arg=high`. The generated session id changes
nothing the model sees; it is there so a session that dies without printing
its JSON can still be found.

## What sealed means here

Sealed follows P4 D10 and P5 D4: a fresh directory outside any repository and
outside the home directory, with the engine, the renderer and the assets
installed the way a user installs them, and a Claude Code session that loads
nothing of the operator's. For each prompt the script builds
`/var/tmp/baumeister-sealed/<set>/<id>/`:

1. a uv virtual environment on Python 3.12 in `.venv/`, with the wheel
   installed into it;
2. a copy of the renderer in `renderer/`, `node_modules` included as real
   files, `out/` left behind;
3. `work/`, prepared by the arm's protocol: for `skill`, `baumeister init
   --claude` writes the skill, the critic, `blueprints/`, `.gitignore` and
   `AGENTS.md` and checks the three prerequisites; for `reference`,
   `baumeister reference --out work/reference.md`, the arm's files,
   `blueprints/`, and the same three checks.

The asset cache is shared, read from `~/.cache/baumeister`. The session runs in
`work/` with the sealed `.venv/bin` first on `PATH`, `VIRTUAL_ENV` pointing at
it, and `BAUMEISTER_RENDERER` pointing at the sealed renderer. The checkout's
virtual environment, every `BAUMEISTER_*` variable, `CLAUDECODE` and
`CLAUDE_CODE_ENTRYPOINT` are removed, so a set launched from a Claude Code
session and one launched from a terminal look the same to the session.

`--sealed-root` moves the sealed directories; a root inside a git work tree,
or with an instructions file above it, is refused. The script removes a
sealed directory only when it carries the `.baumeister-bench` marker it wrote,
and refuses to build into any other directory that is not empty. Sealed
directories, the set's `dist/` included, are removed by hand.

P4's runner had a gap here: its sessions loaded the operator's
`~/.claude/CLAUDE.md`, user skills, plugins and MCP servers. The seal closes
it, and `results/2026-10-01-probe-p4-skill/` and
`results/2026-10-01-probe-p3-protocol/` are the probes that proved it on
Claude Code 2.1.287. `results/2026-10-01-seal-leak-under-home/` is the probe
that found the ancestor walk, run from the old root under the home directory.
The P4 baseline keeps the old conditions, so it stays in every comparison as
its own column.

## Reading a result

```
benchmarks/results/<date>-<label>/
  summary.md           one row per prompt, and the totals
  costs.jsonl          one line per session attempt, appended, never rewritten
  <id>/
    manifest.json      what ran, what it cost, what came out
    session.json       claude -p stdout, verbatim: the session's JSON object
    session.err        claude -p stderr, verbatim
    provision.log      every provisioning command and its output
    blueprints/        the session's blueprints/: <slug>.py and <slug>.notes.md
    run/               the delivered run directory, whole
```

The pictures to score are `run/iter_01/renders/`. The schematic is
`run/final.schem`. The notes are the author's own account of the build.

`manifest.json`, schema 2. Every path in it is relative to the result
directory, and each manifest stands alone, so the facts shared by the whole
set are repeated in every one.

| Field | Meaning |
|---|---|
| `schema` | 2 |
| `set` | `<date>-<label>` |
| `index`, `id`, `prompt` | the prompt's position in `prompts.yaml`, its id, its text verbatim |
| `session_prompt` | what the session was given: the arm's template with the prompt in it |
| `status` | see below |
| `error` | one line saying what went wrong, or null |
| `started_at`, `finished_at` | local time, provisioning included |
| `sealed_dir` | the sealed directory the prompt ran in; the next attempt rebuilds it |
| `arm.name`, `.sha256`, `.protocol`, `.ref`, `.commit` | the arm, the hash of its file, its protocol, its ref and the commit the ref resolved to |
| `baumeister.wheel`, `.wheel_sha256`, `.wheel_source` | the wheel installed, its hash, and whether it was `built` for the set or `given` with `--wheel` |
| `baumeister.commit`, `.dirty` | the checkout the wheel was built from, and whether it had uncommitted changes outside `benchmarks/results/` |
| `harness.name`, `.claude_version` | `claude-code` and its version |
| `harness.model`, `.models_used` | the model the arm asked for, and the models the session's `modelUsage` reports, which pin the dated model behind an alias |
| `harness.argv`, `.extra_args` | the exact command, and the `--claude-arg` arguments in it |
| `harness.timeout_seconds` | the session timeout |
| `harness.session_id` | the session's id |
| `harness.transcript` | the session's transcript under `~/.claude/projects/`, or null if not found; it is not copied, since the renders it read are inlined in it |
| `seal.name`, `.flags` | the seal and its flags |
| `seal.probe` | the sealed probe that covered this arm hash on this Claude Code version, as `<probe set>/probe.json`, or null when none had been run |
| `session.exit_code`, `.timed_out` | how the process ended |
| `session.subtype`, `.is_error`, `.cost_usd` | from `session.json`; null when unknown |
| `session.wall_clock_seconds` | the runner's own clock around the session process, the kill included |
| `session.build_count` | the run directories under `work/runs/`; a build that failed and removed its run directory is not counted |
| `delivered` | the delivered run, or null unless `status` is `delivered` |
| `delivered.run`, `.chosen_by` | the run's name in the session, and the rule that picked it |
| `delivered.schematic`, `.lint`, `.blueprint` | paths into `run/` |
| `delivered.lint_findings`, `.lint_clean`, `.raw_share`, `.carve_share` | from the run's `lint.json`: the finding count, the number of clean checks, the raw-placement share and the carve share (null where lint did not measure it) |
| `notes` | the notes files under `blueprints/` |
| `builds` | every run the session built, in order: its name, whether it is the one copied to `run/`, whether it holds `final.schem`, and its lint numbers |

`session` is null when no session started. `cost_usd` is null when it is
unknown (a timeout, an interrupted session, stdout that is not JSON), never
zero. No turn count or duration is reported: Claude Code's `num_turns` and
`duration_ms` are wrong for long headless sessions (the P4 chapel reported 2
turns and 28 seconds for 35 minutes), so they stay only in `session.json`,
verbatim.

Schema 1 sets, such as the P4 baseline, stay readable as they are:
`manifest.py` reads both schemas into one shape, and is what anything that
compares sets reads through. The schema 1 field table is this file as of
commit `d1051d7`.

The statuses:

| Status | Meaning |
|---|---|
| `delivered` | the session ended cleanly and the delivered run holds `final.schem` |
| `no-run` | the session ended cleanly and no run holding `final.schem` was found |
| `session-error` | `claude` exited nonzero, printed something other than one JSON object, or reported `is_error`; also any unexpected failure of the script around the session |
| `timeout` | killed at the session timeout with everything it started; cost unknown |
| `interrupted` | killed by Ctrl-C; the set stopped there |
| `provision-failed` | the venv, the wheel, the renderer copy or the arm's protocol failed; no session ran |
| `provisioned` | `--provision-only` stopped here |
| `skipped` | `--stop-at-usd` was reached before this prompt started |

Which run is the delivered one, in order: the last `runs/<name>/final.schem`
in the session's final message (`chosen_by: session`; the skill's finish
checklist and the P3 arm's prompt both end with it); else the first
`runs/<name>` under the `## Delivered` heading of the notes (`notes`); else
the newest run (`latest`). A named run that does not exist falls through to
the next rule. Whatever the status, the blueprints and the chosen run are
collected, so a failed session still leaves what it built; `delivered` is only
filled in for a `delivered` prompt.

## Reading the set

`summary.md` opens with the arm and the first twelve characters of its hash,
the commit (and whether it was dirty), the model, the seal with its probe, and
any extra arguments. Its table has one row per prompt with a result: status,
cost, minutes of wall clock, builds, the delivered run, its lint findings, raw
share and carve share. Under the table are three totals: the cost of each
prompt's latest attempt, the cost of every attempt in `costs.jsonl`, and how
many attempts have an unknown cost.

`costs.jsonl` has one line per session attempt, including attempts a later
re-run superseded, so a retry never hides what the failed attempt cost. Each
line holds `set`, `id`, `arm`, `started_at`, `status`, `cost_usd`,
`wall_clock_seconds`, `build_count` and `session_id`.

`cost_usd` is the `total_cost_usd` figure Claude Code reports. On a
subscription it is the list-price equivalent of the tokens used, not what was
billed.

## The judge

`judge.py` is the model judge of P5 D9: it scores stored builds against the
rubric's anchors in `docs/09-evaluation.md`, one sealed `claude -p` session
per build. It is reached through the runner:

```
uv run python -m benchmarks.run judge score results/<set> [--only ids]
uv run python -m benchmarks.run judge repeat results/<set> --of LABEL --only ids
uv run python -m benchmarks.run judge pairwise results/<set-a> results/<set-b> [--only ids]
```

**What the judge is given.** One message, in this order: the instructions
(`judge-score.md` or `judge-pairwise.md`), the prompt, the rubric and its
anchors, then for each build `query stats`, `query plan` for every level,
lint's nine checks with their locations, and every render of the build's last
iteration, each view named before its picture. The anchors are
`docs/09-evaluation.md` from `## The rubric` up to `### Worked examples`: the
scale, the half rule, the reading instructions and every anchor, but not the
worked examples, which describe one prompt with the owner's scores and name
the phases that built them. The text evidence is computed again from the
delivered `final.schem` by the engine at the judge's own commit, never copied
from what the author saved, so every set is read by one instrument. Only the
PNGs come from the run.

**What it is never given.** The blueprint, the author's notes, the style file,
`job.json` (which names the blueprint's path), `views.json`, lint's raw and
carve shares (they say who wrote a build, not what it is, and the carve block
names blueprint verbs), or which set, arm or phase built the build.

**Why the evidence is inline.** The session has no tool but `StructuredOutput`,
so it cannot open a file: what it saw is exactly what the runner sent, and
every judgement sees every view. The session still runs in a directory holding
the same files (`prompt.txt`, `anchors.md`, `stats.txt`, `plan-level-<n>.txt`,
`lint.txt`, `renders/`, under `A/` and `B/` for a pair), at
`/var/tmp/baumeister-sealed/judge/<uuid>/`. The path is opaque because Claude
Code's system prompt names the working directory: it never carries a set, an
arm, a prompt id or a run name.

**The seal.** Every judge session carries the seal flags of `seal.py`
unchanged, under the same sealed-root rules, plus three narrowings of its own:
`--tools ""` (no file, shell or web tools), `--permission-mode dontAsk`, and
`--no-session-persistence` (no transcript of base64 images under
`~/.claude/projects/`). The seal is proved per session, not by a separate
probe: each session's own init event is read, and the session counts as sealed
only when its tools are exactly `StructuredOutput`, it has no MCP servers and
no memory paths, every plugin is built in, and none of its skills is the
operator's or namespaced. A session that fails this stops the whole run, and
the exit is 1.

**The modes.**

- `score` scores every delivered build of a set, or the `--only` ids. Each
  answer is eight keys, `massing`, `depth`, `palette`, `roof`, `openings`,
  `interior`, `fidelity` and `claim`, each a whole-number `score` from 1 to 5
  and a one-sentence `reason` of at most 500 characters with no line break.
- `repeat` re-scores builds already scored under `--of LABEL`, for the
  test-retest number, into `LABEL-repeat-<n>`. It takes the original's model
  and refuses `--model`. It refuses before any session unless every selected
  id is `scored` under the original and the model, the anchors' hash, the
  instructions' hash, the schema's hash and every evidence file's hash all
  match: otherwise the second score would measure that change, not the
  judge's noise.
- `pairwise` judges each prompt the two sets share, in both orders: the first
  set's build is A in order one and B in order two. The judge must pick A or
  B. Both orders preferring the same build names it the winner (`first` or
  `second`); a split is a `tie`, which is what a position-biased judge gives.
  A prompt whose text differs between the sets is refused before any session,
  and an id one set lacks is recorded `no-build`.

**Retries.** Claude Code checks the answer against the schema through
`--json-schema`, and the runner checks it again. An attempt fails on a
timeout, a non-zero exit, a stream without its init or result event, an
`is_error` result (the budget cap included), no `structured_output`, or an
answer the runner's check rejects. A failed attempt is retried once, as a
fresh session; after two the judgement is `failed` with both reasons, and in
pairwise the prompt is `failed`, never a tie. A seal breach and Ctrl-C are
never retried and stop the run (Ctrl-C exits 130).

**Where judgements land.** A scoring goes to
`results/<set>/judge/<label>/<id>/`, beside what it judged; the set's own
reader skips `judge/`, which holds no manifest. A pairwise judging goes to
`results/pairwise/<set-a>--<set-b>/<label>/<id>/`. The default label is
`<today>-<model>`. A label holds one judge: one kind, one model, one anchors
hash, one instructions hash and one schema hash, and joining a label judged
otherwise is a usage error. Each id's directory holds:

- `judgement.json`: the status (`scored`, `judged` for a pair, `failed`,
  `no-build` or `no-evidence`), the scores or both orders and the winner, the
  judge (model, the models actually used, the Claude Code version, the seal
  and the judge's own flags, the budget, the timeout, the instructions file
  and its sha256, the schema's sha256, the commit and whether it was dirty),
  the anchors' source, sha256 and cut, the name and sha256 of every evidence
  file, every attempt with the session's checked inventory, and the cost.
- `message.json` (`message-1.json` and `message-2.json` for a pair): the
  message as sent, each image replaced by its file name and sha256.
- `attempt-<n>.jsonl` and `attempt-<n>.err` (`order-<o>-attempt-<n>` for a
  pair): each session's stream and stderr, verbatim.

The label directory also holds `costs.jsonl`, one line per session, and
`summary.md`, one row per id with its eight scores (or its winner) and cost.
Re-running the same command skips ids already `scored` or `judged` and judges
the rest again; `--force` re-judges everything. `--stop-at-usd X` starts no
session once the label's `costs.jsonl` reaches X.

**The sealed directory.** It is removed once the judgement is recorded, since
`judgement.json` and `message.json` already name and hash every file it held.
A failed judgement keeps its directory for diagnosis (`staged_dir` in the
record) until it is removed by hand.

**Cost.** Each session is capped with `--max-budget-usd 3`
(`--session-budget-usd` changes it). Claude Code checks that cap only after a
turn, so it bounds a runaway session and never the first answer: a judgement
is one turn, and an Opus judgement of one build costs roughly $0.30 to $0.60.

**Run it from the checkout that ran the set.** Renders are gitignored, so a
clone holds the manifests and the schematics but no PNGs. A delivered build
with no PNGs under its last `run/iter_NN/renders/` is recorded `no-evidence`
without a session, and the run exits 1. A result that was not delivered, or
whose `run/final.schem` is missing, is recorded `no-build`, also without a
session. The set directory can be anywhere (`SET_DIR` is any path), so a
worktree can judge a set whose renders live in the main checkout; its
judgements land under the worktree's own `results/` unless `--results-root`
says otherwise. Like a set run, the judge refuses a checkout with uncommitted
changes outside `benchmarks/results/` unless `--allow-dirty`, because the
commit pins the engine that wrote the text evidence.

## Comparing sets

`compare.py` is the compare command of P5 D8: it writes one markdown report
from the stored results of any sets.

```
uv run python -m benchmarks.compare results/<set-a> [results/<set-b> ...]
    [--judge LABEL] [--replicates X,Y] [--results-root DIR] [--out FILE]
```

**What it reads.** Each result's `manifest.json` (through `manifest.py`, so
schema 1 and schema 2 sets compare in one report), the delivered run's
stored `lint.json`, the sha256 of `run/final.schem`, the judge's
`judgement.json` files under `<set>/judge/` and `pairwise/`, and the owner's
sitting records and answers under `owner/`. Every one of these is tracked, so
a clone regenerates the report. It never reads renders or `events.jsonl`,
never runs `query` or `lint`, and never calls a model. Lint is read as it was
stored, not recomputed, which keeps the report independent of the engine's
commit; a schema 1 `lint.json` has no carve block, so its carve share reads
`not measured`, never zero.

**What it says, in order.**

1. The command that regenerates it.
2. The sets: manifest schema, arm and its hash (`none, P4 runner` for schema
   1), commit, model, Claude Code version, seal (schema 1 sessions loaded the
   operator's settings, see "What sealed means here"), prompts delivered, the
   author cost of the latest attempts, the median wall clock and where it came
   from, and the median build count.
3. Lint per D7: for each of the nine checks, `k/n clean, F findings` per set;
   the raw and carve shares as median and maximum; the builds clean on all
   nine. Then the differences per pair of sets, each with its floor and
   verdict, and one row per prompt.
4. The rubric: each set's judge (model and the hashes of the anchors, the
   instructions and the schema), with a warning when they differ between
   sets; the mean per line per set, with the owner's mean beside it where the
   owner scored; the differences paired by prompt; and every build's eight
   scores, written `4 / owner 3` where the owner scored it.
5. Agreement with the owner, per judge label that scored a build the owner
   scored: per line and overall, the share of exact matches, the share within
   one, and the mean of judge minus owner. Then, for pairwise sittings, how
   often each judge pairwise label's winner is the owner's pick.
6. Pairwise: per pair of sets, each judge label's wins by set name, ties,
   failures and missing builds, each owner sitting's picks, and one row per
   prompt.
7. The noise floor, and the rule.
8. Not compared: every result, `lint.json`, judgement or answer left out, and
   why.

**Which judge.** `--judge LABEL` names the score label read in every set; a
set without it reads `not judged under LABEL`. Without the flag, a set with
exactly one score label (repeats aside) uses it, a set with more is a usage
error naming them, and a set with none is `not judged`. Agreement is
reported for every score label that scored a build the owner scored, so a
calibration label sits beside the main judge without a flag.

**The noise floor (D3).** Two sources. The judge's test-retest: for each
build re-scored by `judge repeat` under the chosen label, the absolute change
of each line, averaged; this is the change of one build's score, larger than
the wobble of a set's mean, so it is conservative. The run-to-run difference:
`--replicates X,Y` names two compared sets that ran the same arm, and their
difference on each metric is its floor. A metric's floor is the larger of the
two that exist. A difference above it is `beyond`, otherwise `within`; with
neither source it has `no floor`, and the replicate pair's own row reads `the
noise pair`. Lint has no test-retest term.

**Stale records.** A judgement or an owner answer records the sha256 of the
`final.schem` it read. When the set's current schematic differs (the prompt
was re-run since), the record is left out and listed under "Not compared".
A build the owner scored in two sittings uses the later answer.

**Determinism.** The report holds no timestamp, no host name and no absolute
path; sets are named by their directory names, every list is sorted, and
numbers have fixed formats. Run twice, or from a copy of the tree, it is the
same bytes. It is written to `results/compare/<a>--<b>[--<c>].md` unless
`--out` says otherwise, and the command prints the path. Usage errors (a set
named twice, a path with no manifests, a prompt whose text differs between
sets, `--replicates` naming a set not compared, two judge labels and no
`--judge`) exit 2 and write nothing.

## The owner's pages

The owner scores builds and picks between pairs on two kinds of static page.
The answers land as files in the results tree, so nobody moves a file by hand.

```
uv run python -m benchmarks.compare pages score results/<set> --only ids --sitting NAME
uv run python -m benchmarks.compare pages pairwise results/<set-a> results/<set-b> \
    --sitting NAME [--only ids] [--seed N]
uv run python -m benchmarks.compare serve SITTING_DIR [--host 127.0.0.1] [--port 8765]
```

The server listens on loopback by default and has no authentication.

1. Run `pages` from the checkout that holds the renders; it prints the
   sitting directory and the `serve` command.
2. Run `serve` with that directory. For access over a private tailnet, pass
   `--host` with the serving machine's tailnet hostname or IPv4 address.
3. Open the printed URL and work through the list.
4. Ctrl-C the server when done, then commit the sitting directory.

**Where things live.** A scoring sitting's record is
`results/<set>/owner/<sitting>/sitting.json`, beside the judge's labels; a
pairwise sitting's is `results/pairwise/<a>--<b>/owner/<sitting>/sitting.json`.
Each answer is `answers/<id>.json` in the same directory, and a second answer
to the same build replaces the first. The judge refuses `--label owner`,
since that name holds the sittings. The pages are written to
`/var/tmp/baumeister-pages/<sitting>/` (`--pages-root` moves them): copies of
the renders and HTML, rebuilt from the record at will, outside the checkout.

**What the pages show.** The judge's evidence, gathered the judge's way: the
prompt, every render of the last iteration, `query stats`, `query plan` for
every level and lint's nine checks. Never the set, the arm, the run name, the
blueprint, the notes, the style file, `job.json`, `views.json` or the shares.
A scoring page shows the scale at the top, then each rubric line with five
buttons, its anchors and an optional note, and an optional comment. A
pairwise page shows the two builds view by view, left and right, and asks
for one of them; there is no tie. The pages are plain HTML with no script.

**The key.** Which side of each pair is which set is drawn from a seed
(`--seed` fixes it) and written only into `sitting.json`. The server serves
only `.html` and `.png` files inside the pages directory, which never holds
the record, so the page cannot fetch the key. A pairwise answer records
`left` or `right` as the owner clicked it; the report resolves it through the
key.

**A sitting is fixed once written.** Running `pages` again with the same
arguments keeps the record and rebuilds the pages; with other sets, ids,
seed, anchors or builds it refuses and asks for a new `--sitting`. The pages
directory carries a marker with the record's token: `pages` replaces only its
own sitting's pages, and `serve` refuses pages whose token is not the
record's.

**The server.** Standard library only, in the foreground, no authentication:
it lives on the tailnet for one sitting. `POST /<n>/answer` checks the form
(eight whole scores from 1 to 5, or a pick; notes of at most 2000
characters), writes the answer atomically and links to the next unanswered
item; an invalid form is refused with what was wrong and writes nothing.

The answer files:

```json
{"schema": 1, "kind": "score", "sitting": "calibration", "item": 2,
 "set": "2026-09-24-p4-baseline", "id": "stone-cottage", "prompt": "...",
 "build": {"run": "20260924-131958-stone-cottage", "schematic_sha256": "..."},
 "anchors": {"source": "docs/09-evaluation.md", "sha256": "..."},
 "scores": {"massing": {"score": 4, "note": null}, "...": "all eight lines"},
 "comment": null, "submitted_at": "2026-10-02T10:14:03-05:00"}

{"schema": 1, "kind": "pairwise", "sitting": "gate", "item": 3,
 "id": "chapel", "prompt": "...", "pick": "left", "note": null,
 "submitted_at": "2026-10-02T10:30:41-05:00"}
```

## Adding a prompt

Prompts are frozen so results stay comparable across phases. To add one,
append a new entry with a new id to `prompts.yaml` and the same text to the
list in `docs/09-evaluation.md`; a test holds the two to the same list. Never
edit, reorder or remove an entry, and never change an id: the id names the
prompt's result directory in every set.
