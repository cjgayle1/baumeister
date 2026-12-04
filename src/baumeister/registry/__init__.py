"""What the game says a block is, for the one pinned drop (ADR-023).

This is the import surface. Nothing outside the package reaches into `families`, `table` or
`errors`.
"""

from baumeister.registry.errors import (
    BadPropertyValue,
    RegistryError,
    RegistryTableInvalid,
    UnknownBlock,
    UnknownProperty,
)
from baumeister.registry.families import (
    FINALIZER_OWNED,
    ShapeFamily,
    family_of,
    owned_properties,
)
from baumeister.registry.table import (
    TABLE_SCHEMA,
    BlockEntry,
    Registry,
    default_registry,
    load_registry,
)

__all__ = [
    "FINALIZER_OWNED",
    "TABLE_SCHEMA",
    "BadPropertyValue",
    "BlockEntry",
    "Registry",
    "RegistryError",
    "RegistryTableInvalid",
    "ShapeFamily",
    "UnknownBlock",
    "UnknownProperty",
    "default_registry",
    "family_of",
    "load_registry",
    "owned_properties",
]
