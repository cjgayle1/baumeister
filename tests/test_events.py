import json
from pathlib import Path

import pytest

from baumeister.block import BlockState
from baumeister.events import EVENT_KEYS, MalformedEvent, PlacementEvent, read_events, write_events

FENCE = "oak_fence[east=false,north=false,south=false,waterlogged=false,west=false]"
STONE = BlockState("stone")


def event(
    x: int = 0,
    y: int = 64,
    z: int = 0,
    state: BlockState = STONE,
    label: str | None = None,
) -> PlacementEvent:
    return PlacementEvent(x=x, y=y, z=z, state=state, label=label)


def write_lines(path: Path, lines: list[str]) -> Path:
    path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
    return path


def test_as_dict_keeps_the_declared_key_order() -> None:
    payload = event(label="floor").as_dict()

    assert tuple(payload) == EVENT_KEYS


def test_a_label_of_none_is_absent_rather_than_null() -> None:
    payload = event().as_dict()

    assert "label" not in payload
    assert tuple(payload) == EVENT_KEYS[:-1]


def test_the_state_is_written_as_the_one_formatter_produces_it() -> None:
    payload = event(state=BlockState.parse(FENCE)).as_dict()

    assert payload["state"] == f"minecraft:{FENCE}"


@pytest.mark.parametrize("text", ["stone", FENCE, "oak_stairs[facing=east,half=top]"])
def test_write_then_read_returns_the_same_events(tmp_path: Path, text: str) -> None:
    events = (
        event(state=BlockState.parse(text)),
        event(x=1, state=BlockState.parse(text), label="wall"),
    )

    written = write_events(tmp_path / "events.jsonl", events)

    assert written == 2
    assert read_events(tmp_path / "events.jsonl") == events


def test_an_empty_sequence_writes_an_empty_file(tmp_path: Path) -> None:
    assert write_events(tmp_path / "events.jsonl", ()) == 0
    assert (tmp_path / "events.jsonl").read_bytes() == b""
    assert read_events(tmp_path / "events.jsonl") == ()


def test_one_object_per_line_and_the_file_ends_with_a_newline(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"

    write_events(path, (event(), event(y=65)))

    raw = path.read_text(encoding="utf-8")
    assert raw.endswith("\n")
    assert [json.loads(line)["y"] for line in raw.splitlines()] == [64, 65]


def test_the_same_events_write_the_same_bytes(tmp_path: Path) -> None:
    events = (event(label="floor"), event(x=1), event(x=2, state=BlockState.parse(FENCE)))

    write_events(tmp_path / "one.jsonl", events)
    write_events(tmp_path / "two.jsonl", events)

    assert (tmp_path / "one.jsonl").read_bytes() == (tmp_path / "two.jsonl").read_bytes()


def test_a_different_order_writes_different_bytes(tmp_path: Path) -> None:
    first, second = event(x=1), event(x=2)

    write_events(tmp_path / "one.jsonl", (first, second))
    write_events(tmp_path / "two.jsonl", (second, first))

    assert (tmp_path / "one.jsonl").read_bytes() != (tmp_path / "two.jsonl").read_bytes()


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "   ",
        "not json",
        '["x", 0]',
        '{"y":64,"z":0,"state":"minecraft:stone"}',
        '{"x":"0","y":64,"z":0,"state":"minecraft:stone"}',
        '{"x":true,"y":64,"z":0,"state":"minecraft:stone"}',
        '{"x":0,"y":64,"z":0,"state":17}',
        '{"x":0,"y":64,"z":0,"state":"oak_stairs[facing"}',
        '{"x":0,"y":64,"z":0,"state":"minecraft:stone","label":3}',
    ],
)
def test_a_malformed_line_names_the_file_and_the_line_number(tmp_path: Path, bad: str) -> None:
    path = write_lines(tmp_path / "events.jsonl", [json.dumps(event().as_dict()), bad])

    with pytest.raises(MalformedEvent) as raised:
        read_events(path)

    message = str(raised.value)
    assert "events.jsonl" in message
    assert "line 2" in message


def test_an_unknown_block_survives_a_round_trip(tmp_path: Path) -> None:
    events = (event(state=BlockState.parse("baumeister:nothing[weird=yes]")),)

    write_events(tmp_path / "events.jsonl", events)

    assert read_events(tmp_path / "events.jsonl") == events


@pytest.mark.parametrize("separator", ["\u2028", "\u2029", "\u0085"])
def test_a_label_carrying_a_unicode_line_separator_survives_a_round_trip(
    tmp_path: Path, separator: str
) -> None:
    events = (event(label=f"tower{separator}note"),)

    write_events(tmp_path / "events.jsonl", events)

    assert read_events(tmp_path / "events.jsonl") == events


def test_an_event_is_frozen() -> None:
    placed = event()

    with pytest.raises(Exception):  # noqa: B017
        placed.x = 1  # type: ignore[misc]
