import socket
import struct
import threading
import time
from collections.abc import Iterator

import pytest

from fixtures.rcon import (
    AUTH,
    AUTH_REJECTED,
    COMMAND,
    RconAuthFailed,
    RconClient,
    RconError,
    decode_packet,
    encode_packet,
)

PASSWORD = "hunter2"
RESPONSE = 0


class FakeRcon:
    """An RCON server on a thread that accepts one password and echoes every command back."""

    def __init__(self, *, split: bool = False, delay: float = 0.0) -> None:
        self.split = split
        self.delay = delay
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.port: int = self.listener.getsockname()[1]
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def serve(self) -> None:
        connection, _ = self.listener.accept()
        with connection:
            while True:
                header = _receive(connection, 4)
                if header is None:
                    return
                (length,) = struct.unpack("<i", header)
                payload = _receive(connection, length)
                if payload is None:
                    return
                request_id, kind, body = decode_packet(payload)
                if kind == AUTH:
                    answer_id = request_id if body == PASSWORD else AUTH_REJECTED
                    connection.sendall(encode_packet(answer_id, COMMAND, ""))
                    continue
                packet = encode_packet(request_id, RESPONSE, f"echo {body}")
                time.sleep(self.delay)
                if self.split:
                    connection.sendall(packet[:7])
                    time.sleep(0.05)
                    connection.sendall(packet[7:])
                else:
                    connection.sendall(packet)

    def close(self) -> None:
        self.listener.close()


def _receive(connection: socket.socket, count: int) -> bytes | None:
    data = b""
    while len(data) < count:
        chunk = connection.recv(count - len(data))
        if not chunk:
            return None
        data += chunk
    return data


@pytest.fixture
def fake() -> Iterator[FakeRcon]:
    server = FakeRcon()
    yield server
    server.close()


@pytest.fixture
def split_fake() -> Iterator[FakeRcon]:
    server = FakeRcon(split=True)
    yield server
    server.close()


def test_a_packet_round_trips_its_id_type_and_a_non_ascii_body() -> None:
    packet = encode_packet(7, COMMAND, "setblock 0 0 0 stone é☃")

    (length,) = struct.unpack("<i", packet[:4])

    assert length == len(packet) - 4
    assert decode_packet(packet[4:]) == (7, COMMAND, "setblock 0 0 0 stone é☃")


def test_a_payload_with_no_terminator_is_refused() -> None:
    payload = encode_packet(1, COMMAND, "list")[4:-2] + b"xx"

    with pytest.raises(RconError):
        decode_packet(payload)


def test_a_payload_shorter_than_ten_bytes_is_refused() -> None:
    with pytest.raises(RconError):
        decode_packet(b"\x01\x00\x00\x00\x02\x00\x00\x00\x00")


def test_the_right_password_logs_in_and_a_command_comes_back(fake: FakeRcon) -> None:
    with RconClient.connect("127.0.0.1", fake.port, PASSWORD) as client:
        assert client.command("list") == "echo list"
        assert client.command("//size -c") == "echo //size -c"


def test_the_wrong_password_is_refused(fake: FakeRcon) -> None:
    with pytest.raises(RconAuthFailed):
        RconClient.connect("127.0.0.1", fake.port, "wrong")


def test_a_response_delivered_in_two_sends_is_still_read_whole(split_fake: FakeRcon) -> None:
    with RconClient.connect("127.0.0.1", split_fake.port, PASSWORD) as client:
        assert client.command("list") == "echo list"


def test_a_command_may_take_longer_than_the_connect_timeout() -> None:
    slow = FakeRcon(delay=1.0)
    try:
        with RconClient.connect("127.0.0.1", slow.port, PASSWORD, timeout=0.5) as client:
            assert client.command("list") == "echo list"
    finally:
        slow.close()


def test_a_command_past_the_command_timeout_is_an_rcon_error() -> None:
    slow = FakeRcon(delay=1.0)
    try:
        with (
            RconClient.connect("127.0.0.1", slow.port, PASSWORD, command_timeout=0.2) as client,
            pytest.raises(RconError),
        ):
            client.command("list")
    finally:
        slow.close()


def test_nothing_listening_is_an_rcon_error() -> None:
    with socket.create_server(("127.0.0.1", 0)) as probe:
        port: int = probe.getsockname()[1]

    with pytest.raises(RconError):
        RconClient.connect("127.0.0.1", port, PASSWORD, timeout=1.0)
