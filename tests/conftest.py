import os
import re
import shutil
import subprocess
import sys
import zipfile
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, NoReturn

import pytest

from baumeister.assets import (
    AssetCache,
    AssetCounts,
    DropRelease,
    ManifestUnreachable,
    default_cache,
)
from baumeister.blueprint import API_VERSION, load_blueprint, run_blueprint
from baumeister.build import Build
from baumeister.delivery import SchematicDelivery
from baumeister.drop import DROP
from baumeister.finalize import finalize
from baumeister.grid import Grid
from baumeister.registry import default_registry
from baumeister.render import RendererMissing, render_iteration, renderer_root
from baumeister.run import (
    FIRST_ITERATION,
    Iteration,
    iteration_name,
    new_manifest,
    write_iteration,
    write_run,
)
from fixtures import container
from fixtures.paste import PasteSession
from studio_tree import StudioTree, write_tree

JarFactory = Callable[[str, Mapping[str, bytes | str]], Path]
GridFactory = Callable[[str], Grid]
GoldenCheck = Callable[[str, str], None]
RunFactory = Callable[[str], Path]

FIXTURES: Final = Path(__file__).resolve().parent.parent / "fixtures"
GOLDENS: Final = Path(__file__).resolve().parent / "goldens"
UPDATE_GOLDENS_ENV: Final = "BAUMEISTER_UPDATE_GOLDENS"
GOLDEN_SEED: Final = 1
"""Every golden is generated at this seed.

`fixtures/hut.py` picks mossy cobblestone through `b.rng`, so a golden without a pinned seed is a
flake. One rather than zero, so a golden regenerated from a forgotten default cannot accidentally
match.
"""

HELP_NOISE: Final = re.compile(r"\x1b\[[0-9;]*[A-Za-z]|[─-╿]")
"""Rich's colour codes and the box it draws the help in, neither of which is the help."""

PLAIN_HELP_ENV: Final = {"NO_COLOR": "1", "TERM": "dumb"}
"""A terminal plain enough not to colour the help. Deliberately says nothing about width.

Width is not ours to set. Typer forces a terminal whenever GITHUB_ACTIONS is set, and rich clamps
a terminal whose TERM is dumb to 80 columns before it reads the environment's width, so neither
the width ci.yml exports nor one passed through CliRunner's env= reaches the console that draws
the help. Pinning it here would also hide the ambient width from the suite, which is what the
two-width run in the plan's validation commands exists to exercise.
"""


def help_text(captured: str) -> str:
    """Captured help as one line of words, so a phrase split by wrapping still reads as itself.

    Assert against this, never against raw stdout: a help test that can be broken by the width of
    the terminal has broken three times already.
    """
    return " ".join(HELP_NOISE.sub(" ", captured).split())


BLOCKSTATE_NAMES = ("oak_stairs", "cobblestone_wall", "glass_pane")
BLOCK_MODEL_NAMES = ("oak_stairs", "oak_stairs_inner", "cobblestone_wall_post", "glass_pane_post")
BLOCK_TEXTURE_NAMES = ("oak_planks", "cobblestone")
COLORMAP_NAMES = ("grass", "foliage")
ENTITY_TEXTURE_NAMES = ("creeper/creeper", "bed/red", "signs/hanging/oak")
"""Nested on purpose: the entity tree is counted by a recursive walk, not by one iterdir."""

PNG_BYTES = b"\x89PNG\r\n\x1a\n"

DECOYS: Mapping[str, bytes | str] = {
    "assets/minecraft/models/item/oak_stairs.json": "{}",
    "assets/minecraft/lang/en_us.json": "{}",
    "net/minecraft/client/Main.class": b"\xca\xfe\xba\xbe",
}


class UnreachableManifest:
    """Stands in for Mojang's manifest with the network unplugged.

    The CLI takes no manifest argument, so a test that drives the real command replaces the
    class `fetch_assets` would otherwise construct. See the `offline_manifest` fixture.
    """

    def resolve(self, drop: str) -> DropRelease:
        raise ManifestUnreachable(f"no network in the fast lane, so nothing to say about {drop}")


def jar_members() -> dict[str, bytes | str]:
    members: dict[str, bytes | str] = {}
    for name in BLOCKSTATE_NAMES:
        members[f"assets/minecraft/blockstates/{name}.json"] = "{}"
    for name in BLOCK_MODEL_NAMES:
        members[f"assets/minecraft/models/block/{name}.json"] = "{}"
    for name in BLOCK_TEXTURE_NAMES:
        members[f"assets/minecraft/textures/block/{name}.png"] = PNG_BYTES
    members["assets/minecraft/textures/block/oak_planks.png.mcmeta"] = "{}"
    for name in COLORMAP_NAMES:
        members[f"assets/minecraft/textures/colormap/{name}.png"] = PNG_BYTES
    for name in ENTITY_TEXTURE_NAMES:
        members[f"assets/minecraft/textures/entity/{name}.png"] = PNG_BYTES
    members["assets/minecraft/textures/entity/bed/red.png.mcmeta"] = "{}"
    members.update(DECOYS)
    return members


DATA_DIR_ENV: Final = "BAUMEISTER_DATA_DIR"
XDG_DATA_ENV: Final = "XDG_DATA_HOME"


@pytest.fixture
def git_checkout(tmp_path: Path) -> Path:
    checkout = tmp_path / "repo"
    checkout.mkdir()
    git = ["git", "-C", str(checkout)]
    subprocess.run([*git, "init", "-q"], check=True)
    for message in ("first", "second"):
        (checkout / "file.txt").write_text(message, encoding="utf-8")
        subprocess.run([*git, "add", "file.txt"], check=True)
        subprocess.run(
            [
                *git,
                "-c",
                "user.email=fixture@example.com",
                "-c",
                "user.name=Fixture",
                "commit",
                "--no-gpg-sign",
                "-qm",
                message,
            ],
            check=True,
        )
    return checkout


@pytest.fixture(autouse=True, scope="session")
def session_studio_data(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """The same isolation for module and session fixtures, which set up before `studio_data`."""
    patch = pytest.MonkeyPatch()
    patch.setenv(DATA_DIR_ENV, str(tmp_path_factory.mktemp("session-studio-data")))
    patch.delenv(XDG_DATA_ENV, raising=False)
    yield
    patch.undo()


@pytest.fixture(autouse=True)
def studio_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Studio's data directory under `tmp_path`, for every test.

    Autouse because `build` adds its runs root to Studio's list: a suite that could reach the
    developer's real list would fill it with temporary directories.
    """
    data = tmp_path / "studio-data"
    monkeypatch.setenv(DATA_DIR_ENV, str(data))
    monkeypatch.delenv(XDG_DATA_ENV, raising=False)
    return data


@pytest.fixture
def make_jar(tmp_path: Path) -> JarFactory:
    def build(name: str, members: Mapping[str, bytes | str]) -> Path:
        path = tmp_path / name
        with zipfile.ZipFile(path, "w") as jar:
            for member, data in members.items():
                jar.writestr(member, data)
        return path

    return build


@pytest.fixture
def fixture_grid() -> GridFactory:
    """A blueprint from `fixtures/` loaded, run at GOLDEN_SEED and finalized."""

    def build(name: str) -> Grid:
        return finalize(run_blueprint(load_blueprint(FIXTURES / f"{name}.py"), GOLDEN_SEED))

    return build


@pytest.fixture
def run_directory(tmp_path: Path, fixture_grid: GridFactory) -> RunFactory:
    """A finished run on disk from a fixture blueprint, written without the renderer.

    `build_run` needs Node and the asset cache; a run directory needs neither. Returns the run's
    path; the runs root is its parent, which is what a test points `--run` or BAUMEISTER_RUNS_DIR
    at.
    """
    root = tmp_path / "runs"

    def write(name: str) -> Path:
        build = Build.of(fixture_grid(name))
        manifest = new_manifest(prompt=f"{name}.py", seed=GOLDEN_SEED, api_version=API_VERSION)
        run = write_run(root, name, manifest, build)
        SchematicDelivery(name=name).deliver(build, run.schematic_path)
        return run.path

    return write


@pytest.fixture
def golden() -> GoldenCheck:
    """Compares a rendering against `tests/goldens/<name>.txt`, or writes it on request.

    The file holds the rendering plus the one trailing newline that makes it a text file, so it
    reads straight in a terminal and `git diff` has something to anchor on. Setting
    BAUMEISTER_UPDATE_GOLDENS rewrites rather than compares, which is a test-lane concern and is
    why it lives here and not in `src/`.
    """

    def check(name: str, text: str) -> None:
        path = GOLDENS / f"{name}.txt"
        rendered = f"{text}\n"
        if os.environ.get(UPDATE_GOLDENS_ENV):
            GOLDENS.mkdir(exist_ok=True)
            path.write_text(rendered, encoding="utf-8")
            return
        if not path.exists():
            pytest.fail(
                f"{path} is missing; regenerate the goldens with "
                f"{UPDATE_GOLDENS_ENV}=1 uv run pytest tests/test_views_projection.py "
                f"and read the diff before committing them"
            )
        assert path.read_text(encoding="utf-8") == rendered, (
            f"{path} no longer matches what the code draws; if the new drawing is right, "
            f"regenerate with {UPDATE_GOLDENS_ENV}=1"
        )

    return check


@pytest.fixture
def jar_member_map() -> dict[str, bytes | str]:
    return jar_members()


@pytest.fixture
def synthetic_jar(make_jar: JarFactory) -> tuple[Path, AssetCounts]:
    counts = AssetCounts(
        blockstates=len(BLOCKSTATE_NAMES),
        block_models=len(BLOCK_MODEL_NAMES),
        block_textures=len(BLOCK_TEXTURE_NAMES),
        colormaps=len(COLORMAP_NAMES),
        entity_textures=len(ENTITY_TEXTURE_NAMES),
    )
    return make_jar("client.jar", jar_members()), counts


@pytest.fixture
def temp_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AssetCache:
    monkeypatch.setenv("BAUMEISTER_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    return default_cache()


@pytest.fixture
def offline_manifest(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("baumeister.assets.fetch.MojangManifest", UnreachableManifest)


REQUIRE_ASSETS_ENV = "BAUMEISTER_REQUIRE_ASSETS"


@pytest.fixture
def populated_cache() -> AssetCache:
    cache = default_cache()
    if cache.is_complete():
        return cache
    message = f"asset cache for {DROP} is empty; run: uv run baumeister assets fetch"
    if os.environ.get(REQUIRE_ASSETS_ENV):
        pytest.fail(message)
    pytest.skip(message)


REQUIRE_RENDERER_ENV = "BAUMEISTER_REQUIRE_RENDERER"
NODE_MODULES = "node_modules"
NPM = "npm"


@pytest.fixture
def renderer(populated_cache: AssetCache) -> Path:
    """The Node package, or a skip.

    The shape of `populated_cache`: a developer without the renderer installed still runs the
    fast lane, and CI can never silently skip the render lane, because BAUMEISTER_REQUIRE_RENDERER
    turns every reason to skip into a failure. Depends on the cache, so a missing drop skips here
    too rather than failing inside Node.
    """
    if shutil.which(NPM) is None:
        _no_renderer(f"{NPM} is not on PATH; install the Node version in renderer/.nvmrc")
    try:
        root = renderer_root()
    except RendererMissing as missing:
        _no_renderer(str(missing))
    if not (root / NODE_MODULES).is_dir():
        _no_renderer(f"{root / NODE_MODULES} is missing; run: npm ci --prefix renderer")
    return root


def _no_renderer(message: str) -> NoReturn:
    if os.environ.get(REQUIRE_RENDERER_ENV):
        pytest.fail(message)
    pytest.skip(message)


FAKE_RENDERER: Final = Path(__file__).resolve().parent / "fake_renderer.py"
RENDER_SCRIPT_PATH: Final = "baumeister.render.runner.RENDER_SCRIPT"
CRASH_VARIABLES: Final = (
    "FAKE_RENDERER_CRASH_VIEW",
    "FAKE_RENDERER_CRASH_KIND",
    "FAKE_RENDERER_CRASH_TIMES",
)


@dataclass(frozen=True)
class FakeRenderer:
    """The handle a test drives `tests/fake_renderer.py` by."""

    counter: Path
    monkeypatch: pytest.MonkeyPatch

    @property
    def attempts(self) -> int:
        """How many times the renderer has been started."""
        if not self.counter.exists():
            return 0
        return len(self.counter.read_text(encoding="utf-8").splitlines())

    def crash(self, view: str, *, kind: str = "view", times: int = 1) -> None:
        """Arm a failure of `kind` naming `view` for the first `times` invocations."""
        self.monkeypatch.setenv("FAKE_RENDERER_CRASH_VIEW", view)
        self.monkeypatch.setenv("FAKE_RENDERER_CRASH_KIND", kind)
        self.monkeypatch.setenv("FAKE_RENDERER_CRASH_TIMES", str(times))


@pytest.fixture
def fake_renderer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeRenderer:
    """The renderer replaced at the process boundary, with no Node and no asset cache.

    Unlike `renderer`, this fixture never skips: everything above the subprocess is real code and
    a developer with neither Node nor the cache still has it under test.
    """
    monkeypatch.setattr(RENDER_SCRIPT_PATH, (sys.executable, str(FAKE_RENDERER)))
    counter = tmp_path / "fake-renderer-attempts"
    monkeypatch.setenv("FAKE_RENDERER_COUNTER", str(counter))
    for name in CRASH_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    return FakeRenderer(counter=counter, monkeypatch=monkeypatch)


@pytest.fixture
def rendered_run(
    tmp_path: Path, fixture_grid: GridFactory, fake_renderer: FakeRenderer
) -> RunFactory:
    """A finished run with `iter_01` already drawn, which is what `build` leaves behind.

    `run_directory` is deliberately left without one, because `query`'s tests depend on a run that
    has never been rendered. The pictures come from `tests/fake_renderer.py`, so this needs neither
    Node nor the asset cache. Returns the run's path; the runs root is its parent.
    """
    root = tmp_path / "runs"

    def write(name: str) -> Path:
        grid = fixture_grid(name)
        build = Build.of(grid)
        manifest = new_manifest(
            prompt=f"{name}.py",
            seed=GOLDEN_SEED,
            api_version=API_VERSION,
            iterations=(
                Iteration(index=FIRST_ITERATION, directory=iteration_name(FIRST_ITERATION)),
            ),
        )
        run = write_run(root, name, manifest, build)
        SchematicDelivery(name=name).deliver(build, run.schematic_path)
        iteration = write_iteration(run, FIRST_ITERATION, FIXTURES / f"{name}.py")
        render_iteration(
            grid,
            iteration.renders_path,
            sidecar_directory=iteration.path,
            source=f"fixtures/{name}.py, seed {GOLDEN_SEED}",
        )
        return run.path

    return write


@pytest.fixture
def studio_tree(
    tmp_path: Path, fixture_grid: GridFactory, fake_renderer: FakeRenderer
) -> StudioTree:
    """Two plain runs roots and a results tree with a schema 2 and a schema 1 set, written by
    `tests/studio_tree.py` with stub renders, so Studio's tests need neither Node nor the cache."""
    return write_tree(tmp_path / "tree", fixture_grid)


@pytest.fixture(scope="session")
def paste_session() -> Iterator[PasteSession]:
    """Skips with "docker is not available (<reason>); install Docker and start the daemon to run
    the paste lane" when `docker_unavailable()` gives a reason. Starts the server only when it is
    not already running, waits for RCON, opens the session, yields it, closes the client, and
    stops the server only if this fixture started it (D-P6)."""
    reason = container.docker_unavailable()
    if reason is not None:
        pytest.skip(
            f"docker is not available ({reason}); install Docker and start the daemon to run "
            f"the paste lane"
        )
    started = not container.is_running()
    if started:
        container.start()
    try:
        with container.wait_for_rcon() as client:
            session = PasteSession(
                client, container.SCHEMATICS_DIR, default_registry(), container.logs
            )
            session.open()
            yield session
    finally:
        if started:
            container.stop()
