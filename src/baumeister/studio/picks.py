import json
import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import cast

from baumeister.errors import BaumeisterError
from baumeister.studio.catalog import run_snapshot
from baumeister.studio.locks import exclusive_lock
from baumeister.studio.paths import confined_path

PICKS_NAME = "picks.json"
PICKS_LOCK = "picks.json.lock"
PICKS_SCHEMA = 1
VERDICTS = ("left", "right", "tie")


class PicksInvalid(BaumeisterError):
    """The stored picks cannot be safely read or replaced."""


def read_picks(directory: Path) -> list[dict[str, object]]:
    path = _picks_path(directory)
    try:
        if path.is_file():
            value: object = json.loads(path.read_text(encoding="utf-8"))
        elif path.exists():
            raise PicksInvalid(f"{path} is not a file")
        else:
            return []
    except ValueError as error:
        raise PicksInvalid(f"{path} is not readable JSON") from error
    if isinstance(value, dict):
        payload = cast(dict[str, object], value)
        schema = payload.get("schema")
        picks = payload.get("picks")
        if (
            type(schema) is int
            and schema == PICKS_SCHEMA
            and isinstance(picks, list)
            and all(isinstance(pick, dict) for pick in cast(list[object], picks))
        ):
            return cast(list[dict[str, object]], picks)
    raise PicksInvalid(f"{path} does not contain schema {PICKS_SCHEMA} picks")


def record_pick(
    directory: Path,
    key: str,
    identities: Callable[[], tuple[dict[str, object], dict[str, object]]],
    verdict: str,
    note: str,
) -> tuple[dict[str, object], bool]:
    directory.mkdir(parents=True, exist_ok=True)
    with exclusive_lock(directory / PICKS_LOCK):
        path = _picks_path(directory)
        picks = read_picks(directory)
        for existing in picks:
            if existing.get("idempotency_key") == key:
                return existing, False
        left, right = identities()
        pick: dict[str, object] = {
            "idempotency_key": key,
            "left": left,
            "right": right,
            "verdict": verdict,
            "note": note,
            "created_at": datetime.now(UTC).isoformat(),
        }
        picks.append(pick)
        text = json.dumps({"schema": PICKS_SCHEMA, "picks": picks}, indent=2) + "\n"
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False) as temp:
            temporary = Path(temp.name)
            try:
                temp.write(text)
                temp.close()
                os.replace(temporary, path)
            finally:
                temporary.unlink(missing_ok=True)
    return pick, True


def review_picks(directory: Path) -> list[dict[str, object]]:
    return [
        {**pick, "left": _review_side(pick.get("left")), "right": _review_side(pick.get("right"))}
        for pick in read_picks(directory)
    ]


def _review_side(value: object) -> dict[str, object]:
    side = cast(dict[str, object], value) if isinstance(value, dict) else {}
    path = side.get("path")
    snapshot = run_snapshot(Path(path)) if isinstance(path, str) else None
    if snapshot is None:
        status = "gone"
    else:
        status = "ok" if snapshot.fingerprint == side.get("fingerprint") else "replaced"
    return {**side, "status": status}


def _picks_path(directory: Path) -> Path:
    path = confined_path(directory, PICKS_NAME)
    if path is None:
        raise PicksInvalid(f"{directory / PICKS_NAME} must not be a symlink")
    return path
