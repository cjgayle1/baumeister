---
type: plan
title: Studio step 2, the server
date: 2026-11-29
status: ready
work-order: docs/work/studio.md, step 2
phase: Studio
upstream:
  - docs/work/studio.md, step 2
  - docs/decisions/2026-11-29-studio.md (D5, D7, D8, D10, D11)
  - docs/11-studio-and-live.md
  - docs/plans/2026-11-29-studio-s01-index.md
tags: [plan, studio, server, cli]
---

# Plan: Studio step 2, the server

`baumeister ui serve` opens Studio on `127.0.0.1:8765` by default and
prints its URL. The server gives the next steps a way to display runs,
download their files, and save the owner's marks and picks.

## Current state

The Studio CLI lists roots and rebuilds a disposable SQLite index. The
index records the run path and gallery metadata. The run manifest lists
its iteration directories, and the marks module owns the read and write
format for `marks.json`.

## Approach

Use the standard library's threaded HTTP server. Follow the sitting
server's binding and confinement patterns in a new product module. Reuse
the Studio index, run manifest reader, and marks writer so the CLI, gallery
and review desk share the same data formats.

| Method | Route | Result |
|---|---|---|
| GET | `/api/runs` | Gallery rows. Exact filters for collection path, set name, arm, prompt id, tag, favorite, style, drop and harness. |
| GET | `/api/runs/{id}` | A gallery row with iterations, artifact links, and judge scores. |
| GET, HEAD | `/api/runs/{id}/files/{path}` | An available render PNG, blueprint, lint file or schematic. |
| GET | `/api/collections` | Benchmark collection paths, names and run counts. |
| PUT | `/api/runs/{id}/marks` | Replace favorite, tags and note with the supplied JSON fields and return saved marks. |
| GET | `/api/picks` | Saved picks in recording order. |
| POST | `/api/picks` | Record a pair of indexed runs, a verdict and a note. |
| GET, HEAD | `/` and static page routes | The built page and its assets. A plain message at `/` when the page is absent. |

IDs encode indexed paths as URL-safe tokens. A request must match an
indexed run and use one of its allowed artifacts. Check resolved paths,
reject symlinks and traversal, and require the stored run path to be
within its indexed root. List only files Studio can serve, and use the
manifest to choose the iteration directories.

Build the index at startup and refresh it every 30 seconds while serving.
Read it through short-lived, read-only connections so an external
`baumeister ui rebuild` can replace it. Read marks beside each run so
edits show up immediately. The HTTP mutation routes write marks and picks
only.

Save picks in `<data>/picks.json`, as an object with `schema: 1` and a
`picks` array. Each entry has `left` and `right` objects with `path`,
`set`, `arm` and `prompt_id`, plus `verdict` (`left`, `right`,
`tie`), `note`, and `created_at` (UTC ISO 8601). The benchmark fields
are null where unavailable. A process lock serializes pick writes, and
atomic replacement keeps a partial write from damaging saved picks. The
array preserves repeat assessments and records which run was on each
side.

Serve the Vite output from `src/baumeister/studio/web/` beside the server
code. Step 3 owns the build configuration. Serve the entry page for
extensionless application paths when the build is present.

## Decisions

Use a `serve` subcommand alongside `import` and `rebuild`. Keep the
existing group help as the bare command. This implements the Studio
decisions as recorded.

## Phase 1: HTTP server, persistence and proof

Implement the routes, add the CLI command, and document the API and disk
formats. Use in-process HTTP tests with the fixture tree and an ephemeral
port:

- Gallery metadata and filters, collection counts, and the run detail
  with several iterations and judge scores.
- A render, blueprint, lint and a schematic download. Refuse missing
  files, non-artifacts and unknown run IDs.
- Refuse encoded parent traversal, absolute paths, and symlinks to
  files or directories out of a run. Refuse writes through an unindexed
  run, a replaced run directory, a symlinked sidecar or picks file, and
  invalid requests.
- Round-trip marks and all three verdicts. Rebuild the index from scratch
  and check the changes survive. Add and remove runs while serving and
  check the refreshed gallery.
- Page absent, page and assets present, and the CLI's help and binding
  defaults.

## Validation Commands

```sh
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest -m "not paste and not assets and not render"
```

## Manual test steps

Make the test fixture tree outside the checkout, set
`BAUMEISTER_DATA_DIR` to a throwaway directory, and import the tree with
the CLI. Start `uv run baumeister ui serve --port 0`. Curl the gallery,
collections, and at least one detail or file route, then stop the process.
Check for absence of the default `roots.txt` afterwards.
