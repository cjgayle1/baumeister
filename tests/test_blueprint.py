import sys
from pathlib import Path
from textwrap import dedent

import pytest

from baumeister.block import BlockState
from baumeister.blueprint import (
    API_VERSION,
    BlueprintFailed,
    BlueprintInvalid,
    load_blueprint,
    new_seed,
    run_blueprint,
)
from baumeister.events import read_events, write_events
from baumeister.grid import AIR, Grid

HEADER = "        API_VERSION = 1\n"


def blueprint(tmp_path: Path, body: str, name: str = "bp.py") -> Path:
    path = tmp_path / name
    path.write_text(dedent(body), encoding="utf-8")
    return path


def built(tmp_path: Path, body: str, seed: int = 0) -> Grid:
    return run_blueprint(load_blueprint(blueprint(tmp_path, body)), seed)


def one_line(message: str) -> bool:
    return "\n" not in message and message == message.strip()


def test_the_api_version_is_one() -> None:
    assert API_VERSION == 1


def test_a_blueprint_writes_cells_and_one_event_per_write_in_order(tmp_path: Path) -> None:
    grid = built(
        tmp_path,
        HEADER
        + """
        def build(b):
            b.set_block(0, 0, 0, "stone")
            b.set_block(1, 0, 0, "oak_planks")
            b.set_block(0, 0, 0, "dirt")
        """,
    )

    assert grid.get_block(0, 0, 0) == BlockState("dirt")
    assert grid.get_block(1, 0, 0) == BlockState("oak_planks")
    assert [(event.x, str(event.state)) for event in grid.events] == [
        (0, "minecraft:stone"),
        (1, "minecraft:oak_planks"),
        (0, "minecraft:dirt"),
    ]


def test_a_state_may_be_short_namespaced_or_a_value(tmp_path: Path) -> None:
    grid = built(
        tmp_path,
        HEADER
        + """
        from baumeister.block import BlockState

        def build(b):
            b.set_block(0, 0, 0, "oak_planks")
            b.set_block(1, 0, 0, "minecraft:oak_planks")
            b.set_block(2, 0, 0, BlockState("oak_planks"))
        """,
    )

    assert {event.state for event in grid.events} == {BlockState("oak_planks")}


def test_get_block_returns_what_was_written_and_air_for_an_empty_cell(tmp_path: Path) -> None:
    grid = built(
        tmp_path,
        HEADER
        + """
        seen = []

        def build(b):
            b.set_block(0, 0, 0, "oak_stairs[facing=east]")
            seen.append(b.get_block(0, 0, 0))
            seen.append(b.get_block(5, 5, 5))
            if seen != [b.get_block(0, 0, 0), b.get_block(9, 9, 9)]:
                raise AssertionError(seen)
            b.set_block(1, 0, 0, str(seen[0]))
            b.set_block(2, 0, 0, str(seen[1]))
        """,
    )

    assert grid.get_block(1, 0, 0) == BlockState.parse("oak_stairs[facing=east]")
    assert grid.events[2].state == AIR


def test_fill_covers_the_inclusive_box(tmp_path: Path) -> None:
    grid = built(
        tmp_path,
        HEADER
        + """
        def build(b):
            b.fill(2, 1, 1, 0, 0, 0, "stone")
        """,
    )

    assert len(grid) == 12
    assert len(grid.events) == 12


def test_a_state_is_recorded_as_written_not_completed(tmp_path: Path) -> None:
    grid = built(
        tmp_path,
        HEADER
        + """
        def build(b):
            b.set_block(0, 0, 0, "oak_stairs[facing=north]")
            b.fill(1, 0, 0, 1, 0, 0, "oak_fence")
        """,
    )

    assert grid.events[0].state == BlockState("oak_stairs", (("facing", "north"),))
    assert grid.events[1].state == BlockState("oak_fence")


def test_the_same_seed_gives_the_same_rng_sequence(tmp_path: Path) -> None:
    body = (
        HEADER
        + """
        def build(b):
            for x in range(20):
                b.set_block(x, 0, 0, b.rng.choice(["stone", "dirt", "cobblestone"]))
        """
    )
    path = blueprint(tmp_path, body)

    first = run_blueprint(load_blueprint(path), 42)
    second = run_blueprint(load_blueprint(path), 42)
    other = run_blueprint(load_blueprint(path), 43)

    assert first.events == second.events
    assert dict(first.blocks()) == dict(second.blocks())
    assert first.events != other.events


def test_new_seed_is_a_non_negative_integer_below_two_to_the_31() -> None:
    seeds = {new_seed() for _ in range(8)}

    assert all(type(seed) is int and 0 <= seed < 2**31 for seed in seeds)
    assert len(seeds) > 1


@pytest.mark.parametrize(
    ("body", "wanted"),
    [
        ("API_VERSION = 1\n", "no build"),
        ("API_VERSION = 1\nbuild = 3\n", "not a function"),
        ("def build(b):\n    pass\n", "API_VERSION"),
        ("API_VERSION = 0\ndef build(b):\n    pass\n", "API version 1"),
        ("API_VERSION = 2\ndef build(b):\n    pass\n", "API version 1"),
        ("API_VERSION = '0'\ndef build(b):\n    pass\n", "not the integer 1"),
        ("API_VERSION = True\ndef build(b):\n    pass\n", "not the integer 1"),
        ("API_VERSION = 0.0\ndef build(b):\n    pass\n", "not the integer 1"),
    ],
)
def test_a_file_that_is_not_a_blueprint_is_refused_naming_the_file(
    tmp_path: Path, body: str, wanted: str
) -> None:
    path = blueprint(tmp_path, body)

    with pytest.raises(BlueprintInvalid) as caught:
        load_blueprint(path)

    message = str(caught.value)
    assert one_line(message)
    assert message.startswith(str(path))
    assert wanted in message


def test_a_version_zero_blueprint_is_told_the_one_line_to_edit(tmp_path: Path) -> None:
    path = blueprint(tmp_path, "API_VERSION = 0\ndef build(b):\n    pass\n")

    with pytest.raises(BlueprintInvalid) as caught:
        load_blueprint(path)

    message = str(caught.value)
    assert one_line(message)
    assert message.startswith(str(path))
    assert "API version 1" in message
    assert "baumeister.api" in message
    assert "runs unchanged" in message
    assert "set API_VERSION = 1" in message


def test_a_file_that_is_not_python_is_refused(tmp_path: Path) -> None:
    path = blueprint(tmp_path, "API_VERSION = 1\ndef build(b):\n    pass\n", name="bp.txt")

    with pytest.raises(BlueprintInvalid) as caught:
        load_blueprint(path)

    assert one_line(str(caught.value))
    assert str(caught.value).startswith(str(path))


def test_a_refused_blueprint_builds_nothing(tmp_path: Path) -> None:
    marker = tmp_path / "ran"
    path = blueprint(
        tmp_path,
        f"""
        API_VERSION = 0

        def build(b):
            open({str(marker)!r}, "w").close()
        """,
    )

    with pytest.raises(BlueprintInvalid):
        load_blueprint(path)

    assert not marker.exists()


def failure(tmp_path: Path, body: str) -> tuple[Path, str]:
    path = blueprint(tmp_path, body)
    with pytest.raises(BlueprintFailed) as caught:
        run_blueprint(load_blueprint(path), 0)
    message = str(caught.value)
    assert one_line(message)
    return path, message


def test_an_error_inside_build_names_the_file_and_line(tmp_path: Path) -> None:
    path, message = failure(
        tmp_path,
        """\
        API_VERSION = 1

        def build(b):
            b.set_block(0, 0, 0, "stone")
            return 1 / 0
        """,
    )

    assert message.startswith(f"{path}:5: ZeroDivisionError")


def test_an_error_in_a_helper_names_the_helpers_line(tmp_path: Path) -> None:
    path, message = failure(
        tmp_path,
        """\
        API_VERSION = 1

        def helper():
            raise ValueError("the roof is too steep")

        def build(b):
            helper()
        """,
    )

    assert message == f"{path}:4: ValueError: the roof is too steep"


def test_an_unknown_block_carries_the_registry_suggestion(tmp_path: Path) -> None:
    path, message = failure(
        tmp_path,
        """\
        API_VERSION = 1

        def build(b):
            b.set_block(0, 0, 0, "oak_plank")
        """,
    )

    assert message.startswith(f"{path}:4: ")
    assert "did you mean" in message
    assert "minecraft:oak_planks" in message


def test_a_bad_property_value_names_the_line(tmp_path: Path) -> None:
    path, message = failure(
        tmp_path,
        """\
        API_VERSION = 1

        def build(b):
            b.fill(0, 0, 0, 1, 1, 1, "stone")
            b.set_block(0, 0, 0, "oak_stairs[facing=up]")
        """,
    )

    assert message.startswith(f"{path}:5: ")
    assert "facing=up" in message


@pytest.mark.parametrize("coordinates", ["0.5, 0, 0", "0, True, 0", "0, 0, '1'"])
def test_a_coordinate_that_is_not_a_whole_number_is_refused(
    tmp_path: Path, coordinates: str
) -> None:
    path, message = failure(
        tmp_path,
        f"""\
        API_VERSION = 1

        def build(b):
            b.set_block({coordinates}, "stone")
        """,
    )

    assert message.startswith(f"{path}:4: ")
    assert "set_block" in message


def test_a_fill_coordinate_that_is_not_a_whole_number_is_refused(tmp_path: Path) -> None:
    path, message = failure(
        tmp_path,
        """\
        API_VERSION = 1

        def build(b):
            b.fill(0, 0, 0, 2.0, 1, 1, "stone")
        """,
    )

    assert message.startswith(f"{path}:4: ")
    assert "fill" in message
    assert "x2" in message


def test_a_state_of_the_wrong_kind_is_refused(tmp_path: Path) -> None:
    path, message = failure(
        tmp_path,
        """\
        API_VERSION = 1

        def build(b):
            b.set_block(0, 0, 0, 7)
        """,
    )

    assert message.startswith(f"{path}:4: ")


def test_a_syntax_error_names_its_line(tmp_path: Path) -> None:
    path = blueprint(tmp_path, "API_VERSION = 1\n\ndef build(b):\n    b.set_block(0, 0, 0\n")

    with pytest.raises(BlueprintFailed) as caught:
        load_blueprint(path)

    assert one_line(str(caught.value))
    assert str(caught.value).startswith(f"{path}:4: SyntaxError")


def test_an_error_at_module_top_level_names_its_line(tmp_path: Path) -> None:
    path = blueprint(tmp_path, "API_VERSION = 1\nimport no_such_module_here\n")

    with pytest.raises(BlueprintFailed) as caught:
        load_blueprint(path)

    assert one_line(str(caught.value))
    assert str(caught.value).startswith(f"{path}:2: ModuleNotFoundError")


def test_a_multi_line_message_is_collapsed(tmp_path: Path) -> None:
    path, message = failure(
        tmp_path,
        """\
        API_VERSION = 1

        def build(b):
            raise RuntimeError("first\\nsecond")
        """,
    )

    assert message == f"{path}:4: RuntimeError: first second"


def test_loading_leaves_sys_modules_as_it_found_it(tmp_path: Path) -> None:
    before = set(sys.modules)
    path = blueprint(tmp_path, "API_VERSION = 1\ndef build(b):\n    pass\n")

    load_blueprint(path)

    assert set(sys.modules) - before == set()


def test_two_loads_of_one_file_do_not_share_module_state(tmp_path: Path) -> None:
    path = blueprint(
        tmp_path,
        HEADER
        + """
        writes = []

        def build(b):
            writes.append(1)
            b.set_block(len(writes), 0, 0, "stone")
        """,
    )

    first = run_blueprint(load_blueprint(path), 0)
    second = run_blueprint(load_blueprint(path), 0)

    assert first.events == second.events


def test_a_blueprint_may_define_a_dataclass(tmp_path: Path) -> None:
    grid = built(
        tmp_path,
        HEADER
        + """
        from dataclasses import dataclass

        @dataclass(frozen=True)
        class Room:
            width: int
            depth: int

        def build(b):
            room = Room(width=3, depth=2)
            b.fill(0, 0, 0, room.width - 1, 0, room.depth - 1, "stone")
        """,
    )

    assert len(grid) == 6


def test_a_raw_write_carries_no_label(tmp_path: Path) -> None:
    grid = built(
        tmp_path,
        HEADER
        + """
        def build(b):
            b.set_block(0, 0, 0, "stone")
            b.fill(1, 0, 0, 2, 0, 0, "stone")
        """,
    )

    assert [event.label for event in grid.events] == [None, None, None]


def test_labelled_names_every_write_beneath_it_and_pops_on_the_way_out(tmp_path: Path) -> None:
    grid = built(
        tmp_path,
        HEADER
        + """
        def build(b):
            with b.labelled("walls"):
                b.fill(0, 0, 0, 1, 0, 0, "stone")
            b.set_block(2, 0, 0, "stone")
        """,
    )

    assert [event.label for event in grid.events] == ["walls", "walls", None]


def test_labelled_leaves_the_innermost_name_on_a_nested_write(tmp_path: Path) -> None:
    grid = built(
        tmp_path,
        HEADER
        + """
        def build(b):
            with b.labelled("gable_roof"):
                b.set_block(0, 0, 0, "stone")
                with b.labelled("stair_run"):
                    b.set_block(1, 0, 0, "stone")
                b.set_block(2, 0, 0, "stone")
        """,
    )

    assert [event.label for event in grid.events] == ["gable_roof", "stair_run", "gable_roof"]


def test_labelled_pops_when_the_body_raises(tmp_path: Path) -> None:
    grid = built(
        tmp_path,
        HEADER
        + """
        def build(b):
            try:
                with b.labelled("roof"):
                    b.set_block(0, 0, 0, "stone")
                    raise ValueError("the roof is too steep")
            except ValueError:
                pass
            b.set_block(1, 0, 0, "stone")
        """,
    )

    assert [event.label for event in grid.events] == ["roof", None]


def test_a_labelled_write_round_trips_through_the_events_file(tmp_path: Path) -> None:
    grid = built(
        tmp_path,
        HEADER
        + """
        def build(b):
            with b.labelled("walls"):
                b.set_block(0, 0, 0, "stone")
            b.set_block(1, 0, 0, "stone")
        """,
    )
    path = tmp_path / "events.jsonl"
    write_events(path, grid.events)

    assert read_events(path) == grid.events
