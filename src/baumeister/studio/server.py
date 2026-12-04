import json
import logging
import mimetypes
import os
import re
import shutil
import socket
import sqlite3
from collections.abc import Callable, Generator, Sequence
from contextlib import contextmanager
from errno import ELOOP
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import IPv6Address, ip_address
from pathlib import Path
from stat import S_ISREG
from threading import Event, Thread
from typing import cast
from urllib.parse import parse_qs, unquote
from uuid import UUID

from baumeister.drop import DROP
from baumeister.run import SCHEMATIC_NAME
from baumeister.schematic.errors import MalformedSchematic
from baumeister.studio import catalog, viewer
from baumeister.studio.index import INDEX_NAME, rebuild
from baumeister.studio.locks import LockCancelled, exclusive_lock
from baumeister.studio.marks import (
    MARKS_NAME,
    Marks,
    MarksInvalid,
    clean_tags,
    read_marks,
    write_marks,
)
from baumeister.studio.paths import confined_path, safe_segment
from baumeister.studio.picks import PICKS_SCHEMA, VERDICTS, PicksInvalid, record_pick, review_picks

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
PAGE_DIRECTORY = Path(__file__).resolve().with_name("web")
REFRESH_SECONDS = 30.0
BODY_LIMIT = 64 * 1024
MARK_NOTE_LIMIT = 4096
AUTHORITY = re.compile(r"(\[[0-9a-f:.]+\]|[a-z0-9_.-]+)(?::([0-9]{1,5}))?", re.ASCII)
CONTENT_TYPES = {
    ".css": "text/css; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json",
    ".png": "image/png",
    ".py": "text/plain; charset=utf-8",
    ".schem": "application/octet-stream",
}
log = logging.getLogger(__name__)


class RequestError(Exception):
    def __init__(self, status: HTTPStatus, message: str) -> None:
        super().__init__(message)
        self.status = status


class StudioServer(ThreadingHTTPServer):
    def __init__(
        self,
        directory: Path,
        *,
        host: str = DEFAULT_HOST,
        port: int = DEFAULT_PORT,
        allow_hosts: Sequence[str] = (),
        page_directory: Path = PAGE_DIRECTORY,
        refresh_seconds: float = REFRESH_SECONDS,
        report: Callable[[str], None] = log.warning,
    ) -> None:
        self.directory = directory.resolve()
        self.index = self.directory / INDEX_NAME
        self.page_directory = page_directory.absolute()
        short_hostname = socket.gethostname().partition(".")[0].lower()
        self.allowed_hosts = {"localhost", short_hostname, host.lower()}
        self.allowed_hosts.update(name.lower() for name in allow_hosts)
        self.magic_dns = re.compile(rf"{re.escape(short_hostname)}(?:\.[a-z0-9-]+)+\.ts\.net")
        self.refresh_seconds = refresh_seconds
        self.report = report
        self._reported: set[str] = set()
        self._refresh()
        if ":" in host:
            self.address_family = socket.AF_INET6
        super().__init__((host, port), StudioHandler)

    def serve_forever(self, poll_interval: float = 0.5) -> None:
        stopped = Event()
        worker = Thread(target=self._refresh_loop, args=(stopped,), name="studio-index-refresh")
        worker.start()
        try:
            super().serve_forever(poll_interval)
        finally:
            stopped.set()
            worker.join()

    def _refresh_loop(self, stopped: Event) -> None:
        while not stopped.wait(self.refresh_seconds):
            try:
                self._refresh(stopped)
            except LockCancelled:
                return
            except Exception as error:
                message = " ".join(str(error).splitlines())
                self.report(f"Studio refresh failed: {message}")

    def _refresh(self, stopped: Event | None = None) -> None:
        report = rebuild(roots=None, path=self.index, stopped=stopped)
        problems = {problem.line() for problem in report.problems}
        for problem in sorted(problems - self._reported):
            self.report(problem)
        self._reported = problems

    def allows_host(self, host: str) -> bool:
        if host in self.allowed_hosts or self.magic_dns.fullmatch(host):
            return True
        try:
            ip_address(host)
        except ValueError:
            return False
        return True


class StudioHandler(BaseHTTPRequestHandler):
    timeout = 10
    server_version = "baumeister-studio"

    @property
    def studio(self) -> StudioServer:
        return cast(StudioServer, self.server)

    def parse_request(self) -> bool:
        if not super().parse_request():
            return False
        hosts = self.headers.get_all("Host", [])
        host = _authority(hosts[0]) if len(hosts) == 1 else None
        if host is None or not self.studio.allows_host(host[0]):
            self._bytes(b"Host is not allowed\n", "text/plain; charset=utf-8", HTTPStatus.FORBIDDEN)
            return False
        origins = self.headers.get_all("Origin", [])
        if self.command in {"PUT", "POST"} and origins:
            origin = origins[0]
            if (
                len(origins) != 1
                or not origin.startswith("http://")
                or _authority(origin[7:]) != host
            ):
                self._bytes(
                    b"Origin does not match Host\n",
                    "text/plain; charset=utf-8",
                    HTTPStatus.FORBIDDEN,
                )
                return False
        return True

    def do_GET(self) -> None:
        self._dispatch(write=False)

    do_HEAD = do_GET

    def do_PUT(self) -> None:
        self._dispatch(write=True)

    do_POST = do_PUT

    def _dispatch(self, *, write: bool) -> None:
        try:
            path, _, query = self.path.partition("?")
            parts = [unquote(part, errors="strict") for part in path[1:].split("/")]
            if path == "/":
                parts = []
            if not path.startswith("/") or not all(map(safe_segment, parts)):
                raise _not_found()
            if not write and (not parts or parts[0] != "api"):
                self._page(parts)
            elif not write and parts == ["api", "picks"]:
                self._json({"schema": PICKS_SCHEMA, "picks": review_picks(self.studio.directory)})
            elif not write and len(parts) >= 3 and parts[:2] == ["api", "assets"]:
                self._assets(parts[2], parts[3:])
            else:
                with catalog.connect(self.studio.index) as db:
                    if write:
                        self._write(db, parts)
                    else:
                        self._read(db, parts, query)
        except RequestError as error:
            self._json({"error": str(error)}, error.status)
        except UnicodeError:
            self._json({"error": "Expected UTF-8 text"}, HTTPStatus.BAD_REQUEST)
        except (ConnectionError, TimeoutError):
            pass
        except (OSError, sqlite3.Error, PicksInvalid) as error:
            self.log_error("%s", error)
            self._json(
                {"error": "Studio could not access its data"}, HTTPStatus.INTERNAL_SERVER_ERROR
            )

    def _read(self, db: sqlite3.Connection, parts: list[str], query: str) -> None:
        if parts == ["api", "runs"]:
            self._json({"runs": catalog.gallery(db, _filters(query))})
            return
        if parts == ["api", "collections"]:
            self._json({"collections": catalog.collections(db)})
            return
        if len(parts) >= 3 and parts[:2] == ["api", "runs"]:
            row, run = self._run(db, parts[2])
            if len(parts) == 3:
                detail = catalog.detail(db, row, run)
                if detail is not None:
                    self._json(detail)
                    return
            elif parts[3:] == ["grid"]:
                self._grid(run)
                return
            elif parts[3] == "files":
                file = catalog.artifact(run, parts[4:])
                if file is not None:
                    self._file(file)
                    return
        raise _not_found()

    def _assets(self, drop: str, parts: list[str]) -> None:
        root = viewer.assets_root(drop)
        if root is None:
            raise _not_found()
        if not parts:
            self._json(
                {"available": viewer.assets_available(root, drop), "fetchable": drop == DROP}
            )
            return
        file = viewer.resource_file(root, parts)
        if file is None:
            raise _not_found()
        self._file(file)

    def _grid(self, run: Path) -> None:
        file = catalog.artifact(run, [SCHEMATIC_NAME])
        if file is None:
            raise _not_found()
        try:
            grid = viewer.finalized_grid(file)
        except MalformedSchematic as error:
            raise RequestError(HTTPStatus.UNPROCESSABLE_ENTITY, "Invalid schematic") from error
        self._json(grid)

    def _write(self, db: sqlite3.Connection, parts: list[str]) -> None:
        match self.command, parts:
            case "PUT", ["api", "runs", token, "marks"]:
                self._save_marks(db, token)
            case "POST", ["api", "picks"]:
                self._save_pick(db)
            case _:
                raise _not_found()

    def _save_marks(self, db: sqlite3.Connection, token: str) -> None:
        body = self._body()
        favorite = body.get("favorite")
        note = body.get("note")
        fields = {"favorite", "tags", "note"}
        tag_fields = {"tags", "add_tags", "remove_tags"}
        if (
            not body
            or not body.keys() <= fields | tag_fields
            or ("favorite" in body and not isinstance(favorite, bool))
            or ("note" in body and not isinstance(note, str))
        ):
            raise _bad_request(
                "Supply favorite (boolean), note (string), or a tag array "
                "(tags, add_tags or remove_tags)"
            )
        if isinstance(note, str) and len(note) > MARK_NOTE_LIMIT:
            raise _bad_request(f"Keep the note to {MARK_NOTE_LIMIT} characters")
        changes = {field: _tag_values(field, body[field]) for field in tag_fields & body.keys()}

        with (
            self._marks_directory(db, token) as (run, directory),
            exclusive_lock(f"{MARKS_NAME}.lock", dir_fd=directory),
        ):
            try:
                mode = os.stat(MARKS_NAME, dir_fd=directory, follow_symlinks=False).st_mode
            except FileNotFoundError:
                mode = None
            if mode is not None and not S_ISREG(mode):
                raise RequestError(HTTPStatus.CONFLICT, "The marks sidecar is not a regular file")
            try:
                current = Marks() if fields <= body.keys() else read_marks(run, dir_fd=directory)
            except MarksInvalid as error:
                raise RequestError(HTTPStatus.CONFLICT, str(error)) from error
            added = changes.get("add_tags", ())
            removed = set(changes.get("remove_tags", ()))
            tags = clean_tags((*changes.get("tags", current.tags), *added))
            marks = Marks(
                favorite if isinstance(favorite, bool) else current.favorite,
                tuple(tag for tag in tags if tag not in removed),
                note if isinstance(note, str) else current.note,
            )
            write_marks(run, marks, dir_fd=directory)
        snapshot = catalog.run_snapshot(run)
        self._json({**marks.as_dict(), "fingerprint": snapshot.fingerprint if snapshot else None})

    @contextmanager
    def _marks_directory(self, db: sqlite3.Connection, token: str) -> Generator[tuple[Path, int]]:
        row, run = self._run(db, token)
        try:
            expected = run.stat(follow_symlinks=False)
            directory = os.open(run, os.O_DIRECTORY | os.O_NOFOLLOW)
        except (FileNotFoundError, NotADirectoryError) as error:
            raise _not_found() from error
        except OSError as error:
            if error.errno == ELOOP:
                raise _not_found() from error
            raise
        try:
            if not os.path.samestat(expected, os.fstat(directory)) or catalog.run_path(row) != run:
                raise _not_found()
            yield run, directory
        finally:
            os.close(directory)

    def _save_pick(self, db: sqlite3.Connection) -> None:
        body = self._body()
        verdict, note = body.get("verdict"), body.get("note")
        if (
            body.keys() - {"idempotency_key"} != {"left", "right", "verdict", "note"}
            or not isinstance(verdict, str)
            or verdict not in VERDICTS
            or not isinstance(note, str)
        ):
            raise _bad_request(
                "Supply left and right runs, a verdict of left, right or tie, and a note"
            )
        key = body.get("idempotency_key")
        try:
            if not isinstance(key, str):
                raise ValueError
            key = str(UUID(key))
        except ValueError as error:
            raise _bad_request("Supply a UUID as idempotency_key") from error

        left_id, left_fingerprint = _pick_side(body["left"])
        right_id, right_fingerprint = _pick_side(body["right"])

        def identities() -> tuple[dict[str, object], dict[str, object]]:
            left_row, left_run = self._run(db, left_id)
            right_row, right_run = self._run(db, right_id)
            left = catalog.run_snapshot(left_run)
            right = catalog.run_snapshot(right_run)
            if left is None or right is None:
                raise _not_found()
            if left.fingerprint != left_fingerprint or right.fingerprint != right_fingerprint:
                raise RequestError(HTTPStatus.CONFLICT, "A build changed. Reload the comparison.")
            return (
                catalog.identity(left_row, left_fingerprint),
                catalog.identity(right_row, right_fingerprint),
            )

        pick, created = record_pick(self.studio.directory, key, identities, verdict, note)
        self._json(pick, HTTPStatus.CREATED if created else HTTPStatus.OK)

    def _run(self, db: sqlite3.Connection, token: str) -> tuple[sqlite3.Row, Path]:
        row = catalog.find_run(db, token)
        if row is not None:
            run = catalog.run_path(row)
            if run is not None:
                return row, run
        raise _not_found()

    def _body(self) -> dict[str, object]:
        lengths = self.headers.get_all("Content-Length", [])
        length = lengths[0] if len(lengths) == 1 else ""
        if not length.isascii() or not length.isdecimal():
            raise RequestError(HTTPStatus.LENGTH_REQUIRED, "Supply Content-Length")
        if "Transfer-Encoding" in self.headers:
            raise _bad_request("Transfer-Encoding is not supported")
        length = length.lstrip("0") or "0"
        if len(length) > len(str(BODY_LIMIT)) or int(length) > BODY_LIMIT:
            raise RequestError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "The request is too large")
        if self.headers.get_content_type() != "application/json":
            raise RequestError(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Expected application/json")
        size = int(length)
        try:
            raw = self.rfile.read(size)
        except TimeoutError as error:
            raise _bad_request("The request body ended before Content-Length") from error
        if len(raw) != size:
            raise _bad_request("The request body ended before Content-Length")
        try:
            data: object = json.loads(raw.decode())
        except (ValueError, RecursionError) as error:
            raise _bad_request("Expected a JSON object") from error
        if not isinstance(data, dict):
            raise _bad_request("Expected a JSON object")
        return cast(dict[str, object], data)

    def _page(self, parts: list[str]) -> None:
        root = self.studio.page_directory
        entry = confined_path(root, "index.html")
        if entry is None or not entry.is_file():
            if parts:
                raise _not_found()
            self._bytes(
                b"The Studio page has not been built. The API is available at /api/runs.\n",
                "text/plain; charset=utf-8",
                HTTPStatus.OK,
            )
            return
        if not parts:
            self._file(entry)
            return
        target = confined_path(root, *parts)
        if target is None:
            raise _not_found()
        if target.is_file():
            self._file(target)
        elif not target.suffix and parts[0] != "assets":
            self._file(entry)
        else:
            raise _not_found()

    def _file(self, path: Path) -> None:
        content_type = CONTENT_TYPES.get(path.suffix)
        if content_type is None:
            content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        with path.open("rb") as stream:
            self._headers(HTTPStatus.OK, content_type, stream.seek(0, 2))
            if path.name == SCHEMATIC_NAME:
                self.send_header("Content-Disposition", 'attachment; filename="final.schem"')
            self.end_headers()
            if self.command != "HEAD":
                stream.seek(0)
                shutil.copyfileobj(stream, self.wfile)

    def _json(self, value: object, status: HTTPStatus = HTTPStatus.OK) -> None:
        self._bytes(json.dumps(value).encode(), "application/json", status)

    def _bytes(self, body: bytes, content_type: str, status: HTTPStatus) -> None:
        self._headers(status, content_type, len(body))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _headers(self, status: HTTPStatus, content_type: str, length: int) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")

    def log_request(self, code: int | str = "-", size: int | str = "-") -> None:
        pass


def _authority(value: str) -> tuple[str, int] | None:
    match = AUTHORITY.fullmatch(value.lower())
    if match is None:
        return None
    host, port_text = match.groups()
    if host.startswith("["):
        try:
            host = str(IPv6Address(host[1:-1]))
        except ValueError:
            return None
    port = int(port_text) if port_text is not None else 80
    return (host, port) if port <= 65535 else None


def _filters(query: str) -> dict[str, str]:
    try:
        values = parse_qs(query, keep_blank_values=True, max_num_fields=len(catalog.FILTERS) + 2)
    except ValueError as error:
        raise _bad_request("Too many gallery filters") from error
    filters: dict[str, str] = {}
    for key, options in values.items():
        if (key not in catalog.FILTERS and key not in {"tag", "favorite"}) or len(options) != 1:
            raise _bad_request("Supply each supported gallery filter once")
        filters[key] = options[0]
    if "favorite" in filters and filters["favorite"] not in {"true", "false"}:
        raise _bad_request("Favorite must be true or false")
    return filters


def _pick_side(value: object) -> tuple[str, str]:
    if isinstance(value, dict):
        side = cast(dict[str, object], value)
        token, fingerprint = side.get("id"), side.get("fingerprint")
        if (
            side.keys() == {"id", "fingerprint"}
            and isinstance(token, str)
            and isinstance(fingerprint, str)
            and fingerprint
        ):
            return token, fingerprint
    raise _bad_request("Supply an id and fingerprint for each run")


def _tag_values(field: str, value: object) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(
        isinstance(tag, str) for tag in cast(list[object], value)
    ):
        raise _bad_request(f"{field} must be an array of strings")
    return clean_tags(cast(list[str], value))


def _not_found() -> RequestError:
    return RequestError(HTTPStatus.NOT_FOUND, "Not found")


def _bad_request(message: str) -> RequestError:
    return RequestError(HTTPStatus.BAD_REQUEST, message)
