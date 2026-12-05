---
type: decisions
title: Public release before the P4 rubric gate
date: 2026-12-04
status: decided
upstream:
  - docs/08-decisions.md
  - docs/work/p4.md
  - docs/work/studio.md
tags: [decisions, release]
---

# Public release before the P4 rubric gate

On 2026-12-04, the owner decided to open-source the repository before the P4
rubric gate is asserted. The owner requested the release while driving Studio
forward.

This decision supersedes the public launch timing in
[ADR-010](../08-decisions.md#adr-010-positioning-local-open-source-personal).
The P4 gate verdict remains in the [P4 work order](../work/p4.md).

## How it was published

The private repository's history could not be published as it stood: it
carries personal paths, raw evaluation records and development skills whose
redistribution rights are unconfirmed, and GitHub keeps pull request refs
for good. So the private repository was renamed `cjgayle1/baumeister-dev`
and stays the development repository, and a new public
`cjgayle1/baumeister` was created at the original address, which the owner
had already shared. The public repository holds snapshots made by
`scripts/public_export.py` under the policy in `scripts/public_export.toml`
(see `docs/13-releasing.md`), committed with the owner's GitHub noreply
address. Its README dates the project's history so a visitor can see it has
been in development since September 2026. Publishing a later snapshot is
the owner's call each time. `.claude/` and `.factory/` stay out of the
public copy until the owner confirms the rights to the skills ported from
another project.
