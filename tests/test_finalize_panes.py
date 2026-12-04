"""One test per branch of `IronBarsBlock.attachsTo`, expectations written out by hand."""

from baumeister.block import BlockState
from baumeister.finalize import finalize
from fixtures.structures import built

PANE = "glass_pane"


def sides(state: BlockState) -> dict[str, str]:
    return {side: state.get(side) or "" for side in ("north", "east", "south", "west")}


def only(*connected: str) -> dict[str, str]:
    return {
        side: "true" if side in connected else "false"
        for side in ("north", "east", "south", "west")
    }


def east_of(pane: str, neighbour: str) -> dict[str, str]:
    return sides(finalize(built({(0, 0, 0): pane, (1, 0, 0): neighbour})).get_block(0, 0, 0))


def test_a_lone_pane_connects_nowhere() -> None:
    assert sides(finalize(built({(0, 0, 0): PANE})).get_block(0, 0, 0)) == only()


def test_panes_connect_to_each_other() -> None:
    assert east_of(PANE, PANE) == only("east")


def test_any_bars_connect_to_any_pane() -> None:
    assert east_of("iron_bars", PANE) == only("east")
    assert east_of("red_stained_glass_pane", "waxed_copper_bars") == only("east")
    assert east_of("waxed_copper_bars", "iron_bars") == only("east")


def test_a_sturdy_face_connects() -> None:
    assert east_of(PANE, "stone") == only("east")


def test_a_wall_connects() -> None:
    assert east_of(PANE, "cobblestone_wall") == only("east")


def test_a_sturdy_exception_does_not_connect() -> None:
    assert east_of(PANE, "oak_leaves[persistent=true]") == only()
    assert east_of("iron_bars", "jack_o_lantern") == only()


def test_a_fence_and_a_gate_do_not_connect() -> None:
    assert east_of(PANE, "oak_fence") == only()
    assert east_of(PANE, "oak_fence_gate[facing=north]") == only()


def test_a_face_that_is_not_sturdy_does_not_connect() -> None:
    assert east_of(PANE, "oak_slab[type=bottom]") == only()


def test_a_cross_connects_on_every_side() -> None:
    grid = finalize(
        built({(1, 0, 1): PANE, (1, 0, 0): PANE, (2, 0, 1): PANE, (1, 0, 2): PANE, (0, 0, 1): PANE})
    )

    assert sides(grid.get_block(1, 0, 1)) == only("north", "east", "south", "west")


def test_a_claimed_side_with_nothing_there_is_overridden() -> None:
    assert sides(finalize(built({(0, 0, 0): f"{PANE}[east=true]"})).get_block(0, 0, 0)) == only()
