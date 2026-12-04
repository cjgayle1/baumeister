"""The P2 gate house, clean (step 9, D4): the twin the owner judges for nothing reading as a defect.

The construction is in `gate_p2_house.py`, loaded here by path because the `fixtures` package is
not importable from the installed console script. This file is the blueprint contract and nothing
else: `API_VERSION`, `build(b)`, and a call to the house with no defects.
"""

import importlib.util
from collections.abc import Callable
from pathlib import Path
from typing import Final, cast

from baumeister.blueprint import BuildContext

API_VERSION = 1

HOUSE_MODULE: Final = "gate_p2_house.py"
House = Callable[[BuildContext, frozenset[str]], None]


def _house() -> tuple[House, frozenset[str]]:
    path = Path(__file__).with_name(HOUSE_MODULE)
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"{path}: cannot be loaded as a module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return cast(House, module.house), cast(frozenset[str], module.DEFECTS)


def build(b: BuildContext) -> None:
    house, _ = _house()
    house(b, frozenset())
