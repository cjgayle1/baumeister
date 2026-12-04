"""What the author runner and the judge share: one timed, killable `claude` process and the small
readers and writers around it.

Moved out of `run.py` so `judge.py` can use them without importing the runner (P5 step 3, PD8).
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import signal
import subprocess
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Final, cast

ENCODING: Final = "utf-8"
KILL_GRACE_SECONDS: Final = 10.0
VERSION_TIMEOUT_SECONDS: Final = 60.0
BAUMEISTER_ENV_PREFIX: Final = "BAUMEISTER_"
DROPPED_ENV: Final = frozenset(
    {"VIRTUAL_ENV", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "OPENCODE_PID"}
)
RESULTS_PATHSPEC: Final = ":(exclude)benchmarks/results"
ITERATION_PREFIX: Final = "iter_"


@dataclass(frozen=True)
class Ended:
    """How one `claude` process ended, timed by the runner around the whole process."""

    exit_code: int | None
    timed_out: bool
    interrupted: bool
    wall_clock_seconds: float


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def read_object(path: Path) -> dict[str, object] | None:
    try:
        loaded: object = json.loads(path.read_text(encoding=ENCODING))
    except (OSError, ValueError):
        return None
    return cast(dict[str, object], loaded) if isinstance(loaded, dict) else None


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n", encoding=ENCODING)


def one_line(error: BaseException) -> str:
    text = " ".join(str(error).split())
    return f"{type(error).__name__}: {text}" if text else type(error).__name__


def clean_env(base: Mapping[str, str]) -> dict[str, str]:
    """`base` without DROPPED_ENV and every BAUMEISTER_* variable."""
    return {
        key: value
        for key, value in base.items()
        if key not in DROPPED_ENV and not key.startswith(BAUMEISTER_ENV_PREFIX)
    }


def kill_group(process: subprocess.Popen[bytes]) -> None:
    """End the session and everything it started: TERM to the group, then KILL.

    The KILL is sent even when the TERM was enough for `claude` itself, so a grandchild that
    ignored or missed the TERM cannot outlive the timeout.
    """
    with (
        contextlib.suppress(ProcessLookupError),
        contextlib.suppress(subprocess.TimeoutExpired),
    ):
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=KILL_GRACE_SECONDS)
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()


def run_process(
    argv: Sequence[str],
    *,
    cwd: Path,
    env: Mapping[str, str],
    timeout_seconds: float,
    stdout_path: Path,
    stderr_path: Path,
    stdin_path: Path | None = None,
) -> Ended:
    """Run one `claude` process in its own group, its output verbatim into the two files.

    The child reads `stdin_path` when one is given and an empty stdin otherwise. The wall clock
    runs on a monotonic clock from the start of the process to the end of the wait, the kill
    included, so a timed-out session is timed too.
    """
    exit_code: int | None = None
    timed_out = interrupted = False
    with contextlib.ExitStack() as files:
        stdout = files.enter_context(stdout_path.open("wb"))
        stderr = files.enter_context(stderr_path.open("wb"))
        stdin = (
            files.enter_context(stdin_path.open("rb"))
            if stdin_path is not None
            else subprocess.DEVNULL
        )
        started = time.monotonic()
        process = subprocess.Popen(
            list(argv),
            cwd=cwd,
            env=dict(env),
            stdin=stdin,
            stdout=stdout,
            stderr=stderr,
            start_new_session=True,
        )
        try:
            exit_code = process.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
            kill_group(process)
        except KeyboardInterrupt:
            interrupted = True
            kill_group(process)
        elapsed = time.monotonic() - started
    return Ended(exit_code, timed_out, interrupted, elapsed)


def last_iteration(run: Path) -> Path | None:
    iterations = [
        path
        for path in run.glob(f"{ITERATION_PREFIX}*")
        if path.is_dir() and path.name[len(ITERATION_PREFIX) :].isdigit()
    ]
    if not iterations:
        return None
    return max(iterations, key=lambda path: int(path.name[len(ITERATION_PREFIX) :]))


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git(checkout: Path, *arguments: str) -> str | None:
    try:
        done = subprocess.run(
            ["git", "-C", str(checkout), *arguments],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return done.stdout.strip()


def dirty(checkout: Path) -> bool | None:
    """Uncommitted changes outside `benchmarks/results/`, which the runner itself writes."""
    status = git(checkout, "status", "--porcelain", "--", ".", RESULTS_PATHSPEC)
    return None if status is None else bool(status)


def claude_version(claude: str) -> str | None:
    try:
        done = subprocess.run(
            [claude, "--version"],
            capture_output=True,
            text=True,
            check=True,
            stdin=subprocess.DEVNULL,
            timeout=VERSION_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() or None
