---
type: reference
title: Baumeister building API reference (moved)
---

# Baumeister building API reference

The reference now lives in the skill it is written for, at
`skills/baumeister/reference/api.md`, with the style files beside it in
`skills/baumeister/styles/`. Both are generated: `uv run baumeister reference --write` writes
them and `uv run baumeister reference --check` fails when they drift from the code. Nothing
under `docs/` is generated.
