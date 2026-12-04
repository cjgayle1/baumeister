"""The named moves a builder makes, one step above the primitives: each takes `b` first and a
region, and dresses it.

Three rules hold across the package, and each of the techniques' tests states them again.

A technique composes the primitives that already exist and writes through the one that names
the cell: `window` for glazing, `beam` for a lintel, `pillar` for a jamb, `place` for a shutter,
`walls` for a ring. The cell then carries that primitive's name, which is what actually wrote it.
Where no primitive names what a technique writes, a quoin or a relief band, it writes through the
raw verbs under its own name, because the decorator has already pushed it. Either way every cell
is labelled and nothing in this package is a raw placement.

One direction parameter, `outward`, orients anything that sits in a wall. The wall's run follows
from it, a face looking north or south runs along x and one looking east or west along z, and the
region has to be one cell thick on that axis. `Face` in `openings.py` is that arithmetic, stated
once and shared, and it is what the early cottage's author wrote a helper for.

A technique that dresses a region reaches around it by design: a frame one cell each side, one
course above and below and one cell outward; a plinth in courses outside the walls; a relief
standing proud of the face. Each docstring says how far, and each call returns the box it may
have written, so a chained call knows the reach.

Nothing is exported from here. `baumeister.api` imports each technique from its module, as it
does the primitives, and the reference groups them by that module.
"""
