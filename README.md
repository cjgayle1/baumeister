# Baumeister

Baumeister turns a description into a Minecraft Java Edition structure you
can paste into a world with WorldEdit. Give Claude Code or OpenCode a prompt.
The agent writes a Python blueprint, uses Baumeister to render and check it,
and produces a `.schem` file. Baumeister runs locally and makes no model
calls. You can build with the game closed.

Baumeister is an independent project. It is not an official Minecraft
product, not approved by or associated with Mojang or Microsoft. See
[NOTICE.md](NOTICE.md).

![A stone cottage with a mossy roof, rendered by Baumeister](docs/assets/p4-gate-stone-cottage-iso_045.png)

*Built from the prompt “a stone cottage with a mossy roof” using the
Baumeister skill in Claude Code.*

## Status

Baumeister is alpha and installs from a checkout. The CLI, renderer, building
API, agent skill, and benchmark tools are available. The offline core (P1)
passed its gate. P2 through P5 closed by record without passing their gates.
Studio, the local web app for browsing, reviewing, viewing in 3D and
remixing builds, passed its gate on 2026-12-04. See the
[roadmap](docs/07-roadmap.md).

## History

Baumeister has been in development since September 2026. It was built in a
private repository, phase by phase, each phase with a written decision
record, a work order and a gate. This public repository starts from a
snapshot of that work taken on 2026-12-04. The earlier commit history, more
than 200 commits, stays private because it carries personal paths and raw
evaluation logs, but the dated records it produced are all here:

| Phase | Dates | Record |
|---|---|---|
| Vision and design | 2026-09-14 onward | [docs/01-vision.md](docs/01-vision.md), [docs/08-decisions.md](docs/08-decisions.md) |
| P1, the offline core | 2026-09-15 to 2026-09-18 | [docs/work/p1.md](docs/work/p1.md) |
| P2, the renderer | 2026-09-18 to 2026-09-20 | [docs/work/p2.md](docs/work/p2.md) |
| P3, the building API | 2026-09-20 to 2026-09-22 | [docs/work/p3.md](docs/work/p3.md) |
| P4, the agent skill | 2026-09-23 to 2026-10-07 | [docs/work/p4.md](docs/work/p4.md) |
| P5, evaluation | 2026-09-26 to 2026-10-07 | [docs/work/p5.md](docs/work/p5.md) |
| Studio | 2026-11-29 to 2026-12-04 | [docs/work/studio.md](docs/work/studio.md) |

Each decision record in [docs/decisions/](docs/decisions/) and each plan in
[docs/plans/](docs/plans/) carries the date it was written.

## Quickstart

Use Linux with [uv](https://docs.astral.sh/uv/), Python 3.12 or later, Node
`>=22.18 <23` (for the renderer and Studio page build), and Xvfb with `xauth`
(on Debian or Ubuntu, `sudo apt-get install xvfb xauth`). Have Claude Code
installed and signed in. The first asset fetch downloads vanilla game assets
from Mojang to your local cache. Baumeister never redistributes them.

Copy the clone URL from this repository's Code menu and set
`BAUMEISTER_REPO_URL` to that URL.

```sh
git clone "$BAUMEISTER_REPO_URL" baumeister
cd baumeister
npm ci --prefix renderer
uv tool install --python 3.12 --editable .
baumeister assets fetch

cd ..
mkdir baumeister-builds
cd baumeister-builds
baumeister init --claude
claude
```

If the shell cannot find `baumeister`, run `uv tool update-shell` and open a
new shell. Keep the checkout in place while using the editable install.

Ask Claude Code to “Use the Baumeister skill to build a stone cottage with a
mossy roof and give me the path to the finished schematic.” OpenCode users
can initialize with `baumeister init --opencode` and give it the same prompt.

The CLI prints the run directory under `baumeister-builds/runs/`. It contains
`final.schem`, the blueprint, and rendered views in `iter_01/`. The last run
the agent selects is the one to use.

To import it, install WorldEdit in Minecraft Java Edition for the build's
target version (currently 26.2). Copy `final.schem` into WorldEdit's schematics
folder, open the world, and run `//schem load final.schem`. Stand where you
want the structure and run `//paste`.

## Studio

Run `baumeister ui` and open the URL it prints. Studio lets you browse runs
and benchmark collections, inspect each build's renders, iterations,
blueprint and lint report, turn it in 3D with a floor cut, favorite, tag and
note builds, compare two builds or two collections and record which is
better, and copy a remix command for your agent. New builds appear
automatically. To add an older runs folder, use `baumeister ui import <dir>`.

## More information

- [Building API](docs/04-building-api.md) and [agent loop](docs/06-agent-loop.md)
- [Harness integration](docs/10-harness.md) and [rendering](docs/12-rendering.md)
- [Documentation index](docs/README.md) and [contributing](CONTRIBUTING.md)
- [MIT license](LICENSE) and [third-party notices](NOTICE.md)
