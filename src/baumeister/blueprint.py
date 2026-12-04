"""The blueprint contract (D6): a Python file with `build(b)` and `API_VERSION = 1`.

A blueprint is plain Python with no sandbox (`docs/04-building-api.md`). This module loads one by
path, refuses a file that does not keep the contract, and hands `build` a `BuildContext`: the raw
verbs over a fresh grid and a generator seeded from the run's seed, so the same seed gives the
same build.

Version 1 is the building API. `b` is unchanged from version 0, verbs, generator and grid alike;
what version 1 adds is `baumeister.api`, the module an author imports `Region`, `MaterialSet` and
the primitives from. So a version 0 file runs unchanged once its one declaration line is edited,
and the refusal says so.

The agent that wrote the blueprint is the one who reads the errors, so every failure is one line
that starts with the file. When the blueprint's own code raised, the line is the innermost line of
the blueprint the error passed through, which is the line to fix, rather than a traceback into the
engine.
"""

from __future__ import annotations

import importlib.util
import itertools
import random
import secrets
import sys
from collections.abc import Callable, Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType, TracebackType
from typing import Final

from baumeister.block import BlockState
from baumeister.errors import BaumeisterError
from baumeister.grid import Grid
from baumeister.registry import Registry, default_registry

API_VERSION: Final = 1
VERSION_ZERO: Final = 0
SUFFIX: Final = ".py"
SEED_LIMIT: Final = 2**31
MODULE_PREFIX: Final = "_baumeister_blueprint_"

VERSION_ZERO_NOTE: Final = (
    "version 1 adds the building API: `from baumeister.api import ...` for Region, MaterialSet "
    "and the primitives. Nothing about `b` changed, so this file runs unchanged at version 1: "
    "set API_VERSION = 1"
)

_loads: Final = itertools.count()
_MISSING: Final = object()


class BlueprintInvalid(BaumeisterError):
    """The file is not a blueprint this baumeister runs (D6): no build(b), or a bad API_VERSION."""


class BlueprintFailed(BaumeisterError):
    """The blueprint's own code raised. The message is `<file>:<line>: <what went wrong>`."""


class BadCoordinate(BaumeisterError):
    """A verb was given a coordinate that is not a whole number."""


class BadState(BaumeisterError):
    """A verb was given a state that is neither a block state string nor a BlockState."""


State = str | BlockState


class BuildContext:
    """The `b` a blueprint's build(b) receives (D6). Raw verbs and the seeded generator only.

    States are validated against the registry at the verb, so a bad name fails on the line that
    wrote it, and recorded as written: completing them is the finalizer's job.
    """

    def __init__(self, grid: Grid, rng: random.Random, registry: Registry) -> None:
        self._grid = grid
        self._rng = rng
        self._registry = registry
        self._labels: list[str] = []

    @property
    def rng(self) -> random.Random:
        return self._rng

    @property
    def label(self) -> str | None:
        """The innermost registered primitive or technique running, or None for a raw write.

        A cell with no label was written straight through `set_block` or `fill` by the blueprint
        itself, and that is what lint counts as a raw placement (D3).
        """
        return self._labels[-1] if self._labels else None

    @contextmanager
    def labelled(self, name: str) -> Generator[None]:
        """The registration decorator's door. A blueprint never calls this.

        Same shape as `Grid.set_finalized`: public because one caller in another module needs it,
        documented so nobody else reaches for it. Pops in `finally`, so a primitive that raises
        does not leave its name on the writes after it.
        """
        self._labels.append(name)
        try:
            yield
        finally:
            self._labels.pop()

    def set_block(self, x: int, y: int, z: int, state: State) -> None:
        _coordinates("set_block", x=x, y=y, z=z)
        self._grid.set_block(x, y, z, self._validated(state), self.label)

    def get_block(self, x: int, y: int, z: int) -> BlockState:
        _coordinates("get_block", x=x, y=y, z=z)
        return self._grid.get_block(x, y, z)

    def fill(self, x1: int, y1: int, z1: int, x2: int, y2: int, z2: int, state: State) -> None:
        _coordinates("fill", x1=x1, y1=y1, z1=z1, x2=x2, y2=y2, z2=z2)
        self._grid.fill(x1, y1, z1, x2, y2, z2, self._validated(state), self.label)

    def _validated(self, state: object) -> BlockState:
        if isinstance(state, str):
            parsed = BlockState.parse(state)
        elif isinstance(state, BlockState):
            parsed = state
        else:
            raise BadState(
                f"a state is a block name like 'oak_stairs[facing=east]' or a BlockState, "
                f"not {state!r}"
            )
        self._registry.validate(parsed)
        return parsed


@dataclass(frozen=True)
class Blueprint:
    path: Path
    build: Callable[[BuildContext], object]


def load_blueprint(path: Path) -> Blueprint:
    """Executes the file and checks the contract: build(b) first, then API_VERSION = 1 (D6)."""
    if path.suffix != SUFFIX:
        raise BlueprintInvalid(f"{path}: a blueprint is a {SUFFIX} file, and this is not one")
    module = _executed(path)
    build = getattr(module, "build", _MISSING)
    if build is _MISSING:
        raise BlueprintInvalid(f"{path}: a blueprint defines build(b), and this file has no build")
    if not callable(build):
        raise BlueprintInvalid(
            f"{path}: build is {build!r}, not a function; a blueprint defines build(b)"
        )
    _check_api_version(path, getattr(module, "API_VERSION", _MISSING))
    return Blueprint(path=path, build=build)


def run_blueprint(blueprint: Blueprint, seed: int, registry: Registry | None = None) -> Grid:
    """A fresh grid with build(b) run over it, b.rng seeded from `seed`."""
    grid = Grid()
    context = BuildContext(grid, random.Random(seed), registry or default_registry())
    try:
        blueprint.build(context)
    except Exception as error:
        raise BlueprintFailed(_located(blueprint.path, error)) from error
    return grid


def new_seed() -> int:
    """A seed for a run that was not given one. Small enough to retype."""
    return secrets.randbelow(SEED_LIMIT)


def _executed(path: Path) -> ModuleType:
    name = f"{MODULE_PREFIX}{next(_loads)}"
    try:
        source = path.read_bytes()
    except OSError as error:
        raise BlueprintInvalid(f"{path}: the file cannot be read ({error})") from error
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None:
        raise BlueprintInvalid(f"{path}: this file cannot be loaded as a Python module")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        exec(compile(source, str(path), "exec"), module.__dict__)
    except SyntaxError as error:
        where = f"{path}:{error.lineno}" if error.lineno is not None else str(path)
        raise BlueprintFailed(_one_line(f"{where}: SyntaxError: {error.msg}")) from error
    except Exception as error:
        raise BlueprintFailed(_located(path, error)) from error
    finally:
        sys.modules.pop(name, None)
    return module


def _check_api_version(path: Path, found: object) -> None:
    if found is _MISSING:
        raise BlueprintInvalid(
            f"{path}: a blueprint sets API_VERSION = {API_VERSION}, and this file sets none"
        )
    if type(found) is not int:
        raise BlueprintInvalid(
            f"{path}: API_VERSION is {found!r}, which is not the integer {API_VERSION}"
        )
    if found == VERSION_ZERO:
        raise BlueprintInvalid(
            f"{path}: API_VERSION is {VERSION_ZERO}, but this baumeister runs API version "
            f"{API_VERSION}; {VERSION_ZERO_NOTE}"
        )
    if found != API_VERSION:
        raise BlueprintInvalid(
            f"{path}: API_VERSION is {found}, but this baumeister runs API version {API_VERSION}"
        )


def _coordinates(verb: str, **values: object) -> None:
    for argument, value in values.items():
        if type(value) is not int:
            raise BadCoordinate(
                f"{verb} takes whole-number coordinates, and {argument} is {value!r}"
            )


def _located(path: Path, error: Exception) -> str:
    message = str(error) if isinstance(error, BaumeisterError) else _described(error)
    line = _innermost_line(path, error.__traceback__)
    where = str(path) if line is None else f"{path}:{line}"
    return _one_line(f"{where}: {message}")


def _described(error: Exception) -> str:
    text = str(error)
    return f"{type(error).__name__}: {text}" if text else type(error).__name__


def _innermost_line(path: Path, trace: TracebackType | None) -> int | None:
    target = path.resolve()
    line: int | None = None
    while trace is not None:
        if Path(trace.tb_frame.f_code.co_filename).resolve() == target:
            line = trace.tb_lineno
        trace = trace.tb_next
    return line


def _one_line(message: str) -> str:
    return " ".join(message.split())
