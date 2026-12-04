"""The owner's sitting server of P5 D8: serve the pages and write answers into the tree.

    uv run python -m benchmarks.compare serve SITTING_DIR [--host 127.0.0.1] [--port 8765]

A standard-library HTTP server in the foreground for one sitting; Ctrl-C ends it. GET serves
only `.html` and `.png` files inside the sitting's pages directory, which never holds the record
or the key. POST to `/<n>/answer` checks the form and writes `SITTING_DIR/answers/<id>.json`, so
the owner's answers land in the results tree without anyone moving a file.
"""

from __future__ import annotations

import argparse
import html
import socket
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Final
from urllib.parse import parse_qs, unquote, urlsplit

from benchmarks.owner import (
    Sitting,
    SittingItem,
    SittingUnreadable,
    answered_ids,
    answers_dir,
    parse_pair_form,
    parse_score_form,
    read_sitting,
    write_answer,
)
from benchmarks.pages import PAGES_MARKER, PAGES_ROOT, document
from benchmarks.session import ENCODING

DEFAULT_HOST: Final = "127.0.0.1"
DEFAULT_PORT: Final = 8765
BODY_LIMIT: Final = 64 * 1024
USAGE_EXIT: Final = 2
INTERRUPTED_EXIT: Final = 130
ANSWER: Final = "answer"
SERVED: Final = {".html": "text/html; charset=utf-8", ".png": "image/png"}
INDEX: Final = "index.html"
SEGMENT_DIGITS: Final = 9
LENGTH_DIGITS: Final = 12


def _small_int(text: str, digits: int) -> int | None:
    """The integer in a short ASCII digit string; longer ones are refused, not converted."""
    if len(text) > digits or not (text.isascii() and text.isdigit()):
        return None
    return int(text)


def _escape(text: str) -> str:
    return html.escape(text, quote=True)


def next_unanswered(sitting: Sitting, after: int) -> SittingItem | None:
    """The first item after `after` without an answer file, wrapping round to the start."""
    answered = answered_ids(sitting.directory)
    ordered = sorted(sitting.items, key=lambda item: (item.item <= after, item.item))
    return next((item for item in ordered if item.id not in answered), None)


def make_server(sitting: Sitting, pages_dir: Path, host: str, port: int) -> ThreadingHTTPServer:
    root = pages_dir.resolve()

    class Handler(BaseHTTPRequestHandler):
        server_version = "baumeister-sitting"

        def _send(
            self, status: HTTPStatus, body: bytes, content_type: str, *, location: str = ""
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            if location:
                self.send_header("Location", location)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _page(self, status: HTTPStatus, title: str, body: list[str]) -> None:
            text = document(title, [f"<h1>{_escape(title)}</h1>", *body])
            self._send(status, text.encode(ENCODING), SERVED[".html"])

        def _not_found(self) -> None:
            self._page(HTTPStatus.NOT_FOUND, "Not found", ['<p><a href="/">all</a></p>'])

        def _segments(self) -> list[str]:
            path = unquote(urlsplit(self.path).path)
            return [segment for segment in path.split("/") if segment]

        def do_GET(self) -> None:
            segments = self._segments()
            if any(segment.startswith(".") or "\\" in segment for segment in segments):
                return self._not_found()
            target = root.joinpath(*segments).resolve()
            if not target.is_relative_to(root):
                return self._not_found()
            if target.is_dir():
                if not urlsplit(self.path).path.endswith("/"):
                    location = "/" + "/".join(segments) + "/"
                    return self._send(
                        HTTPStatus.MOVED_PERMANENTLY, b"", "text/plain", location=location
                    )
                target = target / INDEX
            content_type = SERVED.get(target.suffix)
            if content_type is None or not target.is_file():
                return self._not_found()
            self._send(HTTPStatus.OK, target.read_bytes(), content_type)

        def do_POST(self) -> None:
            segments = self._segments()
            number = (
                _small_int(segments[0], SEGMENT_DIGITS)
                if len(segments) == 2 and segments[1] == ANSWER
                else None
            )
            item = sitting.item(number) if number is not None else None
            if item is None:
                return self._not_found()
            length = self.headers.get("Content-Length", "")
            size = _small_int(length, LENGTH_DIGITS)
            if not length.isdigit():
                return self._page(
                    HTTPStatus.LENGTH_REQUIRED, "The form had no length", [self._back(item)]
                )
            if size is None or size > BODY_LIMIT:
                return self._page(
                    HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "The form is too large", [self._back(item)]
                )
            try:
                body = self.rfile.read(size).decode(ENCODING)
            except UnicodeDecodeError:
                return self._page(
                    HTTPStatus.BAD_REQUEST, "The form is not text", [self._back(item)]
                )
            fields = parse_qs(body, keep_blank_values=True)
            parse = parse_score_form if sitting.kind == "score" else parse_pair_form
            parsed = parse(fields)
            if isinstance(parsed, list):
                problems = "".join(f"<li>{_escape(problem)}</li>" for problem in parsed)
                return self._page(
                    HTTPStatus.BAD_REQUEST,
                    "Not saved",
                    [f"<ul>{problems}</ul>", self._back(item)],
                )
            write_answer(sitting, item, parsed)
            answered = answered_ids(sitting.directory)
            done = sum(1 for each in sitting.items if each.id in answered)
            following = next_unanswered(sitting, item.item)
            onward = (
                f'<a href="/{following.item}/">next unanswered: {following.item}</a>'
                if following
                else '<a href="/">all answered; back to the list</a>'
            )
            self._page(
                HTTPStatus.OK,
                "Saved",
                [
                    f"<p>{done} of {len(sitting.items)} answered.</p>",
                    f"<p>{onward}</p>",
                    f'<p><a href="/{item.item}/">back to {item.item}</a></p>',
                ],
            )

        def _back(self, item: SittingItem) -> str:
            return f'<p><a href="/{item.item}/">back to {item.item}</a></p>'

        def _refuse(self) -> None:
            self._page(HTTPStatus.METHOD_NOT_ALLOWED, "Not allowed", ['<p><a href="/">all</a></p>'])

        do_HEAD = _refuse
        do_PUT = _refuse
        do_DELETE = _refuse
        do_PATCH = _refuse
        do_OPTIONS = _refuse

    return ThreadingHTTPServer((host, port), Handler)


def usage(message: str) -> int:
    print(message, file=sys.stderr)
    return USAGE_EXIT


def pages_refusal(sitting: Sitting, pages_dir: Path) -> str | None:
    marker = pages_dir / PAGES_MARKER
    if not marker.is_file():
        return f"{pages_dir} holds no pages for this sitting; run pages first"
    if marker.read_text(encoding=ENCODING).strip() != sitting.token:
        return (
            f"{pages_dir} holds the pages of another sitting named {sitting.name}; run pages "
            "again for this one"
        )
    return None


def parse_arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="benchmarks.compare serve",
        description="Serve one sitting's pages and write the owner's answers into its directory.",
    )
    parser.add_argument("sitting_dir", type=Path, help="the directory holding sitting.json")
    parser.add_argument("--pages-root", type=Path, default=PAGES_ROOT)
    parser.add_argument(
        "--host",
        default=DEFAULT_HOST,
        help=f"listen address (default: {DEFAULT_HOST}); pass a tailnet host for private access",
    )
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    arguments = parse_arguments(argv)
    try:
        sitting = read_sitting(arguments.sitting_dir.expanduser().resolve())
    except SittingUnreadable as unreadable:
        return usage(str(unreadable))
    pages_dir = arguments.pages_root.expanduser().resolve() / sitting.name
    refusal = pages_refusal(sitting, pages_dir)
    if refusal:
        return usage(refusal)
    try:
        server = make_server(sitting, pages_dir, arguments.host, arguments.port)
    except OSError as failed:
        return usage(f"cannot listen on {arguments.host}:{arguments.port}: {failed}")
    port = server.server_address[1]
    host = socket.gethostname() if arguments.host in {"", "0.0.0.0"} else arguments.host
    print(f"serving {sitting.kind} sitting {sitting.name} at http://{host}:{port}/")
    print(f"answers: {answers_dir(sitting.directory)}")
    print("Ctrl-C ends the sitting", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        return INTERRUPTED_EXIT
    finally:
        server.server_close()
    return 0
