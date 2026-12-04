"""The early cottage, linted: the first test over a fixture a sealed author wrote.

`fixtures/cottage_early.py` is the shape the gate cottage will be modelled on, and it is where
the sealed-rooms check was caught calling a loft a sealed room. Nothing here names a cell.
`tests/test_lint_twins.py`'s rule applies for the same reason it applies there: the loft is
derived, so a test that hard-coded its coordinates would rot the first time the fixture moved a
wall, and it would stop measuring the thing this file exists to measure.

The room and storey totals are asserted beside the check. Without them a build whose loft had
stopped being a room at all would read as a pass, which is the one way this test could go green
for the wrong reason.
"""

from collections.abc import Callable

from baumeister.grid import Grid
from baumeister.lint import CheckName, lint_build
from baumeister.rooms import derive_rooms

GridFactory = Callable[[str], Grid]

COTTAGE = "cottage_early"


def test_the_loft_is_not_a_sealed_room(fixture_grid: GridFactory) -> None:
    """Reached by an open stairwell and with no door on its boundary, which is not sealed."""
    check = lint_build(fixture_grid(COTTAGE)).check(CheckName.SEALED_ROOMS)

    assert check.count == 0
    assert check.first == ()


def test_the_cottage_still_has_a_loft_to_judge(fixture_grid: GridFactory) -> None:
    rooms = derive_rooms(fixture_grid(COTTAGE))

    assert len(rooms.storeys) == 2
    assert len(rooms.rooms) == 3


def test_the_loft_has_no_door_on_its_boundary(fixture_grid: GridFactory) -> None:
    """The clean count is the fix and not the fixture losing the case: the upper storey's room
    still has nothing a door check would find."""
    rooms = derive_rooms(fixture_grid(COTTAGE))

    assert [room.doors for room in rooms.storeys[-1].rooms] == [frozenset()]
