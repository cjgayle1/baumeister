"""The P2 gate house with the five D4 defects planted (step 9): the twin the owner hunts in.

Whoever hunts does not read this file, `gate_p2_house.py`, or `gate_p2.py`. The defects are named
in the house module and nowhere else. The construction is loaded by path, exactly as the clean
twin loads it, so the only difference between the twins is the set this file passes.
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
    house, defects = _house()
    house(b, defects)
