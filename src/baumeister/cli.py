from collections.abc import Generator
from contextlib import contextmanager, suppress
from pathlib import Path
from socket import gethostname
from typing import Final

import typer

from baumeister import __version__
from baumeister.assets import default_cache, fetch_assets
from baumeister.errors import BaumeisterError
from baumeister.events import read_events
from baumeister.install import (
    Action,
    Harness,
    apply_install,
    load_bundle,
    plan_install,
    prerequisites,
)
from baumeister.lint import LOCATIONS, lint_build, lint_text
from baumeister.pipeline import build_run, render_run
from baumeister.query import (
    Answer,
    RunSource,
    block_answer,
    plan_answer,
    read_run,
    stats_answer,
)
from baumeister.reference import (
    SKILL_DIR,
    check_skill,
    render_reference,
    skill_copy,
    skill_drift,
)
from baumeister.run import EVENTS_NAME, RunDirectory, default_runs_root
from baumeister.studio import (
    RootContents,
    RootKind,
    data_dir,
    index_path,
    rebuild,
    register_root,
    roots_path,
    survey,
)
from baumeister.studio.server import DEFAULT_HOST, DEFAULT_PORT, StudioServer

app = typer.Typer(no_args_is_help=True, add_completion=False)
assets_app = typer.Typer(
    no_args_is_help=True, help="Manage the local cache of vanilla game assets."
)
app.add_typer(assets_app, name="assets")

JAR_OPTION: Final = typer.Option(
    None,
    "--jar",
    exists=True,
    dir_okay=False,
    help="Extract from this client jar instead of downloading one.",
)
FORCE_OPTION: Final = typer.Option(
    False,
    "--force",
    help="Fetch again over a cache that is already populated.",
)

BLUEPRINT_ARGUMENT: Final = typer.Argument(
    ..., exists=True, dir_okay=False, help="The blueprint file."
)
SEED_OPTION: Final = typer.Option(
    None, "--seed", help="Seed for b.rng. Random when left out; recorded either way."
)
PROMPT_OPTION: Final = typer.Option(
    None,
    "--prompt",
    help="What was asked for, kept in prompt.txt and the manifest. Defaults to the file name.",
)
STYLE_OPTION: Final = typer.Option(
    None, "--style", help="The style the build follows, recorded in the manifest."
)
RUNS_OPTION: Final = typer.Option(
    None, "--runs", file_okay=False, help="Where run directories go. Defaults to ./runs."
)
PARENT_OPTION: Final = typer.Option(
    None, "--parent", help="The existing run directory this build remixes."
)


def _version(value: bool) -> None:
    if value:
        typer.echo(f"baumeister {__version__}")
        raise typer.Exit()


@contextmanager
def cli_errors() -> Generator[None, None, None]:
    try:
        yield
    except (BaumeisterError, OSError) as error:
        typer.secho(str(error), err=True, fg=typer.colors.RED)
        raise typer.Exit(1) from error


@app.callback()
def main(
    version: bool = typer.Option(
        False, "--version", callback=_version, is_eager=True, help="Print the version and exit."
    ),
) -> None:
    """Generate Minecraft Java Edition structures and export them as .schem files."""


@assets_app.command("fetch")
def assets_fetch(jar: Path | None = JAR_OPTION, force: bool = FORCE_OPTION) -> None:
    """Download and unpack the vanilla assets for the pinned drop."""
    with cli_errors():
        result = fetch_assets(default_cache(), jar=jar, force=force, report=typer.echo)
        if not result.skipped:
            typer.echo(f"{result.counts.blockstates} blockstates")
            typer.echo(f"{result.counts.block_models} block models")
            typer.echo(f"{result.counts.block_textures} block textures")
            typer.echo(f"{result.counts.colormaps} colormaps")
            typer.echo(f"{result.counts.entity_textures} entity textures")
            typer.echo(f"cached at {result.cache.root}")


@app.command("build")
def build(
    blueprint: Path = BLUEPRINT_ARGUMENT,
    seed: int | None = SEED_OPTION,
    prompt: str | None = PROMPT_OPTION,
    style: str | None = STYLE_OPTION,
    runs: Path | None = RUNS_OPTION,
    parent: Path | None = PARENT_OPTION,
) -> None:
    """Run a blueprint, finalize it, write a run directory with final.schem, and render the
    default set of views into iter_01."""
    root = runs or default_runs_root()
    with cli_errors():
        result = build_run(
            blueprint,
            runs_root=root,
            seed=seed,
            prompt=prompt,
            style=style,
            parent=parent,
            report=lambda message: typer.echo(message, err=True),
        )
        _register(root)
        typer.echo(str(result.run.path))
        for render in result.renders:
            typer.echo(str(render))


REGISTER_WARNING: Final = (
    "warning: {root} was not added to Studio's list {path} ({error}); the build is complete, "
    "and `baumeister ui import {root}` adds it later"
)


def _register(root: Path) -> None:
    """Puts the runs root on Studio's list. A list that cannot be written never fails a build."""
    try:
        register_root(root)
    except (OSError, BaumeisterError) as error:
        typer.secho(
            REGISTER_WARNING.format(root=root, path=roots_path(), error=error),
            err=True,
            fg=typer.colors.YELLOW,
        )


RENDER_RUN_ARGUMENT: Final = typer.Argument(
    None,
    exists=True,
    file_okay=False,
    help="The run to draw into. Defaults to the newest run under ./runs.",
)
VIEWS_OPTION: Final = typer.Option(
    ...,
    "--views",
    help="Which views to draw, comma separated: iso_090,cut_y03.",
)

VIEW_SEPARATOR: Final = ","


@app.command("render")
def render(
    run: Path | None = RENDER_RUN_ARGUMENT,
    views: str = VIEWS_OPTION,
) -> None:
    """Draw named views into the latest iteration of a finished run, without rebuilding it.

    Names are the D8 grammar: iso_045, top, cut_y04, sec_z05_s. The run defaults to the newest
    under ./runs. Each view replaces its own record in views.json and leaves the rest alone.
    """
    with cli_errors():
        result = render_run(
            run,
            [name.strip() for name in views.split(VIEW_SEPARATOR) if name.strip()],
            report=lambda message: typer.echo(message, err=True),
        )
        typer.echo(str(result.run.path))
        for picture in result.renders:
            typer.echo(str(picture))


OUT_OPTION: Final = typer.Option(
    None,
    "--out",
    dir_okay=False,
    help="Write the markdown to this path instead of to stdout.",
)
CHECK_OPTION: Final = typer.Option(
    False,
    "--check",
    help="Compare the skill directory with what the code makes now, and write nothing.",
)
WRITE_OPTION: Final = typer.Option(
    False,
    "--write",
    help="Write every generated file into the skill directory and remove stray ones.",
)
SKILL_OPTION: Final = typer.Option(
    None,
    "--skill",
    file_okay=False,
    help="Work on this directory instead of skills/baumeister.",
)

_USAGE_CONFLICT_CHECK_WRITE: Final = "--check and --write refuse each other; run one or the other"
_USAGE_CONFLICT_OUT: Final = "--out writes the markdown alone and takes neither --check nor --write"


@app.command("reference")
def reference(
    out: Path | None = OUT_OPTION,
    check: bool = CHECK_OPTION,
    write: bool = WRITE_OPTION,
    skill: Path | None = SKILL_OPTION,
) -> None:
    """Render every registered primitive and technique to one markdown file.

    Prints to stdout by default. --out writes the markdown alone to any path. --write and --check
    work on the skill directory, where the reference and the styles live beside the skill file:
    --write makes the directory what the code makes, --check fails when it is not, which is the
    gate that keeps the committed skill from drifting away from the code it is generated from.
    """
    with cli_errors():
        if check and write:
            typer.secho(_USAGE_CONFLICT_CHECK_WRITE, err=True, fg=typer.colors.RED)
            raise typer.Exit(2)
        if out is not None and (check or write):
            typer.secho(_USAGE_CONFLICT_OUT, err=True, fg=typer.colors.RED)
            raise typer.Exit(2)
        if check:
            made = check_skill(skill)
            typer.echo(made.reference.summary, err=True)
            typer.echo(f"{skill or SKILL_DIR} holds what the code makes", err=True)
            return
        if write:
            root = skill or SKILL_DIR
            copy = skill_copy()
            drift = skill_drift(root, copy)
            typer.echo(copy.reference.summary, err=True)
            for path in sorted((*drift.missing, *drift.differs)):
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(copy.files[path])
                typer.echo(str(target))
            for path in drift.stray:
                target = root / path
                target.unlink()
                typer.echo(str(target))
            if drift.clean:
                typer.echo(f"{root} is already what the code makes", err=True)
            return
        made = render_reference()
        typer.echo(made.summary, err=True)
        if out is None:
            typer.echo(made.markdown, nl=False)
            return
        out.write_text(made.markdown, encoding="utf-8")
        typer.echo(str(out))


CLAUDE_OPTION: Final = typer.Option(
    False,
    "--claude",
    help="Install for Claude Code: the skill into .claude/skills/baumeister and the critic "
    "into .claude/agents.",
)
OPENCODE_OPTION: Final = typer.Option(
    False,
    "--opencode",
    help="Install for OpenCode: the skill into .opencode/skills/baumeister and a "
    "`baumeister *` permission into opencode.json.",
)

_INIT_USAGE: Final = (
    "exactly one of --claude and --opencode is required; run init again with one of them"
)


@app.command("init")
def init(claude: bool = CLAUDE_OPTION, opencode: bool = OPENCODE_OPTION) -> None:
    """Install the baumeister skill into this directory and check what a build needs.

    Writes the skill into .claude/skills/baumeister (with the critic into .claude/agents/) for
    --claude, or into .opencode/skills/baumeister with a `baumeister *` permission in
    opencode.json for --opencode, then scaffolds blueprints/, a runs/ ignore and an AGENTS.md
    line pointing at the skill. Safe to run again: only what is missing or changed is written.
    Each missing prerequisite (Node, the renderer's node_modules, the asset cache) is named with
    the command that fixes it; nothing is installed on your behalf.
    """
    with cli_errors():
        if claude is opencode:
            typer.secho(_INIT_USAGE, err=True, fg=typer.colors.RED)
            raise typer.Exit(2)
        harness = Harness.CLAUDE if claude else Harness.OPENCODE
        target = Path.cwd()
        plan = plan_install(target, harness, load_bundle())
        if plan.empty:
            typer.secho(
                f"nothing to write: {target} already holds the baumeister skill for "
                f"{harness.label}",
                err=True,
            )
        else:
            apply_install(target, plan)
            for change in plan.changes:
                suffix = "/" if change.action is Action.MAKE_DIR else ""
                typer.echo(f"{change.action.value} {change.path}{suffix}")
        for note in plan.notes:
            typer.secho(note, err=True)
        checks = prerequisites()
        for check in checks:
            line = (
                f"{check.name}: {check.found}"
                if check.ready
                else (f"{check.name}: {check.problem}; fix: {check.fix}")
            )
            typer.secho(line, err=True)
        missing = [check.name for check in checks if not check.ready]
        if missing:
            typer.secho(f"not ready to build: {', '.join(missing)}", err=True)
            raise typer.Exit(1)
        typer.secho("ready to build", err=True)


query_app = typer.Typer(
    no_args_is_help=True,
    help="Read a finished run in text: floor plans, what it is made of, one cell.",
)
app.add_typer(query_app, name="query")

RUN_OPTION: Final = typer.Option(
    None,
    "--run",
    exists=True,
    file_okay=False,
    help="The run to read. Defaults to the newest run under ./runs.",
)
LEVEL_OPTION: Final = typer.Option(
    None, "--level", min=1, help="Which detected storey, counting 1 from the lowest."
)
VIEW_OPTION: Final = typer.Option(
    None, "--view", help="A raw course by its view name, plan_yNN, instead of a detected level."
)
X_ARGUMENT: Final = typer.Argument(
    ..., help="Build-space x. For a negative, put --run first and then --."
)
Y_ARGUMENT: Final = typer.Argument(..., help="Build-space y, counting up from the lowest course.")
Z_ARGUMENT: Final = typer.Argument(..., help="Build-space z, counting south from the north edge.")


def _answered(source: RunSource, answer: Answer) -> None:
    """The answer on stdout, the run it came from and anything else the reader needs on stderr."""
    typer.echo(str(source.path), err=True)
    for line in answer.context:
        typer.echo(line, err=True)
    typer.echo(answer.text)


@query_app.command("plan")
def query_plan(
    run: Path | None = RUN_OPTION,
    level: int | None = LEVEL_OPTION,
    view: str | None = VIEW_OPTION,
) -> None:
    """Print the ASCII floor plan of one storey, with a coordinate ruler and a legend.

    With neither --level nor --view, the lowest detected storey is drawn.
    """
    with cli_errors():
        source = read_run(run)
        _answered(source, plan_answer(source.grid, level=level, view=view))


@query_app.command("stats")
def query_stats(run: Path | None = RUN_OPTION) -> None:
    """Print what the build is: its dimensions, the offset from the blueprint's own coordinates
    to build space, its block count, the storeys detected in it and what it is made of. The top
    ten section appears only when there are more than ten materials."""
    with cli_errors():
        source = read_run(run)
        _answered(source, stats_answer(source.grid, origin=source.origin))


@query_app.command("block")
def query_block(
    x: int = X_ARGUMENT,
    y: int = Y_ARGUMENT,
    z: int = Z_ARGUMENT,
    run: Path | None = RUN_OPTION,
) -> None:
    """Print the finalized state of one cell in build space, or that it is air, or that it is
    outside the build and where the build is."""
    with cli_errors():
        source = read_run(run)
        _answered(source, block_answer(source.grid, x, y, z))


LIMIT_OPTION: Final = typer.Option(
    LOCATIONS,
    "--limit",
    min=0,
    help="How many locations to print per check. 0 prints every one.",
)

NO_EVENTS: Final = (
    "{path} holds no {name}, so the raw-placement share cannot be measured; the nine checks "
    "below still ran"
)


@app.command("lint")
def lint(run: Path | None = RUN_OPTION, limit: int = LIMIT_OPTION) -> None:
    """Print the nine structural checks over a finished run and the share of it that was placed
    raw.

    Each location is printed in the blueprint's own coordinates and then in build space, the
    numbers `query block` takes. A finding never changes the exit code: a failed build is a
    broken blueprint, not a bad one (D9).
    """
    with cli_errors():
        source = read_run(run)
        events_path = RunDirectory(path=source.path).events_path
        typer.echo(str(source.path), err=True)
        if not events_path.is_file():
            typer.echo(NO_EVENTS.format(path=source.path, name=EVENTS_NAME), err=True)
        events = read_events(events_path) if events_path.is_file() else None
        report = lint_build(source.grid, events=events, locations=limit, origin=source.origin)
        typer.echo(lint_text(report))


ui_app = typer.Typer(help="Browse and review builds in Studio.")
app.add_typer(ui_app, name="ui")

UI_HOST_OPTION: Final = typer.Option(DEFAULT_HOST, "--host", help="Address to listen on.")
UI_PORT_OPTION: Final = typer.Option(
    DEFAULT_PORT, "--port", min=0, max=65535, help="Port to listen on."
)
UI_ALLOW_HOST_OPTION: Final = typer.Option(
    None, "--allow-host", help="Allow requests for this additional hostname. Repeat for each name."
)

IMPORT_ARGUMENT: Final = typer.Argument(
    ...,
    exists=True,
    file_okay=False,
    help="A runs root, one benchmark set, or a results tree of sets.",
)

NOTHING_TO_IMPORT: Final = (
    "{directory} holds no run directory and no benchmark set; a run is a directory holding a "
    "manifest.json"
)
REBUILD_HINT: Final = "run `baumeister ui rebuild` to index it"


def _counted(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def _described(contents: RootContents) -> str:
    runs = _counted(len(contents.runs), "run")
    if contents.kind is RootKind.RESULTS:
        return f"a results tree with {_counted(len(contents.sets), 'set')} and {runs}"
    if contents.kind is RootKind.SET:
        return f"a benchmark set with {runs}"
    return f"a runs root with {runs}"


@ui_app.command("import")
def ui_import(directory: Path = IMPORT_ARGUMENT) -> None:
    """Add a folder that already holds runs to Studio's list: a runs root, one benchmark set, or a
    results tree of sets. New builds list their own root; this is for the ones made before.

    Import only lists the folder. `baumeister ui rebuild` indexes it.
    """
    with cli_errors():
        contents = survey(directory)
        for problem in contents.problems:
            typer.echo(problem.line(), err=True)
        if not contents.found:
            typer.secho(
                NOTHING_TO_IMPORT.format(directory=contents.path), err=True, fg=typer.colors.RED
            )
            raise typer.Exit(1)
        if not register_root(contents.path):
            typer.echo(f"already listed {contents.path}")
            return
        typer.echo(f"listed {contents.path}: {_described(contents)}")
        typer.echo(REBUILD_HINT)


@ui_app.command("rebuild")
def ui_rebuild() -> None:
    """Rebuild Studio's index from every listed root and say what went in.

    A run, a sidecar or a judgement that cannot be read is one line on stderr and the rest is
    indexed. The owner's marks live beside each run, so a rebuild never loses them.
    """
    with cli_errors():
        target = index_path()
        report = rebuild(roots=None, path=target)
        typer.echo(
            f"indexed {_counted(report.runs, 'run')} in "
            f"{_counted(report.collections, 'collection')} from "
            f"{_counted(report.roots, 'root')} into {target}"
        )
        for problem in report.problems:
            typer.echo(problem.line(), err=True)


@ui_app.callback(invoke_without_command=True)
def ui(
    context: typer.Context,
    host: str = UI_HOST_OPTION,
    port: int = UI_PORT_OPTION,
    allow_host: list[str] | None = UI_ALLOW_HOST_OPTION,
) -> None:
    if context.invoked_subcommand is None:
        _serve_studio(host, port, allow_host)


@ui_app.command("serve")
def ui_serve(
    host: str = UI_HOST_OPTION,
    port: int = UI_PORT_OPTION,
    allow_host: list[str] | None = UI_ALLOW_HOST_OPTION,
) -> None:
    """Serve the Studio page and API."""
    _serve_studio(host, port, allow_host)


def _serve_studio(host: str, port: int, allow_host: list[str] | None) -> None:
    with (
        cli_errors(),
        StudioServer(
            data_dir(),
            host=host,
            port=port,
            allow_hosts=allow_host or (),
            report=lambda message: typer.echo(message, err=True),
        ) as server,
    ):
        display_host = gethostname().partition(".")[0] if host in {"", "0.0.0.0", "::"} else host
        if ":" in display_host:
            display_host = f"[{display_host}]"
        typer.echo(f"Studio is listening at http://{display_host}:{server.server_port}/")
        with suppress(KeyboardInterrupt):
            server.serve_forever()
