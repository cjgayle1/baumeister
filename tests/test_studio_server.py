import json
import shutil
import socket
from collections.abc import Generator, Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from contextlib import AbstractContextManager, contextmanager
from datetime import datetime, timedelta
from fcntl import LOCK_EX, LOCK_NB, LOCK_UN, flock
from hashlib import sha256
from http.client import HTTPConnection
from pathlib import Path
from sqlite3 import Row
from threading import Event, Thread, current_thread
from time import monotonic, sleep
from typing import Any, NamedTuple, cast
from urllib.parse import quote, urlencode, urlsplit
from uuid import uuid4

import pytest
from typer.testing import CliRunner

from baumeister.assets.cache import default_cache
from baumeister.cli import app
from baumeister.drop import DROP
from baumeister.run import MANIFEST_NAME, read_manifest
from baumeister.schematic.nbt import ByteArray, Compound, Short, dump, load
from baumeister.schematic.reader import read_schematic
from baumeister.studio import MARKS_NAME, ROOTS_NAME, Marks, read_marks, register_root
from baumeister.studio import catalog as studio_catalog
from baumeister.studio import index as studio_index
from baumeister.studio import locks as studio_locks
from baumeister.studio import picks as studio_picks
from baumeister.studio import server as studio_server
from baumeister.studio.catalog import run_id, run_snapshot
from baumeister.studio.index import INDEX_NAME, RootContents, rebuild
from baumeister.studio.picks import PICKS_LOCK, PICKS_NAME, record_pick
from baumeister.studio.server import BODY_LIMIT, MARK_NOTE_LIMIT, StudioServer
from studio_tree import (
    ALPHA,
    ALPHA_ARM,
    BETA,
    FIXTURES,
    HUT_MARKS,
    JUDGE_LABEL,
    JUDGED_ID,
    LINES,
    SCORES,
    StudioTree,
    write_viewer_assets,
)


class Response(NamedTuple):
    status: int
    headers: dict[str, str]
    body: bytes

    def json(self) -> Any:
        return json.loads(self.body)


class Client:
    def __init__(self, server: StudioServer) -> None:
        self.server = server
        self.port = server.server_port

    def request(
        self,
        method: str,
        url: str,
        body: object = None,
        *,
        content_type: str = "application/json",
        headers: Mapping[str, str] | None = None,
    ) -> Response:
        request_headers = {"Content-Type": content_type} if body is not None else {}
        request_headers.update(headers or {})
        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            connection.request(
                method,
                url,
                json.dumps(body).encode() if body is not None else None,
                request_headers,
            )
            response = connection.getresponse()
            return Response(response.status, dict(response.getheaders()), response.read())
        finally:
            connection.close()

    def get(self, url: str) -> Response:
        return self.request("GET", url)


@pytest.fixture
def client(studio_data: Path, studio_tree: StudioTree, tmp_path: Path) -> Iterator[Client]:
    with _serve(studio_data, studio_tree, tmp_path) as running:
        yield running


@contextmanager
def _serve(
    studio_data: Path,
    studio_tree: StudioTree,
    tmp_path: Path,
    *,
    refresh_seconds: float = 30,
    allow_hosts: tuple[str, ...] = (),
) -> Generator[Client]:
    for root in studio_tree.roots:
        register_root(root)
    with StudioServer(
        studio_data,
        port=0,
        allow_hosts=allow_hosts,
        page_directory=tmp_path / "web",
        refresh_seconds=refresh_seconds,
    ) as server:
        assert server.server_address == ("127.0.0.1", server.server_port)
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield Client(server)
        finally:
            server.shutdown()
            thread.join()


def _url(run: Path) -> str:
    return f"/api/runs/{run_id(str(run))}"


def _marks() -> dict[str, object]:
    return {"favorite": True, "tags": [" stone ", "roof", "stone", ""], "note": "Éclair"}


def _pick(left: Path, right: Path, verdict: str = "tie") -> dict[str, object]:
    return {
        "left": _pick_side(left),
        "right": _pick_side(right),
        "verdict": verdict,
        "note": "roof",
        "idempotency_key": str(uuid4()),
    }


def _pick_side(run: Path) -> dict[str, str]:
    snapshot = run_snapshot(run)
    assert snapshot is not None
    return {"id": run_id(str(run)), "fingerprint": snapshot.fingerprint}


def test_hosts_and_write_origins(client: Client, studio_tree: StudioTree) -> None:
    short = socket.gethostname().partition(".")[0]
    for host in (
        "127.0.0.1",
        "192.0.2.4:9000",
        "[2001:db8::1]:9001",
        "LOCALHOST",
        short,
        f"{short}.my-tailnet.ts.net",
        f"{short}.team.my-tailnet.ts.net:9002",
    ):
        assert client.request("GET", "/api/runs", headers={"Host": host}).status == 200
    for host in (
        "evil.example",
        f"{short}.my-tailnet.ts.net.example",
        f"other-{short}.my-tailnet.ts.net",
        "[localhost]",
        "localhost@evil.example",
    ):
        response = client.request("GET", "/api/runs", headers={"Host": host})
        assert response.status == 403
        assert response.headers["Content-Type"] == "text/plain; charset=utf-8"
        assert response.body == b"Host is not allowed\n"

    marks_url = f"{_url(studio_tree.cottage)}/marks"
    assert (
        client.request("PUT", marks_url, _marks(), headers={"Host": "evil.example"}).status == 403
    )
    host = "localhost:8765"
    for origin in ("http://evil.example:8765", "http://localhost:8766", "null"):
        response = client.request(
            "PUT", marks_url, _marks(), headers={"Host": host, "Origin": origin}
        )
        assert response.status == 403
        assert response.body == b"Origin does not match Host\n"
    response = client.request(
        "POST",
        "/api/picks",
        _pick(studio_tree.hut, studio_tree.cottage),
        headers={"Host": host, "Origin": "http://localhost:8766"},
    )
    assert response.status == 403
    assert not (studio_tree.cottage / MARKS_NAME).exists()
    assert client.get("/api/picks").json()["picks"] == []
    assert client.request("PUT", marks_url, _marks(), headers={"Host": host}).status == 200
    assert (
        client.request(
            "PUT", marks_url, _marks(), headers={"Host": host, "Origin": f"http://{host}"}
        ).status
        == 200
    )


def test_named_host_exceptions(studio_data: Path, studio_tree: StudioTree, tmp_path: Path) -> None:
    hosts = ("studio.example", "builds.example")
    with _serve(studio_data, studio_tree, tmp_path, allow_hosts=hosts) as client:
        for host in hosts:
            assert (
                client.request("GET", "/api/runs", headers={"Host": f"{host}:2020"}).status == 200
            )
        assert client.request("GET", "/api/runs", headers={"Host": "other.example"}).status == 403


def test_gallery_filters_and_collections(client: Client, studio_tree: StudioTree) -> None:
    gallery = client.get("/api/runs")
    assert gallery.status == 200
    assert gallery.headers["Content-Type"] == "application/json"
    runs = gallery.json()["runs"]
    assert len(runs) == studio_tree.run_count
    hut = next(run for run in runs if run["path"] == str(studio_tree.hut))
    assert hut["id"] == run_id(str(studio_tree.hut))
    assert hut["fingerprint"] == client.get(_url(studio_tree.hut)).json()["fingerprint"]
    assert hut["prompt"] == "hut.py"
    renders = f"{_url(studio_tree.hut)}/files/iter_01/renders"
    version = f"?v={hut['fingerprint']}"
    assert hut["preview"] == f"{renders}/iso_045.png{version}"
    assert hut["cover"] == hut["preview"]
    assert hut["tags"] == list(HUT_MARKS.tags)
    assert hut["favorite"] is True
    lint = json.loads((studio_tree.hut / "iter_01/lint.json").read_bytes())
    assert type(hut["lint_clean"]) is int and hut["lint_clean"] == lint["clean"]
    assert hut["lint_total"] == len(lint["checks"])
    assert hut["rotations"] == [
        f"{renders}/iso_{angle}.png{version}" for angle in ("045", "135", "225", "315")
    ]
    assert hut["note"] == HUT_MARKS.note
    cases: list[tuple[Mapping[str, str], set[str]]] = [
        ({"collection": str(studio_tree.alpha)}, {str(path) for path in studio_tree.alpha_runs}),
        ({"set": ALPHA}, {str(path) for path in studio_tree.alpha_runs}),
        ({"arm": ALPHA_ARM}, {str(path) for path in studio_tree.alpha_runs}),
        ({"arm": ALPHA_ARM, "prompt_id": JUDGED_ID}, {str(studio_tree.judged)}),
        ({"tag": "moss", "favorite": "true"}, {str(studio_tree.hut)}),
        ({"favorite": "false"}, {run["path"] for run in runs if run != hut}),
        ({"tag": "moss", "favorite": "false"}, set()),
        ({"style": "missing"}, set()),
        (
            {"harness": hut["harness"], "drop": hut["drop_name"], "tag": "roof"},
            {str(studio_tree.hut)},
        ),
    ]
    for filters, expected in cases:
        response = client.get(f"/api/runs?{urlencode(filters)}")
        assert response.status == 200
        assert {run["path"] for run in response.json()["runs"]} == expected
    for query in ("favorite=yes", "tag=a&tag=b", "unknown=x"):
        assert client.get(f"/api/runs?{query}").status == 400

    collections = client.get("/api/collections")
    assert collections.status == 200
    assert collections.json() == {
        "collections": [
            {
                "path": str(studio_tree.beta),
                "root": str(studio_tree.results),
                "name": BETA,
                "run_count": 1,
            },
            {
                "path": str(studio_tree.alpha),
                "root": str(studio_tree.results),
                "name": ALPHA,
                "run_count": 2,
            },
        ]
    }


def test_run_detail_and_each_file_kind(client: Client, studio_tree: StudioTree) -> None:
    run = studio_tree.judged
    shutil.copytree(run / "iter_01", run / "iter_02")
    manifest = run / "manifest.json"
    data = json.loads(manifest.read_bytes())
    data["iterations"].insert(0, {"index": 2, "directory": "iter_02"})
    manifest.write_text(json.dumps(data), encoding="utf-8")
    url = _url(run)
    response = client.get(url)
    assert response.status == 200
    detail = response.json()
    assert detail["set"] == ALPHA
    assert detail["prompt_id"] == JUDGED_ID
    assert detail["seed_text"] == str(detail["seed"])
    assert detail["judge_scores"] == [
        {
            "label": JUDGE_LABEL,
            "line": line,
            "score": score,
            "reason": f"the {line} line, scored {score}",
        }
        for line, score in zip(LINES, SCORES, strict=True)
    ]
    assert [row["index"] for row in detail["iterations"]] == [1, 2]
    first = detail["iterations"][0]
    version = f"?v={detail['fingerprint']}"
    assert first["renders"] == [
        {"name": path.name, "url": f"{url}/files/iter_01/renders/{path.name}{version}"}
        for path in sorted((run / "iter_01/renders").glob("*.png"))
    ]
    assert first["renders"]
    assert detail["schematic"] == f"{url}/files/final.schem{version}"
    for link, path, mime in (
        (first["renders"][0]["url"], f"iter_01/renders/{first['renders'][0]['name']}", "image/png"),
        (first["blueprint"], "iter_01/blueprint.py", "text/plain; charset=utf-8"),
        (first["lint"], "iter_01/lint.json", "application/json"),
        (detail["schematic"], "final.schem", "application/octet-stream"),
    ):
        file = client.get(link)
        assert file.status == 200
        assert file.body == (run / path).read_bytes()
        assert file.headers["Content-Type"] == mime
        assert file.headers["X-Content-Type-Options"] == "nosniff"
        if path == "final.schem":
            assert file.headers["Content-Disposition"] == 'attachment; filename="final.schem"'
            head = client.request("HEAD", link)
            assert head.status == 200
            assert head.headers["Content-Length"] == str(len(file.body))
            assert head.body == b""

    (run / "iter_02/lint.json").unlink()
    assert client.get(url).json()["iterations"][1]["lint"] is None
    assert client.get(f"{url}/files/iter_02/lint.json").status == 404
    for endpoint in ("/api/missing", "/api/runs/unknown", f"{url}/missing"):
        assert client.get(endpoint).status == 404


def test_a_remix_links_to_its_parent_across_moves_and_deletion(
    client: Client, studio_tree: StudioTree, studio_data: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    parent = studio_tree.judged
    parent_manifest = parent / MANIFEST_NAME
    parent_prompt = read_manifest(parent_manifest).prompt
    parent_fingerprint = sha256(parent_manifest.read_bytes()).hexdigest()
    child_prompt = "Add moss to the walls"
    index = studio_data / INDEX_NAME
    monkeypatch.chdir(studio_tree.root)
    result = CliRunner().invoke(
        app,
        [
            "build",
            str(FIXTURES / "hut.py"),
            "--runs",
            str(studio_tree.plain_b),
            "--parent",
            str(parent.relative_to(studio_tree.root)),
            "--prompt",
            child_prompt,
        ],
    )
    assert result.exit_code == 0, result.output
    child = Path(result.stdout.splitlines()[0])
    manifest = json.loads((child / MANIFEST_NAME).read_bytes())
    assert manifest["parent"] == str(parent)
    assert manifest["parent_fingerprint"] == parent_fingerprint
    assert manifest["parent_prompt"] == parent_prompt
    child_link = {"id": run_id(str(child)), "prompt": child_prompt}

    rebuild(studio_tree.roots, index)
    detail = client.get(_url(child)).json()
    assert detail["parent_run"] == {
        "id": run_id(str(parent)),
        "prompt": parent_prompt,
        "exists": True,
    }
    assert detail["children"] == []
    assert client.get(_url(parent)).json()["children"] == [child_link]

    render = parent / "iter_01/renders/iso_045.png"
    render.write_bytes(render.read_bytes() + b"\n")
    moved = studio_tree.plain_a / 'Moved "parent"'
    parent.rename(moved)
    shutil.copytree(studio_tree.hut, parent)
    rebuild(studio_tree.roots, index)
    assert client.get(_url(parent)).json()["children"] == []
    detail = client.get(_url(moved)).json()
    assert detail["parent_run"] is None
    assert detail["children"] == [child_link]
    assert detail["remix_command"] == (
        f"Use the Baumeister skill to remix the run at {json.dumps(str(moved))}. "
        "Apply this change: <your change>"
    )
    assert detail["remix_unavailable"] is None
    assert client.get(_url(child)).json()["parent_run"] == {
        "id": run_id(str(moved)),
        "prompt": parent_prompt,
        "exists": True,
    }

    duplicate = studio_tree.plain_b / "duplicate-parent"
    shutil.copytree(moved, duplicate)
    rebuild(studio_tree.roots, index)
    gone = {"id": run_id(str(parent)), "prompt": parent_prompt, "exists": False}
    assert client.get(_url(child)).json()["parent_run"] == gone
    assert client.get(_url(moved)).json()["children"] == []
    assert client.get(_url(duplicate)).json()["children"] == []

    shutil.rmtree(moved)
    shutil.rmtree(duplicate)
    shutil.rmtree(parent)
    rebuild(studio_tree.roots, index)
    assert client.get(_url(parent)).status == 404
    response = client.get(_url(child))
    assert response.status == 200
    assert response.json()["parent_run"] == gone


@pytest.mark.parametrize("cycle_size", [1, 2, 3], ids=["self-reference", "pair", "chain"])
def test_run_detail_drops_parent_cycles(
    client: Client, studio_tree: StudioTree, studio_data: Path, cycle_size: int
) -> None:
    runs = (studio_tree.hut, studio_tree.cottage, studio_tree.judged)[:cycle_size]
    for run, parent in zip(runs, (*runs[1:], runs[0]), strict=True):
        path = run / MANIFEST_NAME
        payload = json.loads(path.read_bytes())
        payload["parent"] = str(parent)
        path.write_text(json.dumps(payload), encoding="utf-8")
    rebuild(studio_tree.roots, studio_data / INDEX_NAME)

    for run in runs:
        response = client.get(_url(run))
        assert response.status == 200
        detail = response.json()
        assert detail["parent_run"] is None
        assert detail["children"] == []


@pytest.mark.parametrize("iterations", [[], [{"index": 2, "directory": "iter_02"}]])
def test_run_without_a_readable_latest_blueprint_cannot_be_remixed(
    client: Client, studio_tree: StudioTree, iterations: list[dict[str, object]]
) -> None:
    run = studio_tree.hut
    path = run / MANIFEST_NAME
    payload = json.loads(path.read_bytes())
    assert payload["schema"] == 1
    if iterations:
        (run / "iter_02").mkdir()
    payload["iterations"] = [*payload["iterations"], *iterations] if iterations else []
    path.write_text(json.dumps(payload), encoding="utf-8")

    response = client.get(_url(run))

    assert response.status == 200
    detail = response.json()
    assert detail["remix_command"] is None
    assert detail["remix_unavailable"] == "No readable blueprint in the latest iteration."


def test_gallery_rotations_only_list_files_from_the_latest_iteration(
    client: Client, studio_tree: StudioTree, studio_data: Path
) -> None:
    run = studio_tree.hut
    shutil.copytree(run / "iter_01", run / "iter_02")
    renders = run / "iter_02/renders"
    (renders / "iso_135.png").unlink()
    (renders / "iso_315.png").unlink()
    (renders / "iso_315.png").symlink_to(run / "iter_01/renders/iso_315.png")
    manifest = run / MANIFEST_NAME
    data = json.loads(manifest.read_bytes())
    data["iterations"].insert(0, {"index": 2, "directory": "iter_02"})
    manifest.write_text(json.dumps(data), encoding="utf-8")
    rebuild(studio_tree.roots, studio_data / INDEX_NAME)

    hut = client.get("/api/runs?tag=moss").json()["runs"][0]
    version = f"?v={hut['fingerprint']}"
    assert hut["rotations"] == [
        f"{_url(run)}/files/iter_02/renders/iso_{angle}.png{version}" for angle in ("045", "225")
    ]


def test_cover_falls_back_to_the_first_available_view(
    client: Client, studio_tree: StudioTree
) -> None:
    run = studio_tree.hut
    renders = run / "iter_01/renders"
    (renders / "iso_045.png").unlink()
    hut = client.get("/api/runs?tag=moss").json()["runs"][0]
    assert hut["preview"] is None
    assert hut["cover"] == hut["rotations"][0]
    assert urlsplit(str(hut["cover"])).path.endswith("/iso_135.png")

    for name in ("iso_135.png", "iso_225.png", "iso_315.png"):
        (renders / name).unlink()
    shutil.copyfile(renders / "top.png", renders / "iso_090.png")
    hut = client.get("/api/runs?tag=moss").json()["runs"][0]
    assert hut["rotations"] == []
    assert urlsplit(str(hut["cover"])).path.endswith("/iso_090.png")
    detail = client.get(_url(run)).json()
    assert detail["iterations"][0]["cover"] == hut["cover"]


def test_file_routes_refuse_paths_outside_the_artifact_list(
    client: Client, studio_tree: StudioTree, tmp_path: Path
) -> None:
    run = studio_tree.hut
    external = tmp_path / "outside.png"
    external.write_bytes(b"outside")
    (run / "iter_01/renders/linked.png").symlink_to(external)
    shutil.copytree(run / "iter_01", run / "iter_09", symlinks=True)

    url = _url(run)
    for tail in (
        "manifest.json",
        "marks.json",
        "iter_01/renders/job.json",
        "iter_09/blueprint.py",
        "iter_01/renders/linked.png",
        "iter_01/%2e%2e/final.schem",
        "iter_01/renders/%2e%2e%2fblueprint.py",
        "iter_01/%252e%252e/final.schem",
        "iter_01/renders/%252e%252e%252fblueprint.py",
        r"iter_01\blueprint.py",
        "iter_01%5cblueprint.py",
        "iter_01/renders/iso_045.png%00",
        "iter_01/renders/ISO_045.png",
        f"iter_01/renders/{'a' * 4096}.png",
        "/final.schem",
        quote(str(external), safe=""),
    ):
        assert client.get(f"{url}/files/{tail}").status == 404, tail
    assert "linked.png" not in [
        render["name"] for render in client.get(url).json()["iterations"][0]["renders"]
    ]

    renders = run / "iter_01/renders"
    external_dir = tmp_path / "external-renders"
    renders.rename(external_dir)
    renders.symlink_to(external_dir, target_is_directory=True)
    assert client.get(url).json()["iterations"][0]["renders"] == []
    assert client.get(f"{url}/files/iter_01/renders/iso_045.png").status == 404


def test_marks_and_picks_survive_rebuilding_from_scratch(
    client: Client, studio_tree: StudioTree, studio_data: Path
) -> None:
    left, right = studio_tree.judged, studio_tree.cottage
    marks_response = client.request("PUT", f"{_url(right)}/marks", _marks())
    assert marks_response.status == 200
    marks = Marks(True, ("stone", "roof"), "Éclair")
    assert marks_response.json() == {
        **marks.as_dict(),
        "fingerprint": _pick_side(right)["fingerprint"],
    }
    assert marks == read_marks(right)
    marked = client.get("/api/runs?tag=stone&favorite=true").json()["runs"]
    assert [row["path"] for row in marked] == [str(right)]

    assert client.get("/api/picks").json() == {"schema": 1, "picks": []}
    picks: list[dict[str, Any]] = []
    for verdict in ("left", "right", "tie"):
        response = client.request("POST", "/api/picks", _pick(left, right, verdict))
        assert response.status == 201
        pick = response.json()
        assert pick["left"] == {
            "path": str(left),
            "fingerprint": _pick_side(left)["fingerprint"],
            "set": ALPHA,
            "arm": ALPHA_ARM,
            "prompt_id": JUDGED_ID,
        }
        assert pick["right"] == {
            "path": str(right),
            "fingerprint": _pick_side(right)["fingerprint"],
            "set": None,
            "arm": None,
            "prompt_id": None,
        }
        assert pick["verdict"] == verdict
        assert pick["note"] == "roof"
        assert datetime.fromisoformat(pick["created_at"]).utcoffset() == timedelta(0)
        picks.append(pick)

    picks_file = studio_data / PICKS_NAME
    payload = {"schema": 1, "picks": picks}
    assert json.loads(picks_file.read_bytes()) == payload
    index = studio_data / INDEX_NAME
    index.unlink(missing_ok=True)
    rebuild(studio_tree.roots, index)
    assert client.get("/api/picks").json() == {
        "schema": 1,
        "picks": [
            {**pick, **{side: {**pick[side], "status": "ok"} for side in ("left", "right")}}
            for pick in picks
        ],
    }
    assert client.get(_url(right)).json()["note"] == marks.note
    assert {path.name for path in studio_data.iterdir()} == {
        "roots.txt",
        INDEX_NAME,
        f"{INDEX_NAME}.lock",
        PICKS_NAME,
        PICKS_LOCK,
    }


def test_pick_history_preserves_gone_and_replaced_builds(
    client: Client, studio_tree: StudioTree, studio_data: Path
) -> None:
    left, right = studio_tree.judged, studio_tree.cottage
    original = client.get(_url(left)).json()
    body = _pick(left, right)
    saved = client.request("POST", "/api/picks", body)
    assert saved.status == 201
    assert saved.json()["left"]["fingerprint"] == original["fingerprint"]

    manifest = left / MANIFEST_NAME
    replacement = json.loads(manifest.read_bytes())
    replacement["prompt"] = "a different cottage at the same path"
    shutil.rmtree(left)
    shutil.copytree(studio_tree.hut, left, ignore=shutil.ignore_patterns(MARKS_NAME))
    manifest.write_text(json.dumps(replacement), encoding="utf-8")
    shutil.rmtree(right)

    expected = {
        **saved.json(),
        "left": {**saved.json()["left"], "status": "replaced"},
        "right": {**saved.json()["right"], "status": "gone"},
    }
    assert client.get("/api/picks").json()["picks"] == [expected]
    assert (
        client.request("POST", "/api/picks", {**body, "idempotency_key": str(uuid4())}).status
        == 404
    )
    rebuild(studio_tree.roots, studio_data / INDEX_NAME)
    assert client.get("/api/picks").json()["picks"] == [expected]
    updated = client.get(_url(left)).json()
    assert updated["id"] == original["id"]
    assert updated["created_at"] == original["created_at"]
    assert updated["prompt"] == replacement["prompt"]
    assert updated["fingerprint"] != original["fingerprint"]


def test_picks_verify_the_displayed_build_against_the_live_manifest(
    client: Client, studio_tree: StudioTree, studio_data: Path
) -> None:
    run, other = studio_tree.cottage, studio_tree.judged
    original = client.get(_url(run)).json()
    stale = _pick(run, other)
    assert stale["left"] == {"id": original["id"], "fingerprint": original["fingerprint"]}

    shutil.rmtree(run)
    shutil.copytree(studio_tree.hut, run)
    (run / "iter_01").rename(run / "iter_02")
    manifest = run / MANIFEST_NAME
    replacement = json.loads(manifest.read_bytes())
    replacement["iterations"] = [{"index": 2, "directory": "iter_02"}]
    manifest.write_text(json.dumps(replacement), encoding="utf-8")

    detail = client.get(_url(run)).json()
    current = _pick_side(run)
    assert detail["id"] == original["id"]
    assert detail["fingerprint"] == current["fingerprint"] != original["fingerprint"]
    assert detail["latest_iteration"] == "iter_02"
    assert client.get(detail["preview"]).status == 200
    gallery = client.get("/api/runs").json()["runs"]
    summary = next(row for row in gallery if row["id"] == detail["id"])
    assert summary["fingerprint"] == detail["fingerprint"]
    assert summary["preview"] == detail["preview"]
    assert client.request("POST", "/api/picks", stale).status == 409

    fresh = {
        **stale,
        "idempotency_key": str(uuid4()),
        "left": {"id": detail["id"], "fingerprint": detail["fingerprint"]},
    }
    accepted = client.request("POST", "/api/picks", fresh)
    assert accepted.status == 201
    assert accepted.json()["left"]["fingerprint"] == current["fingerprint"]

    rebuild(studio_tree.roots, studio_data / INDEX_NAME)
    rejected = client.request("POST", "/api/picks", stale)
    assert rejected.status == 409
    assert rejected.json() == {"error": "A build changed. Reload the comparison."}
    assert (
        client.request("POST", "/api/picks", {**fresh, "left": {"id": detail["id"]}}).status == 400
    )
    assert [pick["left"]["fingerprint"] for pick in client.get("/api/picks").json()["picks"]] == [
        current["fingerprint"]
    ]


def test_only_replacing_a_render_invalidates_the_displayed_build(
    client: Client, studio_tree: StudioTree
) -> None:
    run, other = studio_tree.cottage, studio_tree.judged
    url = _url(run)
    manifest = run / MANIFEST_NAME
    data = json.loads(manifest.read_bytes())
    shutil.copytree(run / "iter_01", run / "iter_02")
    data["iterations"].append({"index": 2, "directory": "iter_02"})
    manifest.write_text(json.dumps(data), encoding="utf-8")
    original = client.get(url).json()
    stale = _pick(run, other)
    accepted = client.request("POST", "/api/picks", stale)
    assert accepted.status == 201

    older_render = run / "iter_01/renders/iso_045.png"
    older_render.write_bytes(older_render.read_bytes() + b"\n")

    detail = client.get(url).json()
    assert detail["id"] == original["id"]
    assert detail["fingerprint"] != original["fingerprint"]
    preview, old_preview = detail["preview"], original["preview"]
    assert isinstance(preview, str) and isinstance(old_preview, str)
    assert urlsplit(preview).path == urlsplit(old_preview).path
    assert urlsplit(preview).query == f"v={detail['fingerprint']}"
    gallery = next(
        row for row in client.get("/api/runs").json()["runs"] if row["id"] == detail["id"]
    )
    assert gallery["preview"] == detail["preview"]
    marks = client.request("PUT", f"{url}/marks", {"favorite": True})
    assert marks.json()["fingerprint"] == detail["fingerprint"]
    assert (
        client.request("POST", "/api/picks", {**stale, "idempotency_key": str(uuid4())}).status
        == 409
    )
    history = client.get("/api/picks").json()["picks"]
    assert [pick["left"]["status"] for pick in history] == ["replaced"]


def test_legacy_picks_keep_their_labels_when_the_fingerprint_is_unknown(
    client: Client, studio_tree: StudioTree, studio_data: Path
) -> None:
    left = {"path": str(studio_tree.judged), "set": ALPHA, "arm": ALPHA_ARM, "prompt_id": JUDGED_ID}
    right = {"path": str(studio_tree.cottage), "set": None, "arm": None, "prompt_id": None}
    legacy = {"left": left, "right": right, "verdict": "left", "note": "legacy"}
    path = studio_data / PICKS_NAME
    original = json.dumps({"schema": 1, "picks": [legacy]})
    path.write_text(original, encoding="utf-8")
    shutil.rmtree(studio_tree.cottage)

    assert client.get("/api/picks").json()["picks"] == [
        {**legacy, "left": {**left, "status": "replaced"}, "right": {**right, "status": "gone"}}
    ]
    assert path.read_text(encoding="utf-8") == original


def test_parallel_picks_are_all_preserved(client: Client, studio_tree: StudioTree) -> None:
    def record(index: int) -> int:
        body = {**_pick(studio_tree.hut, studio_tree.cottage), "note": str(index)}
        return client.request("POST", "/api/picks", body).status

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(record, range(8))) == [201] * 8
    assert {pick["note"] for pick in client.get("/api/picks").json()["picks"]} == {
        str(index) for index in range(8)
    }


def test_pick_writers_share_a_lock_across_read_and_replace(
    studio_data: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first_read = Event()
    release_first = Event()
    second_started = Event()
    read_sizes: list[int] = []
    read_picks = studio_picks.read_picks

    def pause_after_read(directory: Path) -> list[dict[str, object]]:
        recorded = read_picks(directory)
        read_sizes.append(len(recorded))
        if len(read_sizes) == 1:
            first_read.set()
            assert release_first.wait(5)
        return recorded

    def record(note: str) -> dict[str, object]:
        if note == "second":
            second_started.set()
        pick, _ = record_pick(
            studio_data, str(uuid4()), lambda: ({"path": "/left"}, {"path": "/right"}), "tie", note
        )
        return pick

    monkeypatch.setattr(studio_picks, "read_picks", pause_after_read)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(record, "first")
        try:
            assert first_read.wait(5)
            with (studio_data / PICKS_LOCK).open("rb") as lock, pytest.raises(BlockingIOError):
                flock(lock, LOCK_EX | LOCK_NB)
            second = pool.submit(record, "second")
            assert second_started.wait(5)
        finally:
            release_first.set()
        assert [first.result(timeout=5)["note"], second.result(timeout=5)["note"]] == [
            "first",
            "second",
        ]

    assert read_sizes == [0, 1]
    assert [pick["note"] for pick in read_picks(studio_data)] == ["first", "second"]


def test_writes_refuse_unindexed_paths_and_replaced_run_directories(
    client: Client, studio_tree: StudioTree, studio_data: Path, tmp_path: Path
) -> None:
    external = tmp_path / "unindexed"
    shutil.copytree(studio_tree.cottage, external)
    for method, url, body in (
        ("PUT", f"{_url(external)}/marks", _marks()),
        ("POST", "/api/picks", _pick(external, studio_tree.hut)),
        ("PUT", f"{_url(studio_tree.hut)}/%2e%2e/marks", _marks()),
        ("PUT", f"/api/runs/{quote(str(external), safe='')}/marks", _marks()),
    ):
        assert client.request(method, url, body).status == 404
    link = studio_tree.cottage.parent / "unlisted-alias"
    link.symlink_to(external, target_is_directory=True)
    shutil.rmtree(studio_tree.cottage)
    studio_tree.cottage.symlink_to(external, target_is_directory=True)
    assert client.get(f"{_url(studio_tree.cottage)}/files/final.schem").status == 404
    assert client.request("PUT", f"{_url(studio_tree.cottage)}/marks", _marks()).status == 404
    rebuilt = rebuild(studio_tree.roots, studio_data / INDEX_NAME)
    assert rebuilt.runs == studio_tree.run_count - 1
    assert client.get(f"{_url(external)}/files/final.schem").status == 404
    assert not (external / MARKS_NAME).exists()


def test_marks_refuse_a_run_swapped_for_a_symlink_after_lookup(
    client: Client,
    studio_tree: StudioTree,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = studio_tree.cottage
    target = tmp_path / "other-directory"
    target.mkdir()
    lookup = studio_catalog.run_path

    def swap_after_lookup(row: Row) -> Path | None:
        result = lookup(row)
        assert result == run
        run.rename(tmp_path / "moved-run")
        run.symlink_to(target, target_is_directory=True)
        return result

    monkeypatch.setattr(studio_catalog, "run_path", swap_after_lookup)
    assert client.request("PUT", f"{_url(run)}/marks", {"favorite": True}).status == 404
    assert list(target.iterdir()) == []


def test_marks_keep_the_lock_and_sidecar_in_the_open_run_directory(
    client: Client,
    studio_tree: StudioTree,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = studio_tree.cottage
    moved, target = tmp_path / "moved-run", tmp_path / "other-directory"
    target.mkdir()
    lock = studio_server.exclusive_lock

    def swap_before_lock(path: str | Path, *, dir_fd: int) -> AbstractContextManager[None]:
        run.rename(moved)
        run.symlink_to(target, target_is_directory=True)
        return lock(path, dir_fd=dir_fd)

    monkeypatch.setattr(studio_server, "exclusive_lock", swap_before_lock)
    assert client.request("PUT", f"{_url(run)}/marks", {"favorite": True}).status == 200
    assert list(target.iterdir()) == []
    assert (moved / f"{MARKS_NAME}.lock").is_file()
    assert read_marks(moved) == Marks(favorite=True)


def test_writes_refuse_symlinked_sidecars_and_invalid_bodies(
    client: Client, studio_tree: StudioTree, studio_data: Path, tmp_path: Path
) -> None:
    marks_link = studio_tree.cottage / MARKS_NAME
    marks_url = f"{_url(studio_tree.cottage)}/marks"
    external = tmp_path / "keep"
    external.write_text(json.dumps(HUT_MARKS.as_dict()), encoding="utf-8")
    before = external.read_bytes()
    marks_link.symlink_to(external)
    assert client.request("PUT", marks_url, _marks()).status == 409
    assert client.get(_url(studio_tree.cottage)).json()["note"] == ""
    assert external.read_bytes() == before
    assert marks_link.is_symlink()
    marks_link.unlink()

    for body in (
        {},
        {"path": str(external), **_marks()},
        {"tags": [1], **{"favorite": True, "note": ""}},
        {"add_tags": "moss"},
        {"remove_tags": [False]},
    ):
        assert client.request("PUT", marks_url, body).status == 400
    assert client.request("PUT", marks_url, _marks(), content_type="text/plain").status == 415
    assert client.request("PUT", marks_url, {**_marks(), "note": "x" * 65536}).status == 413
    assert not marks_link.exists()

    pick = _pick(studio_tree.hut, studio_tree.cottage)
    assert client.request("POST", "/api/picks", {**pick, "verdict": "great"}).status == 400
    assert client.request("POST", "/api/picks", {**pick, "left": str(external)}).status == 400
    picks_link = studio_data / PICKS_NAME
    assert not picks_link.exists()
    picks_link.symlink_to(external)
    assert client.request("POST", "/api/picks", pick).status == 500
    assert client.get("/api/picks").status == 500
    assert external.read_bytes() == before
    assert picks_link.is_symlink()


@pytest.mark.parametrize(
    ("length", "body", "expected"),
    [
        (None, b"{}", 411),
        (2, b"{!", 400),
        (100, json.dumps(_marks()).encode(), 400),
        (BODY_LIMIT + 1, b"", 413),
    ],
    ids=["missing-length", "invalid-json", "short-valid-json", "oversized"],
)
def test_write_body_framing(
    client: Client, studio_tree: StudioTree, length: int | None, body: bytes, expected: int
) -> None:
    connection = HTTPConnection("127.0.0.1", client.port, timeout=5)
    try:
        connection.putrequest("PUT", f"{_url(studio_tree.cottage)}/marks")
        connection.putheader("Content-Type", "application/json")
        if length is not None:
            connection.putheader("Content-Length", str(length))
        connection.endheaders(message_body=body)
        assert connection.sock is not None
        connection.sock.shutdown(socket.SHUT_WR)
        response = connection.getresponse()
        assert response.status == expected
        assert response.read()
    finally:
        connection.close()
    assert not (studio_tree.cottage / MARKS_NAME).exists()


def test_the_open_server_refreshes_registered_roots(
    studio_data: Path, studio_tree: StudioTree, tmp_path: Path
) -> None:
    new_run = tmp_path / "new-root" / "new"
    new_run.parent.mkdir()
    paths: set[str] = set()
    with _serve(studio_data, studio_tree, tmp_path, refresh_seconds=0.05) as client:
        shutil.copytree(studio_tree.hut, new_run)
        register_root(new_run.parent)
        shutil.rmtree(studio_tree.cottage)
        deadline = monotonic() + 5
        while monotonic() < deadline:
            response = client.get("/api/runs")
            assert response.status == 200
            paths = {row["path"] for row in response.json()["runs"]}
            if str(new_run) in paths and str(studio_tree.cottage) not in paths:
                break
            sleep(0.02)
    assert str(new_run) in paths
    assert str(studio_tree.cottage) not in paths


def _wait_for_run(client: Client, run: Path) -> None:
    deadline = monotonic() + 5
    while monotonic() < deadline:
        if client.get(_url(run)).status == 200:
            return
        sleep(0.02)
    pytest.fail(f"Studio did not publish {run}")


def test_refresh_skips_a_root_loop_and_publishes_after_it_is_removed(
    studio_data: Path, studio_tree: StudioTree, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    loop = tmp_path / "root-loop"
    loop.symlink_to(loop)
    root_list = studio_data / ROOTS_NAME
    first, second = (studio_tree.hut.parent / name for name in ("first-refresh", "next-refresh"))
    with _serve(studio_data, studio_tree, tmp_path, refresh_seconds=0.05) as client:
        original = root_list.read_text(encoding="utf-8")
        root_list.write_text(f"{original}{loop}\n", encoding="utf-8")
        deadline = monotonic() + 5
        while not any(str(loop) in message for message in caplog.messages):
            assert monotonic() < deadline, "Studio did not report the root loop"
            sleep(0.02)
        shutil.copytree(studio_tree.hut, first)
        _wait_for_run(client, first)

        root_list.write_text(original, encoding="utf-8")
        loop.unlink()
        shutil.copytree(studio_tree.hut, second)
        _wait_for_run(client, second)

    problems = [record.message for record in caplog.records if str(loop) in record.message]
    assert len(problems) == 1
    assert "root cannot be resolved" in problems[0]


def test_refresh_logs_an_unexpected_rebuild_exception_and_retries(
    studio_data: Path,
    studio_tree: StudioTree,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    failed = Event()

    def fail_once(
        roots: tuple[Path, ...] | None, path: Path, *, stopped: Event | None = None
    ) -> studio_index.RebuildReport:
        if stopped is not None and not failed.is_set():
            failed.set()
            raise RuntimeError("unexpected rebuild error\nmore detail")
        return rebuild(roots, path, stopped=stopped)

    monkeypatch.setattr(studio_server, "rebuild", fail_once)
    with _serve(studio_data, studio_tree, tmp_path, refresh_seconds=0.05) as client:
        assert failed.wait(2)
        new = studio_tree.hut.parent / "after-the-failure"
        shutil.copytree(studio_tree.hut, new)
        _wait_for_run(client, new)
    assert caplog.messages == ["Studio refresh failed: unexpected rebuild error more detail"]


def test_shutdown_stops_a_refresh_waiting_on_the_rebuild_lock(
    studio_data: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    waiting = Event()

    def watched_flock(fd: int, operation: int) -> None:
        waiting.set()
        flock(fd, operation)

    with (
        StudioServer(studio_data, port=0, refresh_seconds=0.05) as server,
        (studio_data / f"{INDEX_NAME}.lock").open("rb") as lock,
    ):
        flock(lock, LOCK_EX)
        monkeypatch.setattr(studio_locks, "flock", watched_flock)
        serving = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        serving.start()
        try:
            assert waiting.wait(2)
            server.shutdown()
            serving.join(timeout=2)
            assert not serving.is_alive()
        finally:
            flock(lock, LOCK_UN)
            server.shutdown()
            serving.join()


def test_a_slow_background_refresh_keeps_serving_and_cannot_publish_last(
    studio_data: Path, studio_tree: StudioTree, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    surveyed = Event()
    publish = Event()
    manual_started = Event()
    manual_surveying = Event()
    survey = studio_index.survey
    last_root = max(studio_tree.roots)

    def slow_survey(root: Path) -> RootContents:
        worker = current_thread().name
        if worker.startswith("manual-rebuild"):
            manual_surveying.set()
        contents = survey(root)
        if worker == "studio-index-refresh" and root == last_root and not surveyed.is_set():
            surveyed.set()
            assert publish.wait(5)
        return contents

    def manual_rebuild() -> None:
        manual_started.set()
        rebuild(roots=None, path=studio_data / INDEX_NAME)

    monkeypatch.setattr(studio_index, "survey", slow_survey)
    with (
        _serve(studio_data, studio_tree, tmp_path, refresh_seconds=0.05) as client,
        ThreadPoolExecutor(max_workers=1, thread_name_prefix="manual-rebuild") as pool,
    ):
        try:
            assert surveyed.wait(5)
            assert client.get(_url(studio_tree.cottage)).status == 200
            manual = pool.submit(manual_rebuild)
            assert manual_started.wait(5)
            assert not manual_surveying.wait(0.15)
            new = tmp_path / "new-root" / "new"
            shutil.copytree(studio_tree.hut, new)
            register_root(new.parent)
            assert client.get(_url(new)).status == 404
        finally:
            publish.set()
        manual.result(timeout=5)
        assert client.get(_url(new)).status == 200


def test_page_fallback_and_built_assets(client: Client, tmp_path: Path) -> None:
    absent = client.get("/")
    assert absent.status == 200
    assert b"The Studio page has not been built" in absent.body
    assert client.get("/api/runs").status == 200

    web = tmp_path / "web"
    assets = web / "assets"
    assets.mkdir(parents=True)
    (web / "index.html").write_text("<main>Studio</main>", encoding="utf-8")
    (assets / "app.js").write_text("console.log('Studio')", encoding="utf-8")
    for route in ("/", "/runs/test"):
        page = client.get(route)
        assert page.status == 200
        assert page.headers["Content-Type"] == "text/html; charset=utf-8"
        assert page.body == b"<main>Studio</main>"
    asset = client.get("/assets/app.js")
    assert asset.status == 200
    assert asset.headers["Content-Type"] == "text/javascript; charset=utf-8"
    assert asset.body == b"console.log('Studio')"
    (assets / "link.js").symlink_to(web / "index.html")
    for route in (
        "/assets/missing.js",
        "/assets/link.js",
        "/assets/%2e%2e/index.html",
        "/api/test",
    ):
        assert client.get(route).status == 404


def test_viewer_grid_reads_the_final_schematic(client: Client, studio_tree: StudioTree) -> None:
    path = studio_tree.hut / "final.schem"
    expected = read_schematic(path)
    url = f"{_url(studio_tree.hut)}/grid"
    response = client.get(url)
    assert response.status == 200
    grid = response.json()
    assert grid["size"] == list(expected.size)
    width, _, length = grid["size"]
    assert {
        pos: grid["palette"][state]
        for start, count, state in grid["runs"]
        for pos in range(start, start + count)
    } == {
        cell.x + width * (cell.z + length * cell.y): str(state)
        for cell, state in expected.blocks.items()
    }

    path.write_bytes(b"not a schematic")
    assert client.get(url).status == 422
    path.unlink()
    assert client.get(url).status == 404


def test_viewer_assets_are_confined_to_the_cache(
    client: Client, studio_tree: StudioTree, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BAUMEISTER_CACHE_DIR", str(tmp_path / "viewer-cache"))
    url = f"/api/assets/{DROP}"
    assert client.get(url).json() == {"available": False, "fetchable": True}
    assert client.get(f"{url}/textures/block/oak_planks.png").status == 404
    assert client.get("/api/assets/%2e%2e").status == 404

    write_viewer_assets(studio_tree.hut / "final.schem")
    cache = default_cache()
    assert client.get(url).json() == {"available": True, "fetchable": True}
    state = next(cache.blockstates_dir.glob("*.json"))
    assert client.get(f"{url}/blockstates/{state.name}").body == state.read_bytes()
    model = client.get(f"{url}/models/block/test_cube.json")
    assert model.status == 200
    assert model.headers["Content-Type"] == "application/json"
    texture = next(cache.block_textures_dir.glob("*.png"))
    assert client.get(f"{url}/textures/block/{texture.name}").body == texture.read_bytes()

    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "leak.png").write_bytes(b"outside")
    (cache.block_textures_dir / "leak.png").symlink_to(outside / "leak.png")
    (cache.block_textures_dir / "other").symlink_to(outside, target_is_directory=True)
    (cache.block_textures_dir / "notes.txt").write_text("inside cache", encoding="utf-8")
    (cache.root / "fetch.json").write_text("{}", encoding="utf-8")
    (cache.root.parent / "alias").symlink_to(cache.root, target_is_directory=True)
    for path in (
        f"{url}/textures/block/leak.png",
        f"{url}/textures/block/other/leak.png",
        f"{url}/textures/block/notes.txt",
        f"{url}/textures/block/%2e%2e/%2e%2e/blockstates/{state.name}",
        f"{url}/textures/block%2F{texture.name}",
        f"{url}/fetch.json",
        f"/api/assets/alias/blockstates/{state.name}",
    ):
        assert client.get(path).status == 404


def test_partial_marks_merge_between_clients(client: Client, studio_tree: StudioTree) -> None:
    second = Client(client.server)
    url = _url(studio_tree.cottage)
    assert not second.get(url).json()["favorite"]
    assert client.request("PUT", f"{url}/marks", {"favorite": True}).status == 200
    note = second.request("PUT", f"{url}/marks", {"note": "Try a lower roof."})
    assert note.json() == {
        "schema": 1,
        "favorite": True,
        "tags": [],
        "note": "Try a lower roof.",
        "fingerprint": _pick_side(studio_tree.cottage)["fingerprint"],
    }
    tags = client.request(
        "PUT", f"{url}/marks", {"tags": [" \ufeffmoss\u0085", "\ufeffmoss", " moss "]}
    )
    assert tags.json()["tags"] == ["\ufeffmoss", "moss"]
    assert read_marks(studio_tree.cottage) == Marks(
        True, ("\ufeffmoss", "moss"), "Try a lower roof."
    )
    added = second.request("PUT", f"{url}/marks", {"add_tags": [" roof ", "", "moss", "roof"]})
    assert added.json()["tags"] == ["\ufeffmoss", "moss", "roof"]
    removed = client.request("PUT", f"{url}/marks", {"remove_tags": [" moss\u0085", "missing"]})
    assert removed.json()["tags"] == ["\ufeffmoss", "roof"]


def test_partial_marks_preserve_an_existing_oversized_note(
    client: Client, studio_tree: StudioTree
) -> None:
    run = studio_tree.cottage
    note = "a" * (MARK_NOTE_LIMIT + 1)
    (run / MARKS_NAME).write_text(json.dumps(Marks(note=note).as_dict()), encoding="utf-8")
    url = f"{_url(run)}/marks"
    assert client.request("PUT", url, {"favorite": True}).json()["note"] == note
    assert client.request("PUT", url, {"note": note}).status == 400
    assert read_marks(run) == Marks(favorite=True, note=note)


def test_pick_idempotency_is_atomic_and_remains_valid_after_rebuild(
    client: Client, studio_tree: StudioTree
) -> None:
    body = _pick(studio_tree.hut, studio_tree.cottage)
    with ThreadPoolExecutor(max_workers=2) as pool:
        requests = [pool.submit(client.request, "POST", "/api/picks", body) for _ in range(2)]
        first, second = [request.result(timeout=5) for request in requests]
    assert sorted([first.status, second.status]) == [200, 201]
    assert first.json() == second.json()
    assert first.json()["idempotency_key"] == body["idempotency_key"]
    (studio_tree.hut / MANIFEST_NAME).unlink()
    repeated = client.request("POST", "/api/picks", body)
    assert repeated.status == 200
    assert repeated.json() == first.json()
    assert len(client.get("/api/picks").json()["picks"]) == 1


@pytest.mark.parametrize("dimension", ["Height", "Width", "Length", "truncated"])
def test_viewer_refuses_zero_dimensions_or_truncated_block_data(
    client: Client, studio_tree: StudioTree, dimension: str
) -> None:
    path = studio_tree.hut / "final.schem"
    root = load(path.read_bytes())
    schematic = cast(Compound, root["Schematic"])
    blocks = cast(Compound, schematic["Blocks"])
    blocks["Data"] = ByteArray([])
    if dimension != "truncated":
        schematic[dimension] = Short(0)
    path.write_bytes(dump(root))
    assert client.get(f"{_url(studio_tree.hut)}/grid").status == 422
