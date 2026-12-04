"""The hand-set numbers lint judges by, and what would settle them properly.

Some of the nine checks need a number nobody has measured yet. D17 rules that they are hand-set
for P3 and marked as such, which is `ROOM_MIN_CELLS`'s shape (`rooms/derive.py:39`) and the shape
followed here: a `Final` with a docstring that says what the number means, what it does to the P2
gate house, and that P6's corpus tables are what replaces it.
"""

from typing import Final

FLAT_WALL_RUN: Final = 8
"""The longest exterior run at one depth that is not yet a flat wall (D17, DP32).

Hand-set as the first threshold and marked as such: the corpus tables that would settle it are
P6. At 8 the P2 gate house's long blank elevations are findings and its porch bays and gable ends
are not. Counted along one course of one side, so a run of 9 cells at the same depth is flat and
a run of 8 is not.
"""

CLIMBER_NAMES: Final = frozenset({"ladder"})
"""What climbs between storeys besides ShapeFamily.STAIRS. Bare names, hand-set for P3.

`ladder` has no ShapeFamily of its own (`api/interior.py:96` classifies it by the same hand-set
name table), so there is nothing structural to read and a name table is the honest answer.
"""

SKIN_SHARE: Final = 0.5
"""How much of a flat-wall run has to be stairs and slabs before it is called a roof face.

A majority, the same "most of it" `rooms/derive.py` uses for its share tests, and not every cell:
a weathered roof is a skin with moss lumps set into it, and the gate cottage's own eave course is
twelve stairs and three moss blocks. Under an every-cell rule that course reads as fill, which is
the one answer least useful to the author looking at it.
"""
