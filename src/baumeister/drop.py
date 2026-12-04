"""The one pinned game drop.

Moving Baumeister to a new drop is an edit to this file plus the regenerated registry table,
and nothing else (ADR-015, ADR-023).

The counts are the files the drop's client jar holds under each asset tree, read off
sha1 2dc72797acbc1b63fc16a11c4ac393605f453754. They count files and not zip members, and the
102 `.png.mcmeta` animation sidecars are extracted but not counted as textures. The colormap
tree under `assets/minecraft/textures/colormap/` is counted like the rest: the tints the
renderer samples for grass and leaves. The entity tree under
`assets/minecraft/textures/entity/` is nested, so its count is a recursive walk over the
subdirectories, and its own 16 `.mcmeta` sidecars are extracted and not counted either. The
counts exist so a stale pin shows up as a failing assets-lane test rather than as silent drift.
"""

from typing import Final

DROP: Final = "26.2"
DATA_VERSION: Final = 4903

EXPECTED_BLOCKSTATES: Final = 1198
EXPECTED_BLOCK_MODELS: Final = 2657
EXPECTED_BLOCK_TEXTURES: Final = 1269
EXPECTED_COLORMAPS: Final = 3
EXPECTED_ENTITY_TEXTURES: Final = 725
