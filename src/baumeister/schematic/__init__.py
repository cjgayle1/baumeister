"""Sponge Schematic v3, written and read (ADR-012).

The one format Baumeister owns end to end, because WorldEdit owns the other end of it. This is
the import surface. Nothing outside the package reaches into `spec`, `nbt`, `writer` or `reader`.
"""

from baumeister.schematic.errors import (
    EmptySchematic,
    MalformedSchematic,
    SchematicError,
    SchematicTooLarge,
)
from baumeister.schematic.reader import Schematic, parse_schematic, read_schematic
from baumeister.schematic.spec import MAX_DIMENSION, MAX_VOLUME, SCHEMATIC_VERSION, Size
from baumeister.schematic.writer import (
    SUFFIX,
    relative_cells,
    schematic_bytes,
    write_schematic,
)

__all__ = [
    "MAX_DIMENSION",
    "MAX_VOLUME",
    "SCHEMATIC_VERSION",
    "SUFFIX",
    "EmptySchematic",
    "MalformedSchematic",
    "Schematic",
    "SchematicError",
    "SchematicTooLarge",
    "Size",
    "parse_schematic",
    "read_schematic",
    "relative_cells",
    "schematic_bytes",
    "write_schematic",
]
