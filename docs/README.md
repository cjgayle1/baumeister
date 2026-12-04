# The docs folder

Three kinds of document live here. The **numbered files** are the standing
design: what Baumeister is, how it is built, what has been decided. They are
maintained as the project evolves and they are the first thing to read. The
**dated folders** are the working record: what was researched, planned,
decided and validated on a given day, for a given piece of work. They are
appended to, never rewritten. And nothing under `docs/` is generated: the one
generated document, the API reference, lives in the skill directory,
`skills/baumeister/`, where the skill reads it. `assets/` holds the one
committed render, the README's hero image, a deliberate exception to ADR-013
recorded in the P4 ledger.

## Standing design

| File | Contents |
| --- | --- |
| `01-vision.md` | The full idea, the three surfaces, the north stars, the non-goals |
| `02-research.md` | Landscape and prior art |
| `03-architecture.md` | Layers, pipeline, components, assets and version policy |
| `04-building-api.md` | Primitives, material sets, techniques, palette tiers. The domain vocabulary |
| `05-data-strategy.md` | What is derived from real builds, from where, under what rules |
| `06-agent-loop.md` | The loop as a skill: procedure, commands, guardrails |
| `07-roadmap.md` | The dependency graph and the gate on each phase |
| `08-decisions.md` | The canonical decision log. Every ADR, and the index of the ones that live in `decisions/` |
| `09-evaluation.md` | Benchmark prompts, build lint, rubric |
| `10-harness.md` | Claude Code and OpenCode integration |
| `11-studio-and-live.md` | The studio, live mode, the show |
| `12-rendering.md` | How a picture of a build gets made: the two halves, the job seam, the view names, what `build` writes, the lanes |
| `13-releasing.md` | [Build, verify and publish a public snapshot](13-releasing.md) |

## The working record

| Folder | Contents |
| --- | --- |
| `work/` | Roadmap work orders with ordered steps, completion criteria and status |
| `research/` | What the code and docs say about a question, with file and line references |
| `decisions/` | Settled design choices, indexed in `08-decisions.md` |
| `plans/` | Implementation plans with success criteria and validation commands |
| `validations/` | Completed checks and findings left for human review |
| `reviews/` | Reviews of a change, with a verdict |

## The reference

| File | Made by | Contents |
| --- | --- | --- |
| `skills/baumeister/reference/api.md` | `uv run baumeister reference --write` | The whole building API as one file: how a blueprint is shaped, the values, the block tiers, and every registered primitive and technique from its signature and docstring |

It is generated from the code and never hand-edited; a docstring is the only
place any of it is written down, so a change to the file starts as a change to
a docstring and ends as a regeneration. It lives inside the skill directory,
`skills/baumeister/`, because that directory is what a plugin or
`baumeister init` carries to a user and everything the skill reads at run time
sits in it. The style files are mirrored beside it under
`skills/baumeister/styles/` by the same command, and
`uv run baumeister reference --check`, which CI runs, fails when either
drifts. `api-reference.md` here is a hand-written pointer to the generated
file, kept so the dated documents that link to it still work.

The reference is committed rather than built on demand because it is
effectively the prompt the blueprint author reads, and a prompt that changes
should be visible in a pull request diff.

Historical records may mention Factory and the maintainers' private
development workflow. The published files document the decisions and results.

## Naming

```
YYYY-MM-DD-<scope>-<description>.md
```

`<scope>` says which piece of work the document belongs to, so every artifact
for one step sorts together:

- `p1-s06` for step 6 of the P1 work order. Phase, then step.
- `studio`, `live`, `city`, `show` for the branches that hang off the roadmap
  rather than a numbered phase.
- Omitted for a question that belongs to the repo as a whole.

Examples:

```
docs/research/2026-09-16-p1-s06-gdmc-http-readback.md
docs/decisions/2026-09-16-p1-s07-finalizer-family-order.md
docs/plans/2026-09-17-p1-s07-finalizer.md
docs/validations/2026-09-18-p1-s07-validation.md
```

## Frontmatter

Every document in the working record opens with frontmatter. The fields that
matter across all of them:

```yaml
---
type: research | decisions | plan | validation | review
title: <name>
date: YYYY-MM-DD
phase: P1                            # the roadmap phase, when it has one
work-order: docs/work/p1.md, step 6  # when the work came from one
issue: 42                            # the GitHub issue, when there is one
upstream:
  - <the documents this one was built on>
tags: [<component>]
---
```

## Decisions: two homes, one index

`08-decisions.md` is the canonical log and stays the one place a reader looks
for "what did we decide". Decisions settled during a piece of work are
written as dated files in `decisions/` and indexed in `08-decisions.md` in the
same change.

A decision that contradicts a recorded ADR is not written until the ADR it
supersedes is named in the new document and marked superseded in
`08-decisions.md`.
