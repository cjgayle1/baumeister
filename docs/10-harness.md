# Harness integration

Baumeister runs inside Claude Code and OpenCode. This document records what
each harness provides, what it constrains, and how Baumeister is packaged
for both. Verified against the official docs in September 2026.

## The shared surface

Both harnesses:

- read skills from `.claude/skills/<name>/SKILL.md` and
  `~/.claude/skills/<name>/SKILL.md` (OpenCode also reads
  `.opencode/skills/`),
- can view PNG files from disk through their own read tool,
- run shell commands, edit files, and grep directories,
- honor `AGENTS.md` for project instructions.

That is the entire integration Baumeister needs. No MCP server, no custom
tools, no harness-specific code in the engine.

## Skill packaging

One directory per workflow skill. `skills/baumeister/` is the product's home:

```
skills/baumeister/
  SKILL.md              the procedure, hand-written, under 500 lines
  reference/api.md      generated from docstrings, token-budgeted
  reference/techniques.md
  reference/checklist.md
  styles/               a mirror of src/baumeister/data/styles/, one TOML per
                        style (P4 D9), written by the command that writes
                        reference/api.md
  cards/                retrieval cards, from P6
  exemplars/            permissioned exemplar renders, from P6
agents/
  baumeister-critic.md  the fresh-eyes critic the skill dispatches in Claude
                        Code (P4 D6), a subagent definition beside the skill
```

Everything generated in that tree is written by one command,
`uv run baumeister reference --write`, and checked by
`uv run baumeister reference --check`, which CI runs. The plugin bundles
`skills/baumeister/` and `agents/` and nothing else, and nothing the skill
reads at run time sits outside `skills/baumeister/`.

P4 ships one reference file rather than the three sketched above (P4 D8),
no hooks (P4 D14), and a critic subagent under `agents/` for Claude Code
(P4 D6). OpenCode runs on GLM 5.3 Flash, which declares image input (P4
D5).

Frontmatter is limited to the fields both harnesses and the Agent Skills
standard accept: `name`, `description`, `license`, `compatibility`,
`metadata`, and optionally `allowed-tools`. The directory name must equal
`name`. The description stays under 1024 characters. Scripts referenced in
the body use paths relative to the skill directory; Claude Code substitutes
its skill-directory variable and OpenCode prints the base directory, so one
body works in both.

## Rendering for the agent's eyes

- One PNG per view, at most 2000 pixels on a side, under 500 KB. Claude
  Code recompresses larger files to JPEG; OpenCode resizes above 2000
  pixels and silently drops oversized tool-result images.
- Labels, camera, and stats live in a sidecar JSON, not in the pixels.
- The CLI prints the exact render paths so the agent never guesses.
- For fine detail the skill tells the agent to crop and re-read rather
  than render a bigger image.

## Claude Code

- **Install.** The repository doubles as a plugin marketplace through
  `.claude-plugin/marketplace.json` with a `./` source. Users run
  `claude plugin marketplace add <owner>/baumeister` then
  `claude plugin install baumeister@baumeister`. The plugin's components are
  `skills/baumeister/` and `agents/`; it carries no Python, so the CLI still
  comes from a checkout (D3). A marketplace added from a local path copies
  the whole working tree, ignored files included, so a checkout should not
  be added as a marketplace: install the skill into a project with
  `baumeister init --claude` instead.
- **Subagents.** Background subagents keep read and shell tools, so a
  builder-per-plot city works. Subagent definitions live in `agents/`;
  `agents/baumeister-critic.md` is the critic of P4 D6, with `Read` as its
  only tool, and `baumeister init` writes it for Claude Code only (P4 D14).
- **Hooks.** Optional: a post-tool hook that runs lint after every build
  and injects findings as context; a pre-tool hook that blocks finishing
  while lint fails. Not required for v1.
- **Batch runner.** The evaluation runner (`benchmarks/run.py`) starts
  headless `claude -p` in a sealed directory outside the home directory,
  sealed by `--setting-sources project`, `--strict-mcp-config` and
  auto-memory off, so a session sees the arm's project settings and Claude
  Code's built-ins and nothing of the operator's, as P5 D5 was amended.

## OpenCode

- **Install.** From a checkout (`uv sync`, `npm ci --prefix renderer`,
  `baumeister assets fetch`), `baumeister init --opencode` writes the skill
  into `.opencode/skills/baumeister/` and allows `baumeister *` commands in
  `opencode.json` without prompts.
- **Images.** The read tool returns PNGs as attachments, gated by the
  model's declared image capability from the models.dev metadata. Local
  or self-hosted models often fail this gate. The skill notes that a
  vision-capable model is required.
- **Subagents drop images.** The critique step runs in the primary agent,
  against the same checklist the skill carries. The city procedure is Claude
  Code first.
- **Custom tools** can return image attachments directly, which would let
  build and view be one call. Undocumented; a possible later nicety, not a
  foundation.

## What baumeister init writes

In either harness, `baumeister init` owns the installed skill directory
wholly: missing and changed files are written and files the composed skill
lacks are removed, so it is safe to run again and a second run writes
nothing. It scaffolds `blueprints/`, a `runs/` ignore and one `AGENTS.md`
line pointing at the skill; for OpenCode it merges the `baumeister *`
permission into `opencode.json`, and a file it cannot parse is left alone
with the snippet printed to add by hand. It then checks the three
prerequisites by name (Node, the renderer's `node_modules`, the asset
cache) and prints the command that fixes each missing one rather than
running it. A directory with no checkout beside the package points
`BAUMEISTER_RENDERER` at a renderer directory; the wheel carries `SKILL.md`
and `agents/`, so a sealed directory needs no repository at all.

## Smoke test per phase

Each phase from P4 on ends with the benchmark cottage run once in Claude
Code and once in OpenCode. Claude Code is the daily driver; OpenCode is
kept working, not optimized.
