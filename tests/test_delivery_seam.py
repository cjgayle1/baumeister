"""The schematic writer is reachable only through `baumeister.delivery` (ADR-003, D4).

A static walk over the engine's source. Tests and fixtures may still reach the writer directly.
"""

import ast
from pathlib import Path
from typing import Final

import pytest

SRC: Final = Path(__file__).resolve().parents[1] / "src" / "baumeister"
PACKAGE: Final = "baumeister.schematic"
WRITER_MODULE: Final = "baumeister.schematic.writer"
WRITER_NAMES: Final = frozenset({"write_schematic", "schematic_bytes"})
DELIVERY: Final = SRC / "delivery.py"


def module_name(path: Path) -> str:
    parts = path.relative_to(SRC.parent).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def is_package(path: Path) -> bool:
    return path.name == "__init__.py"


def resolve(node: ast.ImportFrom, module: str, package: bool) -> str:
    if node.level == 0:
        return node.module or ""
    parts = module.split(".")
    if not package:
        parts = parts[:-1]
    parts = parts[: len(parts) - (node.level - 1)]
    return ".".join([*parts, node.module] if node.module else parts)


def names_writer(dotted: str) -> bool:
    return dotted == WRITER_MODULE or dotted.startswith(WRITER_MODULE + ".")


def writer_reaches(source: str, module: str, *, package: bool = False) -> list[int]:
    """Line numbers where `source`, the text of dotted `module`, reaches the schematic writer."""
    lines: set[int] = set()
    for node in ast.walk(ast.parse(source)):
        match node:
            case ast.Import(names=aliases):
                if any(names_writer(alias.name) for alias in aliases):
                    lines.add(node.lineno)
            case ast.ImportFrom(names=aliases):
                base = resolve(node, module, package)
                imported = {alias.name for alias in aliases}
                if names_writer(base) or (
                    base == PACKAGE and imported & (WRITER_NAMES | {"writer", "*"})
                ):
                    lines.add(node.lineno)
            case ast.Attribute(attr=attr) if attr in WRITER_NAMES:
                lines.add(node.lineno)
            case ast.Constant(value=value) if value == WRITER_MODULE:
                lines.add(node.lineno)
            case _:
                pass
    return sorted(lines)


def exempt(path: Path) -> bool:
    """delivery.py and every module inside the schematic package."""
    return path == DELIVERY or SRC / "schematic" in path.parents


def engine_modules() -> list[Path]:
    return sorted(SRC.rglob("*.py"))


FORBIDDEN: Final = {
    "import": "import baumeister.schematic.writer",
    "import as": "import baumeister.schematic.writer as w",
    "from writer": "from baumeister.schematic.writer import write_schematic",
    "from package import writer": "from baumeister.schematic import writer",
    "re-exported write_schematic": "from baumeister.schematic import write_schematic",
    "re-exported schematic_bytes": "from baumeister.schematic import SUFFIX, schematic_bytes",
    "star": "from baumeister.schematic import *",
    "relative from writer": "from ..schematic.writer import write_schematic",
    "relative package writer": "from ..schematic import writer",
    "relative re-export": "from ..schematic import schematic_bytes",
    "attribute": "import baumeister.schematic as s\ns.write_schematic(p, g)",
    "string": 'import importlib\nimportlib.import_module("baumeister.schematic.writer")',
}

ALLOWED: Final = {
    "reader through package": "from baumeister.schematic import read_schematic, Schematic",
    "frame and suffix": "from baumeister.schematic import relative_cells, SUFFIX",
    "build": "from baumeister.build import Build",
    "reader module": "import baumeister.schematic.reader",
    "relative reader": "from ..schematic import read_schematic",
    "unrelated writer": "from baumeister.run import write_run",
}


@pytest.mark.parametrize("snippet", FORBIDDEN.values(), ids=FORBIDDEN.keys())
def test_each_route_to_the_writer_is_caught(snippet: str) -> None:
    assert writer_reaches(snippet, "baumeister.finalize.stairs") != []


@pytest.mark.parametrize("snippet", ALLOWED.values(), ids=ALLOWED.keys())
def test_what_does_not_write_a_schematic_is_not_caught(snippet: str) -> None:
    assert writer_reaches(snippet, "baumeister.finalize.stairs") == []


def test_relative_imports_resolve_from_a_package_init() -> None:
    assert writer_reaches("from .schematic import writer", "baumeister", package=True) != []
    assert writer_reaches("from .schematic import writer", "baumeister.run") != []
    assert writer_reaches("from .schematic import writer", "baumeister.finalize.stairs") == []


def test_the_checker_sees_the_real_route_in_delivery() -> None:
    assert writer_reaches(DELIVERY.read_text(), module_name(DELIVERY)) != []


def test_the_walk_covers_the_engine() -> None:
    walked = {path.relative_to(SRC).as_posix() for path in engine_modules() if not exempt(path)}

    assert {"build.py", "grid.py", "run.py"} <= walked
    assert "delivery.py" not in walked
    assert "schematic/writer.py" not in walked
    assert DELIVERY in engine_modules()


def test_the_writer_is_reachable_only_through_delivery() -> None:
    hits = [
        f"{path.relative_to(SRC.parent.parent)}:{line}"
        for path in engine_modules()
        if not exempt(path)
        for line in writer_reaches(path.read_text(), module_name(path), package=is_package(path))
    ]

    assert hits == [], (
        "the schematic writer is reachable only through baumeister.delivery (ADR-003, D4); "
        "found: " + ", ".join(hits)
    )
