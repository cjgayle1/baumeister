"""One test per branch of `WallBlock.connectsTo`, `makeWallState` and `shouldRaisePost`,
expectations written out by hand."""

from baumeister.block import BlockState
from baumeister.finalize import finalize
from fixtures.structures import built

WALL = "cobblestone_wall"


def wall(state: BlockState) -> dict[str, str]:
    return {key: state.get(key) or "" for key in ("north", "east", "south", "west", "up")}


def expect(up: bool, **sides: str) -> dict[str, str]:
    expected = {side: sides.get(side, "none") for side in ("north", "east", "south", "west")}
    expected["up"] = "true" if up else "false"
    return expected


def centre_of(cells: dict[tuple[int, int, int], str]) -> dict[str, str]:
    return wall(finalize(built(cells)).get_block(1, 0, 1))


def run_along_x(above: str | None = None) -> dict[tuple[int, int, int], str]:
    cells = {(0, 0, 1): WALL, (1, 0, 1): WALL, (2, 0, 1): WALL}
    if above is not None:
        cells[(1, 1, 1)] = above
    return cells


def east_of_a_wall(neighbour: str) -> dict[str, str]:
    return centre_of({(1, 0, 1): WALL, (2, 0, 1): neighbour})


def test_a_lone_wall_has_a_post_and_no_sides() -> None:
    assert centre_of({(1, 0, 1): WALL}) == expect(up=True)


def test_the_middle_of_a_straight_run_is_low_on_both_sides_without_a_post() -> None:
    assert centre_of(run_along_x()) == expect(up=False, east="low", west="low")


def test_the_end_of_a_run_keeps_a_post() -> None:
    grid = finalize(built(run_along_x()))

    assert wall(grid.get_block(0, 0, 1)) == expect(up=True, east="low")


def test_a_full_block_above_makes_both_sides_tall_and_drops_the_post() -> None:
    assert centre_of(run_along_x(above="stone")) == expect(up=False, east="tall", west="tall")


def test_a_bottom_slab_above_covers_the_sides_too() -> None:
    assert centre_of(run_along_x(above="stone_slab[type=bottom]")) == expect(
        up=False, east="tall", west="tall"
    )


def test_a_top_slab_above_covers_nothing() -> None:
    assert centre_of(run_along_x(above="stone_slab[type=top]")) == expect(
        up=False, east="low", west="low"
    )


def test_a_torch_above_raises_the_post() -> None:
    assert centre_of(run_along_x(above="torch")) == expect(up=True, east="low", west="low")


def test_a_wall_above_with_a_post_raises_the_post_below() -> None:
    assert centre_of(run_along_x(above=WALL)) == expect(up=True, east="low", west="low")


def test_a_wall_above_without_a_post_leaves_the_run_below_without_one() -> None:
    cells = run_along_x()
    cells.update({(0, 1, 1): WALL, (1, 1, 1): WALL, (2, 1, 1): WALL})

    assert centre_of(cells) == expect(up=False, east="tall", west="tall")


def test_a_post_covered_from_above_is_raised_when_the_sides_are_not_both_tall() -> None:
    cells = {(0, 0, 1): WALL, (1, 0, 1): WALL, (2, 0, 1): WALL, (1, 1, 1): "oak_fence"}

    assert centre_of(cells) == expect(up=True, east="low", west="low")


def test_an_l_corner_has_a_post() -> None:
    cells = {(1, 0, 1): WALL, (2, 0, 1): WALL, (1, 0, 2): WALL}

    assert centre_of(cells) == expect(up=True, east="low", south="low")


def test_a_t_junction_has_a_post() -> None:
    cells = run_along_x()
    cells[(1, 0, 2)] = WALL

    assert centre_of(cells) == expect(up=True, east="low", south="low", west="low")


def test_a_cross_has_no_post() -> None:
    cells = run_along_x()
    cells.update({(1, 0, 0): WALL, (1, 0, 2): WALL})

    assert centre_of(cells) == expect(up=False, north="low", east="low", south="low", west="low")


def test_a_sturdy_face_connects() -> None:
    assert east_of_a_wall("stone") == expect(up=True, east="low")


def test_a_sturdy_exception_does_not_connect() -> None:
    assert east_of_a_wall("oak_leaves[persistent=true]") == expect(up=True)


def test_a_pane_or_bars_connect() -> None:
    assert east_of_a_wall("glass_pane") == expect(up=True, east="low")
    assert east_of_a_wall("iron_bars") == expect(up=True, east="low")


def test_a_gate_facing_across_connects_and_along_does_not() -> None:
    assert east_of_a_wall("oak_fence_gate[facing=north]") == expect(up=True, east="low")
    assert east_of_a_wall("oak_fence_gate[facing=east]") == expect(up=True)


def test_a_fence_does_not_connect() -> None:
    assert east_of_a_wall("oak_fence") == expect(up=True)


def test_walls_of_different_materials_connect() -> None:
    assert east_of_a_wall("mossy_stone_brick_wall") == expect(up=True, east="low")


def test_claimed_sides_and_a_dropped_post_are_overridden() -> None:
    assert centre_of({(1, 0, 1): f"{WALL}[north=tall,up=false]"}) == expect(up=True)


def test_a_tall_column_settles() -> None:
    cells = {(x, y, 1): WALL for y in range(40) for x in range(3)}
    grid = finalize(built(cells))

    assert wall(grid.get_block(1, 0, 1)) == expect(up=False, east="tall", west="tall")
    assert wall(grid.get_block(1, 39, 1)) == expect(up=False, east="low", west="low")
    assert wall(grid.get_block(0, 20, 1)) == expect(up=True, east="tall")
