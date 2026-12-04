"""The paste fixture's server: a headless Fabric 26.2 with WorldEdit, in Docker (ADR-021).

This module owns the compose lifecycle and the three things the server exposes to tests: the
RCON address, the password, and the host path WorldEdit reads and writes schematics in. The
image is pinned by tag in `server/compose.yaml`; the digest proven against it was
`sha256:46919d151d39e89993c40fa3cedddd200b1bbb4aa44217e17a638c047817b9f4`.

The bind-mounted `server/data/` holds the downloaded server jar, libraries, mods and world. It is
gitignored (ADR-013) and survives `stop`, so a second session starts warm.
"""

import shutil
import subprocess
import time
from pathlib import Path
from typing import Final

from fixtures.rcon import FixtureError, RconClient, RconError

SERVER_DIR: Final = Path(__file__).parent / "server"
COMPOSE_FILE: Final = SERVER_DIR / "compose.yaml"
DATA_DIR: Final = SERVER_DIR / "data"
SCHEMATICS_DIR: Final = DATA_DIR / "config" / "worldedit" / "schematics"
SERVICE: Final = "mc"

RCON_HOST: Final = "127.0.0.1"
RCON_PORT: Final = 25575
RCON_PASSWORD: Final = "baumeister"

START_TIMEOUT: Final = 900.0
RCON_TIMEOUT: Final = 120.0
LOG_TAIL: Final = 50

INFO_TIMEOUT: Final = 30.0
COMMAND_TIMEOUT: Final = 120.0
RCON_RETRY: Final = 1.0


def docker_unavailable() -> str | None:
    """None when `docker` is on PATH and `docker info` succeeds; otherwise the reason, phrased
    so a skip message can end with the fix."""
    if shutil.which("docker") is None:
        return "docker is not on PATH"
    try:
        finished = subprocess.run(
            ["docker", "info"], capture_output=True, text=True, check=False, timeout=INFO_TIMEOUT
        )
    except subprocess.TimeoutExpired:
        return f"docker info did not answer within {INFO_TIMEOUT:.0f} s"
    if finished.returncode != 0:
        return f"docker info exited {finished.returncode}: {_last_line(finished.stderr)}"
    return None


def is_running() -> bool:
    """`docker compose -f COMPOSE_FILE ps --status running -q` printed a container id."""
    finished = _compose("ps", "--status", "running", "-q", timeout=COMMAND_TIMEOUT)
    return finished.returncode == 0 and bool(finished.stdout.strip())


def start() -> None:
    """Creates DATA_DIR on the host first, so the bind mount is owned by the developer rather
    than by the Docker daemon, then `docker compose -f COMPOSE_FILE up -d --wait` with
    START_TIMEOUT. The first run pulls a 1.25 GB image and downloads about 80 MB of server and
    mods. Raises FixtureError carrying the command's stderr and `logs()` on failure."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    try:
        finished = _compose("up", "-d", "--wait", timeout=START_TIMEOUT)
    except subprocess.TimeoutExpired as error:
        raise FixtureError(
            f"the paste server did not come up within {START_TIMEOUT:.0f} s.\nServer log:\n{logs()}"
        ) from error
    if finished.returncode != 0:
        raise FixtureError(
            f"docker compose up exited {finished.returncode}: {finished.stderr.strip()}\n"
            f"Server log:\n{logs()}"
        )


def stop() -> None:
    """`docker compose -f COMPOSE_FILE stop`. Never `down -v`: the world and the downloads
    stay."""
    finished = _compose("stop", timeout=COMMAND_TIMEOUT)
    if finished.returncode != 0:
        raise FixtureError(
            f"docker compose stop exited {finished.returncode}: {finished.stderr.strip()}"
        )


def logs() -> str:
    """The last LOG_TAIL lines of the service's log, for attaching to a failure."""
    try:
        finished = _compose(
            "logs", "--no-color", "--tail", str(LOG_TAIL), SERVICE, timeout=COMMAND_TIMEOUT
        )
    except subprocess.TimeoutExpired:
        return "(docker compose logs did not answer)"
    return (finished.stdout + finished.stderr).strip() or "(no log output)"


def wait_for_rcon() -> RconClient:
    """Connects, logs in and sends `list` until it answers, within RCON_TIMEOUT. The image's
    healthcheck pings 25565, which can come up before RCON does (P8)."""
    deadline = time.monotonic() + RCON_TIMEOUT
    while True:
        try:
            client = RconClient.connect(RCON_HOST, RCON_PORT, RCON_PASSWORD)
        except RconError as error:
            if time.monotonic() >= deadline:
                raise FixtureError(
                    f"RCON on {RCON_HOST}:{RCON_PORT} did not answer within "
                    f"{RCON_TIMEOUT:.0f} s ({error}).\nServer log:\n{logs()}"
                ) from error
            time.sleep(RCON_RETRY)
            continue
        try:
            client.command("list")
        except RconError:
            client.close()
            if time.monotonic() >= deadline:
                raise
            time.sleep(RCON_RETRY)
            continue
        return client


def _compose(*arguments: str, timeout: float) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE_FILE), *arguments],
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )


def _last_line(text: str) -> str:
    lines = text.strip().splitlines()
    return lines[-1] if lines else "no output"
