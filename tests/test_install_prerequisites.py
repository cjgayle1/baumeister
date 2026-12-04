"""The three prerequisites `init` checks, probed at the process boundary.

A fake `PATH` directory of scripts stands in for Node, a fake renderer directory behind
`BAUMEISTER_RENDERER` for the checkout, and a synthetic cache for the downloads, the way
`tests/conftest.py` already fakes the renderer. Every missing case asserts the name, the
problem and the exact fix command of plan decision I7.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Final

import pytest

from baumeister.assets import AssetCache, AssetCounts, fetch_assets
from baumeister.install import prerequisites
from baumeister.render import RENDERER_ENV

NVMRC_MAJOR: Final = 22
VERSION: Final = f"v{NVMRC_MAJOR}.18.0"
NODE_FIX: Final = (
    f"install Node {NVMRC_MAJOR} (the version in {{renderer}}/.nvmrc), for example: "
    f"nvm install {NVMRC_MAJOR}"
)
RENDERER_FIX: Final = (
    "export BAUMEISTER_RENDERER=<the renderer/ directory of a baumeister checkout>"
)
DEPENDENCIES: Final = ("deepslate", "gl", "pngjs")


def make_tools(
    tmp_path: Path,
    *,
    name: str = "tools",
    version: str = VERSION,
    with_node: bool = True,
    with_npm: bool = True,
) -> Path:
    directory = tmp_path / name
    directory.mkdir(exist_ok=True)
    if with_node:
        node = directory / "node"
        node.write_text(f"#!/bin/sh\necho {version}\n", encoding="utf-8")
        node.chmod(0o755)
    if with_npm:
        npm = directory / "npm"
        npm.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        npm.chmod(0o755)
    return directory


def make_renderer(tmp_path: Path) -> Path:
    root = tmp_path / "renderer"
    root.mkdir()
    (root / "package.json").write_text(
        json.dumps({"dependencies": {name: "^1" for name in DEPENDENCIES}}), encoding="utf-8"
    )
    (root / ".nvmrc").write_text(f"{NVMRC_MAJOR}\n", encoding="utf-8")
    for name in DEPENDENCIES:
        (root / "node_modules" / name).mkdir(parents=True)
        (root / "node_modules" / name / "package.json").write_text("{}", encoding="utf-8")
    return root


@pytest.fixture
def ready(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    temp_cache: AssetCache,
    synthetic_jar: tuple[Path, AssetCounts],
    offline_manifest: None,
) -> Path:
    jar, _ = synthetic_jar
    fetch_assets(temp_cache, jar=jar)
    monkeypatch.setenv("PATH", str(make_tools(tmp_path)))
    renderer = make_renderer(tmp_path)
    monkeypatch.setenv(RENDERER_ENV, str(renderer))
    return renderer


def test_all_three_ready(ready: Path) -> None:
    checks = prerequisites()

    assert all(check.ready for check in checks)
    assert all(check.problem is None and check.fix is None for check in checks)
    assert checks[0].found is not None and VERSION in checks[0].found
    assert checks[1].found == f"complete at {ready}"
    assert checks[2].found is not None


def test_node_absent_from_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ready: Path
) -> None:
    monkeypatch.setenv("PATH", str(make_tools(tmp_path, name="no-node", with_node=False)))

    node = prerequisites()[0]

    assert not node.ready
    assert node.problem is not None and "node is not on PATH" in node.problem
    assert node.fix == NODE_FIX.format(renderer=ready)


def test_npm_absent_from_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ready: Path) -> None:
    monkeypatch.setenv("PATH", str(make_tools(tmp_path, name="no-npm", with_npm=False)))

    node = prerequisites()[0]

    assert not node.ready
    assert node.problem is not None and "npm is not on PATH" in node.problem
    assert node.fix == NODE_FIX.format(renderer=ready)


def test_the_wrong_major_is_a_node_problem(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ready: Path
) -> None:
    monkeypatch.setenv("PATH", str(make_tools(tmp_path, name="old", version="v20.19.0")))

    node = prerequisites()[0]

    assert not node.ready
    assert node.problem is not None and "v20.19.0" in node.problem and "22" in node.problem
    assert node.fix == NODE_FIX.format(renderer=ready)


def test_a_node_that_does_not_run_is_a_problem(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ready: Path
) -> None:
    directory = make_tools(tmp_path, name="broken", with_node=False)
    script = directory / "node"
    script.write_text("#!/bin/sh\nexit 3\n", encoding="utf-8")
    monkeypatch.setenv("PATH", str(directory))

    node = prerequisites()[0]

    assert not node.ready
    assert node.fix == NODE_FIX.format(renderer=ready)


def test_no_renderer_at_the_environment_variable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ready: Path
) -> None:
    nowhere = tmp_path / "nowhere"
    monkeypatch.setenv(RENDERER_ENV, str(nowhere))

    renderer, node_modules = prerequisites()[:2]

    assert not node_modules.ready
    assert renderer.ready
    assert str(nowhere) in (node_modules.problem or "")
    assert node_modules.fix == RENDERER_FIX
    assert not (node_modules.name.startswith("Node"))


def test_a_dependency_missing_from_node_modules(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ready: Path
) -> None:
    import shutil

    shutil.rmtree(ready / "node_modules" / DEPENDENCIES[-1])

    node_modules = prerequisites()[1]

    assert not node_modules.ready
    assert DEPENDENCIES[-1] in (node_modules.problem or "")
    assert node_modules.fix == f"npm ci --prefix {ready}"


def test_an_empty_cache(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, ready: Path) -> None:
    monkeypatch.setenv("BAUMEISTER_CACHE_DIR", str(tmp_path / "empty-cache"))
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)

    cache = prerequisites()[2]

    assert not cache.ready
    assert cache.fix == "baumeister assets fetch"


def test_prerequisites_read_nothing_outside_their_three_places(
    monkeypatch: pytest.MonkeyPatch, ready: Path
) -> None:
    monkeypatch.delenv("BAUMEISTER_CACHE_DIR", raising=False)
    checks = prerequisites(cache=None)

    assert len(checks) == 3
    assert [check.name for check in checks] == [
        "Node",
        "the renderer's node_modules",
        "the asset cache",
    ]
    assert os.environ[RENDERER_ENV] == str(ready)
