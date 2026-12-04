"""The two run-shaped verbs, composed: one build start to finish, and one redraw.

`build_run` is the order of operations in `docs/03-architecture.md`: load the blueprint, run
build(b) on a fresh grid, finalize, write the run directory, deliver `final.schem`, write the first
iteration and render the default set into it. This is the only caller of a Delivery in the engine,
so the file format stays behind the interface (ADR-003).

`render_run` is the same composition for `baumeister render`: resolve a run that already exists,
find its latest iteration, read the build back out of `final.schem` (D16) and draw the named views
into that iteration. Both live here because this is the one module that knows the run layout, the
delivery and the renderer at once; `render/` states that it must not learn the run layout, and
`run.py` knows nothing about pictures.

Nothing touches disk until the finalizer has succeeded, and anything that fails after that takes
the directory this call created with it, so a run directory on disk is always complete. The
delivery, the iteration and the render sit inside one `try` with one cleanup rule, which is what
makes D15's "a renderer failure removes the run directory, as a failed delivery does" literally
true rather than merely similar. Lint is the one exception and says why at `_linted`: it judges a
build that is already written, so a bug in the judge must not take the build with it (DP37).
"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from baumeister.blueprint import (
    API_VERSION,
    BlueprintFailed,
    BlueprintInvalid,
    load_blueprint,
    new_seed,
    run_blueprint,
)
from baumeister.build import Build
from baumeister.delivery import Delivery, SchematicDelivery
from baumeister.finalize import FinalizeError, finalize
from baumeister.grid import Grid
from baumeister.lint import LINT_NAME, LintReport, lint_build, summary, write_lint_json
from baumeister.query import read_run
from baumeister.render import VIEWS_NAME, ViewsSidecar, render_again, render_iteration
from baumeister.run import (
    ENCODING,
    FIRST_ITERATION,
    Iteration,
    IterationDirectory,
    ManifestInvalid,
    RunDirectory,
    iteration_name,
    latest_iteration,
    new_manifest,
    read_manifest_snapshot,
    write_iteration,
    write_run,
)
from baumeister.views import UnknownView, parse_view, view_name

LINT_WARNING: Final = "lint did not run ({error}); the build is written and lint.json is not"
"""Lint is a judgement about a finished build, so a bug in it is a missing opinion and not a lost
run (DP37). The cleanup rule below stays exactly as strict as it is for the renderer."""


@dataclass(frozen=True)
class BuildResult:
    """What one build left on disk: the run, its first iteration, what was drawn, what lint said."""

    run: RunDirectory
    iteration: IterationDirectory
    views: ViewsSidecar
    lint: LintReport | None = None
    """None when lint itself failed, which is reported through `report` and never raised."""

    @property
    def renders(self) -> tuple[Path, ...]:
        """Every picture, in the order the default set names them."""
        return tuple(self.iteration.path / record.file for record in self.views.views.values())

    @property
    def views_path(self) -> Path:
        """`iter_01/views.json`. The one place the run layout and the sidecar's file name meet."""
        return self.iteration.path / VIEWS_NAME

    @property
    def lint_path(self) -> Path:
        """`iter_01/lint.json`, beside views.json (D9)."""
        return self.iteration.path / LINT_NAME


def build_run(
    blueprint: Path,
    *,
    runs_root: Path,
    seed: int | None = None,
    prompt: str | None = None,
    style: str | None = None,
    parent: Path | None = None,
    delivery: Delivery | None = None,
    report: Callable[[str], None] | None = None,
) -> BuildResult:
    """Load, build, refuse an empty grid, finalize, write the run, deliver, render iter_01.

    seed None draws new_seed(); prompt None is blueprint.name; delivery None is
    SchematicDelivery(name=blueprint.stem). `report` is where a warning goes and where the lint
    summary goes: a crashed view being drawn again, the one line lint says about what it found,
    and, if lint itself failed, that it did.

    The manifest carries its one iteration row before the pictures exist, because the row's
    content is known up front and a build whose render fails takes the whole directory with it,
    so a manifest that promises an iteration is never left behind without one.
    """
    parent_path = parent_fingerprint = parent_prompt = grandparent = None
    if parent is not None:
        directory = _parent_directory(parent)
        parent_manifest, parent_fingerprint = read_manifest_snapshot(directory.manifest_path)
        parent_path = str(directory.path)
        parent_prompt = parent_manifest.prompt
        grandparent = parent_manifest.parent
        for field, value in (
            ("parent", parent_path),
            ("parent_fingerprint", parent_fingerprint),
            ("parent_prompt", parent_prompt),
        ):
            try:
                value.encode(ENCODING)
            except UnicodeEncodeError as error:
                raise ManifestInvalid(
                    f"the run manifest {str(directory.manifest_path)!r} has {field} "
                    f"that cannot be encoded as {ENCODING} ({error})"
                ) from error

    seed = new_seed() if seed is None else seed
    grid = run_blueprint(load_blueprint(blueprint), seed)
    if grid.bounds() is None:
        raise BlueprintInvalid(
            f"{blueprint}: build(b) placed no blocks, so there is nothing to write"
        )
    try:
        finalized = finalize(grid)
    except FinalizeError as error:
        raise BlueprintFailed(f"{blueprint}: {error}") from error

    manifest = new_manifest(
        prompt=blueprint.name if prompt is None else prompt,
        seed=seed,
        api_version=API_VERSION,
        style=style,
        parent=parent_path,
        parent_fingerprint=parent_fingerprint,
        parent_prompt=parent_prompt,
        iterations=(Iteration(index=FIRST_ITERATION, directory=iteration_name(FIRST_ITERATION)),),
    )
    build = Build.of(finalized)
    run = write_run(runs_root, blueprint.stem, manifest, build, grandparent=grandparent)
    delivery = delivery or SchematicDelivery(name=blueprint.stem)
    try:
        delivery.deliver(build, run.schematic_path)
        iteration = write_iteration(run, FIRST_ITERATION, blueprint)
        views = render_iteration(
            finalized,
            iteration.renders_path,
            sidecar_directory=iteration.path,
            source=f"{blueprint}, seed {seed}",
            report=report,
        )
        found = _linted(finalized, grid, iteration.path, report)
    except BaseException:
        shutil.rmtree(run.path, ignore_errors=True)
        raise
    return BuildResult(run=run, iteration=iteration, views=views, lint=found)


def _parent_directory(parent: Path) -> RunDirectory:
    try:
        directory = RunDirectory(parent.expanduser().resolve())
    except (OSError, RuntimeError, ValueError) as error:
        raise ManifestInvalid(
            f"cannot resolve the parent run directory {parent} ({error})"
        ) from error
    manifest = directory.manifest_path
    if manifest.is_symlink() or not manifest.is_file():
        raise ManifestInvalid(f"parent run directory {parent} needs a regular {manifest.name} file")
    return directory


def _linted(
    finalized: Grid, grid: Grid, directory: Path, report: Callable[[str], None] | None
) -> LintReport | None:
    """The nine and the raw share over the build just written, and one line about them (D9).

    Wrapped, because everything else inside `build_run`'s try block takes the run directory with
    it when it fails and lint must not (DP37): a lint bug costs the reader an opinion, and a
    finished build that is deleted because the judge crashed costs them the build. Only
    `Exception` is caught, so an interrupt still stops the run the way it stops everything else.
    """
    try:
        found = lint_build(finalized, events=grid.events)
        write_lint_json(found, directory)
    except Exception as error:
        if report is not None:
            report(LINT_WARNING.format(error=error))
        return None
    if report is not None:
        report(summary(found))
    return found


@dataclass(frozen=True)
class RenderResult:
    """What one redraw left on disk: the run, the iteration it went into, the merged sidecar."""

    run: RunDirectory
    iteration: IterationDirectory
    views: ViewsSidecar
    drawn: tuple[str, ...]
    """The names this call drew, in the order they were asked for and spelled as the grammar
    spells them."""

    @property
    def renders(self) -> tuple[Path, ...]:
        """Only the pictures this call drew. The rest of the directory was already there."""
        return tuple(self.iteration.path / self.views.views[name].file for name in self.drawn)

    @property
    def views_path(self) -> Path:
        """The sidecar every one of those pictures is now recorded in."""
        return self.iteration.path / VIEWS_NAME


def render_run(
    run: Path | None,
    names: Sequence[str],
    *,
    runs_root: Path | None = None,
    report: Callable[[str], None] | None = None,
) -> RenderResult:
    """Draw these views into the latest iteration of `run`, or of the newest run under `runs_root`.

    `run` None and `runs_root` None is "the newest run under ./runs", which is what `query` means
    by the same pair (D16). The run and its schematic are resolved through `read_run`, the one
    reader of a finished run, so a path that is not a run and a run that was never delivered each
    refuse with the line that reader already says.

    Nothing on disk changes until the renderer has succeeded: an empty name list, a missing
    iteration, an iteration nobody has rendered into and a name outside D8 are all refused first.
    """
    drawn = _asked_for(names)
    source = read_run(run, root=runs_root)
    directory = RunDirectory(path=source.path)
    iteration = latest_iteration(directory)
    views = render_again(
        source.grid,
        drawn,
        iteration.renders_path,
        sidecar_directory=iteration.path,
        source=str(iteration.blueprint_path),
        report=report,
    )
    return RenderResult(run=directory, iteration=iteration, views=views, drawn=drawn)


def _asked_for(names: Sequence[str]) -> tuple[str, ...]:
    """The names as the grammar spells them, refusing a list with nothing in it.

    Parsed here as well as in the job writer, because `RenderResult` keys the pictures it drew on
    the canonical spelling and an empty list is a question nobody asked rather than a render.
    """
    if not names:
        raise UnknownView(
            "no view was named, so there is nothing to draw; name one or more of iso_045, top, "
            "cut_y04 and sec_z05_s (D8)"
        )
    return tuple(view_name(parse_view(name)) for name in names)
