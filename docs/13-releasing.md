# Public snapshots

Baumeister is developed in a private repository. A public release starts
with one snapshot commit in a separate repository. The owner decides
whether to publish each snapshot and which public repository to use.

## What goes into a snapshot

The private checkout's `scripts/public_export.toml` has the exclusion globs,
text rewrites and public documentation edits. The exporter reads this policy
from the private checkout's committed `HEAD` and the snapshot files from the
requested commit. An edit that no longer matches its source text stops the
export so the maintainer can update the policy and review the result.

- The private development skills have unconfirmed redistribution rights.
  Factory's configuration, operating ledgers and onboarding files also
  stay private. The shipped `skills/baumeister/` and `agents/` stay in the
  snapshot.
- The snapshot keeps benchmark prompts, blueprints, manifests, project
  renders, lint, schematics, structured judge scores and comparison
  reports. Raw session and judge messages, probes, owner sittings,
  per-attempt cost logs and private work-order ledgers stay private.
  Retained reports can contain measured benchmark costs and summarize
  owner judgments. The source records for those judgments stay private.
- Text rewrites generalize personal paths, hostnames and contact details.
  Result manifests omit session IDs, transcript locations and private probe
  paths. Judge scores omit raw attempt metadata. Documents guide public
  readers through contributor setup, the published records and GitHub's
  private vulnerability reporting form.
- Local dependency installs, caches, fixture server downloads, personal
  runs and corpus files stay private. The published tools fetch vanilla
  assets from upstream. See the [data strategy](05-data-strategy.md)
  and [third-party notices](../NOTICE.md).

## Build and verify locally

From the private checkout, use a new or empty output directory outside the
checkout. Add `--ref <commit>` to export a commit other than `HEAD`.

```sh
candidate=$(mktemp -d)
uv run python scripts/public_export.py --out "$candidate"
cd "$candidate"
git init -q -b main
git add --force --all
git diff --cached --stat
```

Stage the fresh export before installing dependencies. Force-add includes
tracked benchmark artifacts covered by the development checkout's ignore
rules. The index now holds just the snapshot and can be reviewed without any
private commits or refs. Run the checks below with Node, Playwright Chromium,
Xvfb, `xauth` and the vanilla asset cache available. The
[contributing guide](../CONTRIBUTING.md) covers their setup.

```sh
uv sync
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest -m "not paste and not assets and not render and not studio"
npm ci --prefix renderer
npm ci --prefix studio
npm run build --prefix studio
BAUMEISTER_REQUIRE_STUDIO=1 uv run pytest -m studio
BAUMEISTER_REQUIRE_RENDERER=1 uv run pytest -m render
```

Review staged paths and scan staged content for private identifiers and
credential patterns. Inspect the largest files and any binary assets for
provenance. Compare the export with the previous public tree when updating
an existing release. Re-export from a private commit if corrections are
needed.

## Publish an approved snapshot

Run these commands only once the owner authorizes that snapshot for
publication. Set `public_url` to the separate public repository's clone URL.

```sh
git config --local user.name "Christopher Gayle"
git config --local user.email "67061710+cjgayle1@users.noreply.github.com"
git remote add origin "$public_url"
```

For the first snapshot, the public repository starts empty. For each later
snapshot, fetch the public branch and set it as the parent while preserving
the staged export.

```sh
git fetch --no-tags origin main
git reset --soft FETCH_HEAD
```

Review the staged diff again, commit and check both identity fields before
pushing the public branch.

```sh
git diff --cached --stat
git commit --no-gpg-sign -m "Baumeister public snapshot"
git log -1 --format='%an <%ae>%n%cn <%ce>'
git push -u origin main
```
