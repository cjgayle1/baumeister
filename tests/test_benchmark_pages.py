"""The owner's pages in `benchmarks/pages.py` and the sitting server in `benchmarks/sitting.py`.

The stored results are the judge tests' (`Results`): real `final.schem` files from fixture runs,
so `gather` runs the real `query` and `lint`, with sentinels planted in every file the pages must
never show. The server runs in-process on an ephemeral port and is driven with `http.client`,
which sends the request path as written, so traversal attempts reach the handler unnormalised.
"""

from __future__ import annotations

import html
import http.client
import json
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Final
from urllib.parse import urlencode

import pytest

from benchmarks.compare import main as compare_main
from benchmarks.judge import LINES, Evidence, gather, read_anchors
from benchmarks.manifest import read_result
from benchmarks.owner import (
    Sitting,
    pairwise_sitting_dir,
    read_sitting,
    score_sitting_dir,
)
from benchmarks.pages import PAGES_MARKER, cut_anchors
from benchmarks.sitting import make_server, parse_arguments
from tests.test_benchmark_judge import (
    ARM_NAME,
    FORBIDDEN,
    RENDER_NAMES,
    SET_NAME,
    Results,
    RunFactory,
)

SECOND_SET: Final = "2026-10-01-set-sentinel-lemur"
SECOND_ARM: Final = "arm-sentinel-quagga"
PROMPTS: Final = (("alpha", "alpha hut"), ("beta", "beta barn"), ("gamma", "gamma mill"))
KEYS: Final = [key for key, _ in LINES]
NEVER: Final = (
    *FORBIDDEN,
    SECOND_SET,
    SECOND_ARM,
    *(f"20260924-104501-{prompt_id}" for prompt_id, _ in PROMPTS),
)


@dataclass
class Bench:
    root: Path

    @property
    def results_root(self) -> Path:
        return self.root / "results"

    @property
    def pages_root(self) -> Path:
        return self.root / "pages"

    def set_dir(self, name: str) -> Path:
        return self.results_root / name

    def pages(self, *argv: str) -> int:
        return compare_main(
            [
                "pages",
                *argv,
                "--results-root",
                str(self.results_root),
                "--pages-root",
                str(self.pages_root),
            ]
        )

    def score(self, sitting: str = "cal", only: str = "alpha,beta") -> int:
        return self.pages(
            "score", str(self.set_dir(SET_NAME)), "--only", only, "--sitting", sitting
        )

    def pair(self, sitting: str = "gate", *extra: str) -> int:
        return self.pages(
            "pairwise",
            str(self.set_dir(SET_NAME)),
            str(self.set_dir(SECOND_SET)),
            "--sitting",
            sitting,
            *extra,
        )

    def score_dir(self, sitting: str = "cal") -> Path:
        return score_sitting_dir(self.results_root, SET_NAME, sitting)

    def pair_dir(self, sitting: str = "gate") -> Path:
        return pairwise_sitting_dir(self.results_root, SET_NAME, SECOND_SET, sitting)


@pytest.fixture
def bench(tmp_path: Path, run_directory: RunFactory) -> Bench:
    results = Results(tmp_path, run_directory)
    bench = Bench(tmp_path)
    for set_name, arm, tag in ((SET_NAME, ARM_NAME, "ONE"), (SECOND_SET, SECOND_ARM, "TWO")):
        for index, (prompt_id, prompt) in enumerate(PROMPTS, start=1):
            status = "no-run" if (set_name, prompt_id) == (SECOND_SET, "gamma") else "delivered"
            result = results.add(
                bench.set_dir(set_name), index, prompt_id, prompt, status=status, arm=arm
            )
            renders = result / "run" / "iter_01" / "renders"
            for name in RENDER_NAMES if status == "delivered" else ():
                (renders / name).write_bytes(
                    b"\x89PNG side " + f"{tag} {prompt_id} {name}".encode()
                )
    return bench


def every_file(directory: Path) -> list[Path]:
    return sorted(path for path in directory.rglob("*") if path.is_file())


def test_the_pages_hold_no_blueprint_no_set_no_arm_no_run_and_no_key(bench: Bench) -> None:
    assert bench.score() == 0
    assert bench.pair("gate", "--seed", "1") == 0
    for name in ("cal", "gate"):
        pages = bench.pages_root / name
        files = every_file(pages)
        assert files
        for path in files:
            assert path.name == PAGES_MARKER or path.suffix in (".html", ".png"), path
            data = path.read_bytes()
            for never in NEVER:
                assert never.encode() not in data, (never, path)
        assert not list(pages.rglob("sitting.json"))
        assert not list(pages.rglob("*.json"))
        page = (pages / "1" / "index.html").read_text(encoding="utf-8")
        for word in ("<script", "http://", "https://", "onclick", "onload"):
            assert word not in page, (word, name)


def test_the_scoring_page_shows_the_judges_evidence_and_eight_lines(bench: Bench) -> None:
    assert bench.score() == 0
    record = read_sitting(bench.score_dir())
    assert [item.id for item in record.items] == ["alpha", "beta"]
    assert record.kind == "score"
    assert record.anchors_sha256 == read_anchors().sha256
    page = (bench.pages_root / "cal" / "1" / "index.html").read_text(encoding="utf-8")
    assert "Build 1 of 2" in page
    assert "alpha hut" in page
    for name in RENDER_NAMES:
        assert f'<img src="{name}"' in page
        assert (bench.pages_root / "cal" / "1" / name).read_bytes().startswith(b"\x89PNG side ONE")
    result = read_result(bench.set_dir(SET_NAME) / "alpha")
    assert result is not None
    evidence = gather(result)
    assert isinstance(evidence, Evidence)
    for _, text in evidence.texts:
        assert html.escape(text) in page
    for heading in ("query stats", "query plan, level 1", "lint"):
        assert f"<summary>{heading}</summary>" in page
    legends = [page.index(f"<legend>{html.escape(title)}</legend>") for _, title in LINES]
    assert legends == sorted(legends)
    for key in KEYS:
        for score in range(1, 6):
            assert f'name="{key}" value="{score}"' in page
    _, by_line = cut_anchors(read_anchors())
    for key in KEYS:
        assert html.escape(by_line[key]) in page
    assert 'action="/1/answer"' in page
    index = (bench.pages_root / "cal" / "index.html").read_text(encoding="utf-8")
    assert '<a href="/2/">2. beta barn</a>' in index


def test_a_scoring_build_without_renders_is_refused_naming_the_gitignore(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    for render in (bench.set_dir(SET_NAME) / "beta" / "run" / "iter_01" / "renders").glob("*.png"):
        render.unlink()
    assert bench.score() == 2
    error = capsys.readouterr().err
    assert "beta" in error
    assert "gitignored" in error
    assert not bench.score_dir().exists()
    assert not (bench.pages_root / "cal").exists()


def test_the_pairwise_key_says_which_build_each_side_shows(bench: Bench) -> None:
    assert bench.pair("gate", "--seed", "5") == 0
    record = read_sitting(bench.pair_dir())
    assert record.seed == 5
    assert [item.id for item in record.items] == ["alpha", "beta"]
    assert [prompt_id for prompt_id, _ in record.skipped] == ["gamma"]
    assert not (bench.pages_root / "gate" / "3").exists()
    tags = {SET_NAME: b"ONE", SECOND_SET: b"TWO"}
    for item in record.items:
        folder = bench.pages_root / "gate" / str(item.item)
        for pick in ("left", "right"):
            shown = (folder / pick / RENDER_NAMES[0]).read_bytes()
            assert shown.startswith(b"\x89PNG side " + tags[item.on(pick).set])
        page = (folder / "index.html").read_text(encoding="utf-8")
        assert f"Pair {item.item} of 2" in page
        assert 'name="pick" value="left"' in page
        assert 'name="pick" value="right"' in page
        assert f'src="left/{RENDER_NAMES[0]}"' in page


def test_the_left_sides_are_really_drawn(bench: Bench) -> None:
    layouts: set[tuple[str | None, ...]] = set()
    for seed in range(10):
        assert bench.pair(f"seed-{seed}", "--seed", str(seed)) == 0
        record = read_sitting(bench.pair_dir(f"seed-{seed}"))
        layouts.add(tuple(item.left for item in record.items))
    assert len(layouts) >= 2


def test_a_sitting_is_fixed_once_written(bench: Bench, capsys: pytest.CaptureFixture[str]) -> None:
    assert bench.pair("gate", "--seed", "4") == 0
    record_path = bench.pair_dir() / "sitting.json"
    record = record_path.read_bytes()
    page = bench.pages_root / "gate" / "1" / "index.html"
    page.unlink()
    assert bench.pair("gate") == 0
    assert record_path.read_bytes() == record
    assert page.is_file()
    before = {path: path.read_bytes() for path in every_file(bench.pages_root)}
    capsys.readouterr()
    assert bench.pair("gate", "--seed", "9") == 2
    assert "seed" in capsys.readouterr().err
    assert bench.pair("gate", "--only", "alpha") == 2
    assert "ids" in capsys.readouterr().err
    assert (
        bench.pages("score", str(bench.set_dir(SECOND_SET)), "--only", "alpha", "--sitting", "gate")
        == 2
    )
    assert "another sitting" in capsys.readouterr().err
    assert record_path.read_bytes() == record
    assert not score_sitting_dir(bench.results_root, SECOND_SET, "gate").exists()
    assert {path: path.read_bytes() for path in every_file(bench.pages_root)} == before


def test_a_foreign_pages_directory_is_refused(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    foreign = bench.pages_root / "cal"
    foreign.mkdir(parents=True)
    (foreign / "notes.txt").write_text("mine", encoding="utf-8")
    assert bench.score() == 2
    assert "marker" in capsys.readouterr().err
    assert (foreign / "notes.txt").read_text(encoding="utf-8") == "mine"
    assert not bench.score_dir().exists()


@dataclass
class Served:
    port: int
    sitting: Sitting

    def request(
        self,
        method: str,
        path: str,
        body: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, str, bytes]:
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            return response.status, response.getheader("Content-Type", ""), response.read()
        finally:
            connection.close()

    def post(self, path: str, fields: dict[str, str]) -> tuple[int, str, bytes]:
        return self.request(
            "POST",
            path,
            urlencode(fields).encode(),
            {"Content-Type": "application/x-www-form-urlencoded"},
        )


def serve(sitting_dir: Path, pages_dir: Path) -> Iterator[Served]:
    sitting = read_sitting(sitting_dir)
    server = make_server(sitting, pages_dir, "127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield Served(server.server_address[1], sitting)
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.fixture
def scoring(bench: Bench) -> Iterator[Served]:
    assert bench.score() == 0
    (bench.pages_root / "sitting.json").write_text("DECOY", encoding="utf-8")
    (bench.pages_root / "cal" / "notes.txt").write_text("DECOY", encoding="utf-8")
    yield from serve(bench.score_dir(), bench.pages_root / "cal")


def scores(**overrides: str) -> dict[str, str]:
    return {**dict.fromkeys(KEYS, "3"), **overrides}


def test_serve_defaults_to_loopback_and_accepts_an_explicit_host() -> None:
    assert parse_arguments(["sitting"]).host == "127.0.0.1"
    assert parse_arguments(["sitting", "--host", "sitting.test"]).host == "sitting.test"


def test_the_server_serves_the_pages_and_the_renders(scoring: Served) -> None:
    status, kind, body = scoring.request("GET", "/")
    assert (status, kind) == (200, "text/html; charset=utf-8")
    assert b"Scoring sitting" in body
    assert scoring.request("GET", "/1/")[:2] == (200, "text/html; charset=utf-8")
    assert scoring.request("GET", "/1")[0] == 301
    status, kind, body = scoring.request("GET", f"/1/{RENDER_NAMES[0]}")
    assert (status, kind) == (200, "image/png")
    assert body.startswith(b"\x89PNG")


@pytest.mark.parametrize(
    "path",
    [
        "/sitting.json",
        "/../sitting.json",
        "/%2e%2e/sitting.json",
        "/1/../../sitting.json",
        f"/{PAGES_MARKER}",
        "/notes.txt",
        "/missing.html",
        "/answers/alpha.json",
        "/../../results",
    ],
)
def test_the_server_serves_nothing_else(scoring: Served, path: str) -> None:
    status, _, body = scoring.request("GET", path)
    assert status == 404
    assert b"DECOY" not in body


def test_a_valid_score_is_written_whole(scoring: Served) -> None:
    status, _, body = scoring.post("/1/answer", scores(roof="5", **{"roof-note": "steep"}))
    assert status == 200
    assert b"1 of 2 answered" in body
    assert b'href="/2/"' in body
    path = scoring.sitting.directory / "answers" / "alpha.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    assert (record["kind"], record["sitting"], record["item"], record["id"]) == (
        "score",
        "cal",
        1,
        "alpha",
    )
    assert record["set"] == SET_NAME
    assert (
        record["build"]["schematic_sha256"]
        == scoring.sitting.items[0].builds["build"].schematic_sha256
    )
    assert record["anchors"]["sha256"] == read_anchors().sha256
    assert record["scores"]["roof"] == {"score": 5, "note": "steep"}
    assert record["scores"]["massing"] == {"score": 3, "note": None}
    status, _, body = scoring.post("/2/answer", scores())
    assert status == 200
    assert b"2 of 2 answered" in body
    assert b"all answered" in body


def test_an_invalid_score_is_refused_and_writes_nothing(scoring: Served) -> None:
    fields = scores()
    del fields["roof"]
    status, _, body = scoring.post("/1/answer", fields)
    assert status == 400
    assert b"Roof: choose a score from 1 to 5" in body
    assert scoring.post("/9/answer", scores())[0] == 404
    assert scoring.post("/answer", scores())[0] == 404
    assert scoring.request("PUT", "/1/answer", b"")[0] == 405
    assert not (scoring.sitting.directory / "answers").exists()


def test_an_oversized_body_is_refused(scoring: Served) -> None:
    connection = http.client.HTTPConnection("127.0.0.1", scoring.port, timeout=10)
    try:
        connection.putrequest("POST", "/1/answer")
        connection.putheader("Content-Length", str(64 * 1024 + 1))
        connection.endheaders()
        assert connection.getresponse().status == 413
    finally:
        connection.close()
    assert not (scoring.sitting.directory / "answers").exists()


def test_a_pairwise_pick_is_written_as_the_owner_made_it(bench: Bench) -> None:
    assert bench.pair("gate", "--seed", "2") == 0
    for served in serve(bench.pair_dir(), bench.pages_root / "gate"):
        assert served.post("/1/answer", {"pick": "tie"})[0] == 400
        assert served.post("/1/answer", {"pick": "left", "note": ""})[0] == 200
        path = served.sitting.directory / "answers" / "alpha.json"
        text = path.read_text(encoding="utf-8")
        assert json.loads(text)["pick"] == "left"
        assert SET_NAME not in text
        assert SECOND_SET not in text


def test_serve_refuses_pages_of_another_sitting(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    assert bench.score() == 0
    (bench.pages_root / "cal" / PAGES_MARKER).write_text("0" * 32 + "\n", encoding="utf-8")
    argv = ["serve", str(bench.score_dir()), "--pages-root", str(bench.pages_root), "--port", "0"]
    assert compare_main(argv) == 2
    assert "another sitting" in capsys.readouterr().err
    (bench.pages_root / "cal" / PAGES_MARKER).unlink()
    assert compare_main(argv) == 2


def test_a_huge_item_number_is_an_unknown_item(scoring: Served) -> None:
    status, _, body = scoring.request(
        "POST",
        "/" + "9" * 5000 + "/answer",
        urlencode(scores()).encode(),
        {"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert status == 404
    assert b"Not found" in body
    assert not (scoring.sitting.directory / "answers").exists()


def test_an_absurd_content_length_is_refused(scoring: Served) -> None:
    connection = http.client.HTTPConnection("127.0.0.1", scoring.port, timeout=10)
    try:
        connection.putrequest("POST", "/1/answer")
        connection.putheader("Content-Length", "9" * 5000)
        connection.endheaders()
        assert connection.getresponse().status == 413
    finally:
        connection.close()
    assert not (scoring.sitting.directory / "answers").exists()
