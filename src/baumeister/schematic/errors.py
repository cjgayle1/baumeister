from baumeister.errors import BaumeisterError


class SchematicError(BaumeisterError):
    """Something is wrong with a schematic file or with what was asked of one."""


class EmptySchematic(SchematicError):
    """A grid with nothing placed in it cannot be written: there is no region to describe."""


class SchematicTooLarge(SchematicError):
    """A dimension past 65535, or a volume past the ceiling the writer will build."""


class MalformedSchematic(SchematicError):
    """A file is not a Sponge v3 schematic this reader can read."""
