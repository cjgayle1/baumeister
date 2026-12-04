"""One test per branch of `FenceBlock.connectsTo`, expectations written out by hand."""

from baumeister.block import BlockState
from baumeister.finalize import finalize
from fixtures.structures import built, fence_pair, fence_pair_claiming_a_side, fence_pair_finalized

FENCE = "oak_fence"


def sides(state: BlockState) -> dict[str, str]:
    return {side: state.get(side) or "" for side in ("north", "east", "south", "west")}


def only(*connected: str) -> dict[str, str]:
    return {
        side: "true" if side in connected else "false"
        for side in ("north", "east", "south", "west")
    }


def east_of_a_fence(neighbour: str) -> dict[str, str]:
    grid = finalize(built({(0, 0, 0): FENCE, (1, 0, 0): neighbour}))
    return sides(grid.get_block(0, 0, 0))


def test_a_lone_fence_connects_nowhere() -> None:
    assert sides(finalize(built({(0, 0, 0): FENCE})).get_block(0, 0, 0)) == only()


def test_a_sturdy_face_connects() -> None:
    assert east_of_a_fence("stone") == only("east")


def test_glass_and_shroomlight_are_sturdy_and_not_exceptions() -> None:
    assert east_of_a_fence("glass") == only("east")
    assert east_of_a_fence("shroomlight") == only("east")


def test_a_sturdy_exception_does_not_connect() -> None:
    assert east_of_a_fence("oak_leaves[persistent=true]") == only()
    assert east_of_a_fence("carved_pumpkin") == only()
    assert east_of_a_fence("barrier") == only()
    assert east_of_a_fence("melon") == only()
    assert east_of_a_fence("white_shulker_box") == only()


def test_a_face_that_is_not_sturdy_does_not_connect() -> None:
    assert east_of_a_fence("oak_slab[type=bottom]") == only()


def test_a_stair_connects_by_its_back_and_not_by_its_front() -> None:
    assert east_of_a_fence("oak_stairs[facing=west]") == only("east")
    assert east_of_a_fence("oak_stairs[facing=east]") == only()


def test_wooden_fences_connect_to_each_other_across_woods() -> None:
    assert east_of_a_fence("spruce_fence") == only("east")


def test_a_wooden_fence_and_a_nether_brick_fence_do_not_connect_either_way() -> None:
    grid = finalize(built({(0, 0, 0): FENCE, (1, 0, 0): "nether_brick_fence"}))

    assert sides(grid.get_block(0, 0, 0)) == only()
    assert sides(grid.get_block(1, 0, 0)) == only()


def test_nether_brick_fences_connect_to_each_other() -> None:
    grid = finalize(built({(0, 0, 0): "nether_brick_fence", (1, 0, 0): "nether_brick_fence"}))

    assert sides(grid.get_block(0, 0, 0)) == only("east")


def test_a_gate_facing_across_the_connection_connects() -> None:
    assert east_of_a_fence("oak_fence_gate[facing=north]") == only("east")
    assert east_of_a_fence("oak_fence_gate[facing=south]") == only("east")


def test_a_gate_facing_along_the_connection_does_not() -> None:
    assert east_of_a_fence("oak_fence_gate[facing=east]") == only()
    assert east_of_a_fence("oak_fence_gate[facing=west]") == only()


def test_a_cross_connects_on_every_side() -> None:
    grid = finalize(
        built(
            {
                (1, 0, 1): FENCE,
                (1, 0, 0): FENCE,
                (2, 0, 1): FENCE,
                (1, 0, 2): FENCE,
                (0, 0, 1): FENCE,
            }
        )
    )

    assert sides(grid.get_block(1, 0, 1)) == only("north", "east", "south", "west")
    assert sides(grid.get_block(1, 0, 0)) == only("south")


def test_a_claimed_side_with_nothing_there_is_overridden() -> None:
    grid = finalize(built({(0, 0, 0): f"{FENCE}[north=true,south=true]"}))

    assert sides(grid.get_block(0, 0, 0)) == only()


def test_a_fence_above_or_below_does_not_connect() -> None:
    grid = finalize(built({(0, 0, 0): FENCE, (0, 1, 0): FENCE}))

    assert sides(grid.get_block(0, 0, 0)) == only()


def test_the_fence_pairs_finalize_to_the_hand_written_expectation() -> None:
    expected = dict(fence_pair_finalized().blocks())

    assert dict(finalize(fence_pair()).blocks()) == expected
    assert dict(finalize(fence_pair_claiming_a_side()).blocks()) == expected
