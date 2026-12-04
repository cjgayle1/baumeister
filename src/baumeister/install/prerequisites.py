"""The three things a build needs, checked by name with the command that fixes each.

Node on `PATH` with the major the renderer's `.nvmrc` names, every dependency of the renderer's
`package.json` present under its `node_modules`, and a complete asset cache. A check reads and
starts `node --version` and nothing else: no install is ever run on the user's behalf, the fix
is a printed command (P4 D13).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Final, cast

from baumeister.assets import AssetCache, default_cache
from baumeister.render import RENDERER_ENV, RendererMissing, renderer_root

NODE: Final = "node"
NPM: Final = "npm"
NODE_MODULES: Final = "node_modules"
NVMRC: Final = ".nvmrc"
PACKAGE_JSON: Final = "package.json"
VERSION_FLAG: Final = "--version"
RUN_TIMEOUT_SECONDS: Final = 10

NODE_NAME: Final = "Node"
NODE_MODULES_NAME: Final = "the renderer's node_modules"
CACHE_NAME: Final = "the asset cache"

CACHE_FIX: Final = "baumeister assets fetch"
RENDERER_FIX: Final = (
    "export BAUMEISTER_RENDERER=<the renderer/ directory of a baumeister checkout>"
)
NO_MAJOR_FIX: Final = "install Node, for example: nvm install --lts"


@dataclass(frozen=True)
class Prerequisite:
    """One of the three: what was found, or what is wrong and the command that fixes it."""

    name: str
    found: str | None
    """What was found, for example `v22.23.2 at /usr/bin/node`; None when missing."""
    problem: str | None
    fix: str | None
    """The command, printed and never run."""

    @property
    def ready(self) -> bool:
        return self.problem is None


def prerequisites(
    cache: AssetCache | None = None,
) -> tuple[Prerequisite, Prerequisite, Prerequisite]:
    """The three checks, in the order a build needs them. Honours `BAUMEISTER_RENDERER` and the
    cache environment of `default_cache()`."""
    renderer, problem = _renderer()
    return (
        _node(renderer),
        _node_modules(renderer, problem),
        _cache(cache if cache is not None else default_cache()),
    )


def _renderer() -> tuple[Path | None, str | None]:
    try:
        return renderer_root(), None
    except RendererMissing:
        override = os.environ.get(RENDERER_ENV)
        detail = (
            f"nothing with a {PACKAGE_JSON} at {override}"
            if override
            else "no renderer beside the package"
        )
        return None, detail


def _node(renderer: Path | None) -> Prerequisite:
    node = shutil.which(NODE)
    npm = shutil.which(NPM)
    wanted = _nvmrc_major(renderer) if renderer is not None else None
    if node is None or npm is None:
        missing = NODE if node is None else NPM
        return Prerequisite(
            NODE_NAME, None, f"{missing} is not on PATH", _node_fix(renderer, wanted)
        )
    version = _node_version(node)
    if version is None:
        return Prerequisite(
            NODE_NAME, None, f"{NODE} {VERSION_FLAG} did not run", _node_fix(renderer, wanted)
        )
    if renderer is not None and wanted is not None and _major(version) != wanted:
        return Prerequisite(
            NODE_NAME,
            None,
            f"node is {version} but {renderer / NVMRC} wants major {wanted}",
            _node_fix(renderer, wanted),
        )
    return Prerequisite(NODE_NAME, f"{version} at {node}", None, None)


def _node_modules(renderer: Path | None, problem: str | None) -> Prerequisite:
    if renderer is None:
        return Prerequisite(NODE_MODULES_NAME, None, problem, RENDERER_FIX)
    package_path = renderer / PACKAGE_JSON
    try:
        package = json.loads(package_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Prerequisite(
            NODE_MODULES_NAME,
            None,
            f"{package_path} does not parse",
            _npm_ci(renderer),
        )
    if not isinstance(package, dict):
        return Prerequisite(
            NODE_MODULES_NAME, None, f"{package_path} does not parse", _npm_ci(renderer)
        )
    manifest = cast(dict[str, object], package)
    dependencies = manifest.get("dependencies")
    if not isinstance(dependencies, dict) or not dependencies:
        return Prerequisite(NODE_MODULES_NAME, f"complete at {renderer}", None, None)
    names = cast(dict[str, object], dependencies)
    absent = sorted(
        name for name in names if not (renderer / NODE_MODULES / name / PACKAGE_JSON).is_file()
    )
    if absent:
        return Prerequisite(
            NODE_MODULES_NAME,
            None,
            f"{', '.join(absent)} not under {renderer / NODE_MODULES}",
            _npm_ci(renderer),
        )
    return Prerequisite(NODE_MODULES_NAME, f"complete at {renderer}", None, None)


def _cache(cache: AssetCache) -> Prerequisite:
    if cache.is_complete():
        return Prerequisite(CACHE_NAME, f"complete at {cache.root}", None, None)
    return Prerequisite(
        CACHE_NAME,
        None,
        f"the cache at {cache.root} is not complete",
        CACHE_FIX,
    )


def _node_fix(renderer: Path | None, major: int | None) -> str:
    if renderer is not None and major is not None:
        return (
            f"install Node {major} (the version in {renderer / NVMRC}), for example: "
            f"nvm install {major}"
        )
    return NO_MAJOR_FIX


def _npm_ci(renderer: Path) -> str:
    return f"npm ci --prefix {renderer}"


def _node_version(node: str) -> str | None:
    try:
        finished = subprocess.run(
            [node, VERSION_FLAG],
            capture_output=True,
            text=True,
            timeout=RUN_TIMEOUT_SECONDS,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    version = finished.stdout.strip()
    return version if _major(version) is not None else None


def _major(version: str) -> int | None:
    digits = version.lstrip("v").split(".")[0]
    return int(digits) if digits.isdecimal() else None


def _nvmrc_major(renderer: Path) -> int | None:
    try:
        wanted = (renderer / NVMRC).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return _major(wanted)
