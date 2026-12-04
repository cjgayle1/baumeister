import os
from collections.abc import Generator
from contextlib import contextmanager
from fcntl import LOCK_EX, LOCK_NB, flock
from pathlib import Path
from threading import Event


class LockCancelled(Exception):
    """The caller stopped waiting for the lock."""


@contextmanager
def exclusive_lock(
    path: str | Path, *, stopped: Event | None = None, dir_fd: int | None = None
) -> Generator[None]:
    lock = os.open(
        path, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=dir_fd
    )
    try:
        if stopped is None:
            flock(lock, LOCK_EX)
        else:
            while not stopped.is_set():
                try:
                    flock(lock, LOCK_EX | LOCK_NB)
                    break
                except BlockingIOError:
                    stopped.wait(0.05)
            if stopped.is_set():
                raise LockCancelled
        yield
    finally:
        os.close(lock)
