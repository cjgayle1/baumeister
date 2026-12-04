# Contributing

Install uv and Python 3.12 or later, then run `uv sync --locked` from the
checkout. See the [README](README.md#quickstart) for Node and renderer
requirements. Run the fast checks for engine and CLI changes.

```sh
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest -m "not paste and not assets and not render and not studio"
```

Four additional test lanes cover different dependencies.

| Lane | Command | Setup and coverage |
| --- | --- | --- |
| Assets | `uv run pytest -m assets` | Fetch with `uv run baumeister assets fetch` to compare the registry with vanilla assets. |
| Render | `uv run pytest -m render` | Fetch assets, run `npm ci --prefix renderer`, and install Xvfb and `xauth`. This checks real rendered output. |
| Paste | `uv run pytest -m paste` | Use the render setup and Docker Compose. This checks game behavior through the headless WorldEdit fixture for registry, finalizer, schematic writer, and delivery changes. |
| Studio | `uv run pytest -m studio` | Run `npm ci --prefix studio`, `npm run build --prefix studio`, and `uv run playwright install --with-deps chromium`. This exercises the built page in Chromium. |

Use Ruff for Python formatting and linting, Pyright for types, and pytest for
tests. Keep code self-explanatory and add comments when the code alone cannot
explain a choice. Write docs in plain, direct prose without em dashes or emoji.

The maintainers' development workflow and Factory runner are private tools.
The Baumeister skill installed by `baumeister init` lives in `skills/baumeister/`.
See [AGENTS.md](AGENTS.md) for repository conventions and the
[documentation index](docs/README.md) for project records.
