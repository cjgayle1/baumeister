"""The Source RCON protocol, as Minecraft speaks it.

Every packet is a little-endian length, then a request id, a type, a UTF-8 body and two NULs. The
login is a type 3 packet carrying the password; the server answers with the same request id, or
with -1 when the password is wrong. A command is a type 2 packet, answered by one packet holding
the command's output.
"""

from __future__ import annotations

import socket
import struct
from typing import Final

AUTH: Final = 3
COMMAND: Final = 2
AUTH_REJECTED: Final = -1

LENGTH: Final = struct.Struct("<i")
HEADER: Final = struct.Struct("<ii")
TERMINATOR: Final = b"\x00\x00"
MINIMUM_PAYLOAD: Final = HEADER.size + len(TERMINATOR)
ENCODING: Final = "utf-8"
CONNECT_TIMEOUT: Final = 10.0
COMMAND_TIMEOUT: Final = 60.0


class FixtureError(Exception):
    """The paste fixture could not do what a test asked of it."""


class RconError(FixtureError):
    """The connection failed, closed, or answered something that is not an RCON packet."""


class RconAuthFailed(RconError):
    """The server answered the login with request id -1: the password is wrong."""


def encode_packet(request_id: int, kind: int, body: str) -> bytes:
    """Little-endian length, request id, type, UTF-8 body, two NULs."""
    payload = HEADER.pack(request_id, kind) + body.encode(ENCODING) + TERMINATOR
    return LENGTH.pack(len(payload)) + payload


def decode_packet(payload: bytes) -> tuple[int, int, str]:
    """The inverse of everything after the length prefix. Raises RconError on a short payload
    or a missing terminator."""
    if len(payload) < MINIMUM_PAYLOAD:
        raise RconError(
            f"an RCON payload of {len(payload)} bytes, where the smallest packet is "
            f"{MINIMUM_PAYLOAD}: request id, type and two NULs"
        )
    if not payload.endswith(TERMINATOR):
        raise RconError(
            f"an RCON payload ending in {payload[-2:]!r}, where every packet ends in two NULs"
        )
    request_id, kind = HEADER.unpack_from(payload)
    body = payload[HEADER.size : -len(TERMINATOR)].decode(ENCODING, errors="replace")
    return request_id, kind, body


class RconClient:
    """One logged-in RCON connection. Request ids count up from 1."""

    def __init__(self, connection: socket.socket) -> None:
        self._connection = connection
        self._next_id = 1

    @classmethod
    def connect(
        cls,
        host: str,
        port: int,
        password: str,
        timeout: float = CONNECT_TIMEOUT,
        command_timeout: float = COMMAND_TIMEOUT,
    ) -> RconClient:
        """Opens the socket and logs in. RconAuthFailed on id -1, RconError otherwise.

        `timeout` bounds reaching the server; `command_timeout` bounds every exchange after
        that, the login included, so a long paste or copy is not cut off mid-command."""
        try:
            connection = socket.create_connection((host, port), timeout=timeout)
            connection.settimeout(command_timeout)
        except OSError as error:
            raise RconError(f"cannot reach RCON at {host}:{port} ({error})") from error
        client = cls(connection)
        try:
            request_id, _ = client._exchange(AUTH, password)
        except RconError:
            client.close()
            raise
        if request_id == AUTH_REJECTED:
            client.close()
            raise RconAuthFailed(
                f"RCON at {host}:{port} refused the password; the fixture's password is the "
                f"RCON_PASSWORD in fixtures/server/compose.yaml"
            )
        return client

    def command(self, text: str) -> str:
        """One command, one response packet, the body decoded as UTF-8 with replacement.

        Reads exactly the length the prefix announces, looping on short reads. Raises RconError
        when the response's request id is not the one sent. Every command the fixture sends
        answers in well under one 4096-byte packet, so multi-packet responses are not handled.
        """
        _, body = self._exchange(COMMAND, text)
        return body

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> RconClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _exchange(self, kind: int, body: str) -> tuple[int, str]:
        sent_id = self._next_id
        self._next_id += 1
        what = "the login" if kind == AUTH else repr(body)
        try:
            self._connection.sendall(encode_packet(sent_id, kind, body))
            (length,) = LENGTH.unpack(self._receive(LENGTH.size))
            answered_id, _, answer = decode_packet(self._receive(length))
        except OSError as error:
            raise RconError(f"the RCON connection failed during {what} ({error})") from error
        rejected = kind == AUTH and answered_id == AUTH_REJECTED
        if answered_id != sent_id and not rejected:
            raise RconError(
                f"RCON answered request id {answered_id} to request {sent_id} ({what}); "
                f"the answers are out of step with the commands"
            )
        return answered_id, answer

    def _receive(self, count: int) -> bytes:
        data = bytearray()
        while len(data) < count:
            chunk = self._connection.recv(count - len(data))
            if not chunk:
                raise RconError(
                    f"the RCON connection closed after {len(data)} of {count} expected bytes"
                )
            data.extend(chunk)
        return bytes(data)
