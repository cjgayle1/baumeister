"""The owner's pages of P5 D8: a scoring sitting and a blind pairwise sitting, as static HTML.

    uv run python -m benchmarks.compare pages score SET --only IDS --sitting NAME
    uv run python -m benchmarks.compare pages pairwise FIRST SECOND --sitting NAME [--seed N]

Each command writes the sitting's record into the results tree (`owner.py`) and the pages into
`<pages-root>/<sitting>/`, outside the checkout. The owner reads exactly the judge's evidence,
gathered the judge's way (`judge.gather`), and nothing that names a set, an arm or a run. The key
saying which side of a pair is which set is only in the record, never in the pages directory, which
is all `sitting.py` serves.
"""

from __future__ import annotations

import argparse
import html
import random
import secrets
import shutil
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from benchmarks.judge import (
    GITIGNORE_NOTE,
    LINES,
    LINT_FILE,
    RESULTS_DIR,
    SCORE_MAX,
    SCORE_MIN,
    STATS_FILE,
    Anchors,
    AnchorsMissing,
    Evidence,
    NoEvidence,
    gather,
    read_anchors,
    select,
)
from benchmarks.manifest import ManifestUnreadable, Result, read_set
from benchmarks.owner import (
    NOTE_LIMIT,
    SCORE_BUILD,
    SITTING_FILE,
    SITTING_PATTERN,
    Side,
    Sitting,
    SittingBuild,
    SittingItem,
    SittingUnreadable,
    pairwise_sitting_dir,
    read_sitting,
    same_sitting,
    score_sitting_dir,
    write_sitting,
)
from benchmarks.session import ENCODING

PAGES_ROOT: Final = Path("/var/tmp/baumeister-pages")
PAGES_MARKER: Final = ".baumeister-pages"
INDEX: Final = "index.html"
PNG: Final = ".png"
USAGE_EXIT: Final = 2
DELIVERED: Final = "delivered"
SCALE_HEADING: Final = "### The scale"
LINE_HEADING: Final = "#### "
STYLE: Final = """
body { font-family: system-ui, sans-serif; margin: 1.5rem auto; max-width: 110rem;
  padding: 0 1rem; line-height: 1.45; color: #1d1d1f; background: #fafafa; }
h1 { font-size: 1.4rem; margin-bottom: 0.25rem; }
blockquote.prompt { font-size: 1.3rem; margin: 0.5rem 0 1rem; padding: 0.5rem 1rem;
  border-left: 4px solid #7a6a4f; background: #fff; }
.renders { display: grid; grid-template-columns: repeat(auto-fill, minmax(32rem, 1fr));
  gap: 1rem; }
figure { margin: 0; background: #fff; padding: 0.5rem; border: 1px solid #ddd; }
figure img, td img { width: 100%; height: auto; image-rendering: pixelated; display: block; }
figcaption { font-size: 0.9rem; color: #555; }
table.pair { width: 100%; border-collapse: collapse; table-layout: fixed; }
table.pair th, table.pair td { border: 1px solid #ddd; padding: 0.4rem; vertical-align: top;
  background: #fff; }
table.pair th.view { width: 7rem; }
pre { white-space: pre-wrap; font-size: 0.85rem; background: #fff; padding: 0.5rem;
  border: 1px solid #ddd; overflow-x: auto; }
details { margin: 0.5rem 0; }
summary { cursor: pointer; font-weight: 600; }
fieldset { margin: 1rem 0; background: #fff; border: 1px solid #ccc; }
legend { font-weight: 700; }
.choices label { margin-right: 1.25rem; font-size: 1.1rem; }
textarea { width: 100%; min-height: 3rem; font: inherit; }
button { font-size: 1.1rem; padding: 0.5rem 1.5rem; }
nav { margin: 1rem 0; }
"""


class PagesRefused(Exception):
    """The pages directory holds something these pages did not write."""


@dataclass(frozen=True)
class Shown:
    """One build as a page shows it: the text evidence and where its renders are copied."""

    evidence: Evidence
    folder: str
    """The renders' folder within the item's directory: "" for a score, "left" or "right"."""


def usage(message: str) -> int:
    print(message, file=sys.stderr)
    return USAGE_EXIT


def _escape(text: str) -> str:
    return html.escape(text, quote=True)


def text_heading(name: str) -> str:
    """The judge's own headings for its text evidence, as `judge.message_line` writes them."""
    if name == STATS_FILE:
        return "query stats"
    if name == LINT_FILE:
        return "lint"
    level = name.removeprefix("plan-level-").removesuffix(".txt")
    return f"query plan, level {level}"


def cut_anchors(anchors: Anchors) -> tuple[str, dict[str, str]]:
    """The scale with the anchors' preamble, and each line's anchors by key."""
    lines = anchors.text.splitlines()
    start = lines.index(SCALE_HEADING)
    first_line = next(index for index, line in enumerate(lines) if line.startswith(LINE_HEADING))
    scale = "\n".join(lines[start:first_line]).strip()
    by_title: dict[str, str] = {}
    headings = [index for index, line in enumerate(lines) if line.startswith(LINE_HEADING)]
    for position, index in enumerate(headings):
        end = headings[position + 1] if position + 1 < len(headings) else len(lines)
        title = lines[index].removeprefix(LINE_HEADING).strip()
        by_title[title] = "\n".join(lines[index + 1 : end]).strip()
    return scale, {key: by_title[title] for key, title in LINES}


def document(title: str, body: Sequence[str]) -> str:
    return "\n".join(
        [
            "<!doctype html>",
            '<html lang="en">',
            "<head>",
            '<meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1">',
            f"<title>{_escape(title)}</title>",
            f"<style>{STYLE}</style>",
            "</head>",
            "<body>",
            *body,
            "</body>",
            "</html>",
            "",
        ]
    )


def _pre(text: str) -> str:
    return f"<pre>{_escape(text)}</pre>"


def _details(summary: str, inner: str) -> str:
    return f"<details><summary>{_escape(summary)}</summary>{inner}</details>"


def _evidence_texts(evidence: Evidence, prefix: str = "") -> list[str]:
    return [_details(f"{prefix}{text_heading(name)}", _pre(text)) for name, text in evidence.texts]


def _image(src: str, alt: str) -> str:
    return f'<a href="{_escape(src)}"><img src="{_escape(src)}" alt="{_escape(alt)}"></a>'


def _view(render: Path) -> str:
    return render.name.removesuffix(PNG)


def _nav(number: int, count: int, noun: str) -> str:
    links = ['<a href="/">all</a>']
    if number > 1:
        links.append(f'<a href="/{number - 1}/">previous {noun}</a>')
    if number < count:
        links.append(f'<a href="/{number + 1}/">next {noun}</a>')
    return f"<nav>{' · '.join(links)}</nav>"


def score_page(item: SittingItem, count: int, evidence: Evidence, anchors: Anchors) -> str:
    scale, by_line = cut_anchors(anchors)
    title = f"Build {item.item} of {count}"
    figures = [
        "<figure>"
        + _image(f"{_view(render)}{PNG}", _view(render))
        + f"<figcaption>{_escape(_view(render))}</figcaption></figure>"
        for render in evidence.renders
    ]
    fieldsets: list[str] = []
    for key, line_title in LINES:
        choices = "".join(
            f'<label><input type="radio" name="{key}" value="{score}" required> {score}</label>'
            for score in range(SCORE_MIN, SCORE_MAX + 1)
        )
        fieldsets.append(
            "<fieldset>"
            f"<legend>{_escape(line_title)}</legend>"
            f'<div class="choices">{choices}</div>'
            + _details(f"Anchors for {line_title}", _pre(by_line[key]))
            + f'<label>Note (optional)<textarea name="{key}-note" maxlength="{NOTE_LIMIT}">'
            "</textarea></label>"
            "</fieldset>"
        )
    body = [
        _nav(item.item, count, "build"),
        f"<h1>{_escape(title)}</h1>",
        f'<blockquote class="prompt">{_escape(item.prompt)}</blockquote>',
        _details("The scale", _pre(scale)),
        '<section class="renders">',
        *figures,
        "</section>",
        *_evidence_texts(evidence),
        f'<form method="post" action="/{item.item}/answer">',
        *fieldsets,
        "<fieldset><legend>Comment on the build (optional)</legend>"
        f'<textarea name="comment" maxlength="{NOTE_LIMIT}"></textarea></fieldset>',
        '<button type="submit">Save the scores</button>',
        "</form>",
        _nav(item.item, count, "build"),
    ]
    return document(title, body)


def pair_page(item: SittingItem, count: int, left: Evidence, right: Evidence) -> str:
    title = f"Pair {item.item} of {count}"
    views = {_view(render) for render in (*left.renders, *right.renders)}
    lefts = {_view(render) for render in left.renders}
    rights = {_view(render) for render in right.renders}
    rows: list[str] = []
    for view in sorted(views):
        cells = [
            _image(f"{side}/{view}{PNG}", f"{side} {view}") if view in present else "no such view"
            for side, present in (("left", lefts), ("right", rights))
        ]
        rows.append(
            f'<tr><th class="view">{_escape(view)}</th><td>{cells[0]}</td><td>{cells[1]}</td></tr>'
        )
    choices = "".join(
        f'<label><input type="radio" name="pick" value="{value}" required> {label}</label>'
        for value, label in (("left", "Left"), ("right", "Right"))
    )
    body = [
        _nav(item.item, count, "pair"),
        f"<h1>{_escape(title)}</h1>",
        f'<blockquote class="prompt">{_escape(item.prompt)}</blockquote>',
        '<table class="pair">',
        '<tr><th class="view">view</th><th>Left</th><th>Right</th></tr>',
        *rows,
        "</table>",
        *_evidence_texts(left, "Left: "),
        *_evidence_texts(right, "Right: "),
        f'<form method="post" action="/{item.item}/answer">',
        "<fieldset><legend>Which build is better?</legend>"
        f'<div class="choices">{choices}</div>'
        f'<label>Note (optional)<textarea name="note" maxlength="{NOTE_LIMIT}"></textarea>'
        "</label></fieldset>",
        '<button type="submit">Save the pick</button>',
        "</form>",
        _nav(item.item, count, "pair"),
    ]
    return document(title, body)


def index_page(sitting: Sitting) -> str:
    kind = "Scoring sitting" if sitting.kind == "score" else "Pairwise sitting"
    noun = "build" if sitting.kind == "score" else "pair"
    count = len(sitting.items)
    links = [
        f'<li><a href="/{item.item}/">{item.item}. {_escape(item.prompt)}</a></li>'
        for item in sitting.items
    ]
    body = [
        f"<h1>{kind}</h1>",
        f"<p>{count} {noun}{'' if count == 1 else 's'}.</p>",
        "<ol>",
        *links,
        "</ol>",
    ]
    return document(kind, body)


def prepare_pages_dir(pages_dir: Path, token: str) -> None:
    """Refuse a non-empty directory that is not this sitting's pages (PD17)."""
    if not pages_dir.exists():
        return
    if not pages_dir.is_dir():
        raise PagesRefused(f"{pages_dir} is not a directory")
    if not any(pages_dir.iterdir()):
        return
    if not (pages_dir / PAGES_MARKER).is_file():
        raise PagesRefused(
            f"{pages_dir} is not empty and has no {PAGES_MARKER} marker, so these pages did not "
            "write it; move it or pick another --pages-root"
        )
    marked = (pages_dir / PAGES_MARKER).read_text(encoding=ENCODING).strip()
    if marked != token:
        raise PagesRefused(
            f"{pages_dir} holds the pages of another sitting with this name; remove it by hand, "
            "or name this sitting differently"
        )


def write_pages(
    sitting: Sitting, shown: Sequence[Sequence[Shown]], anchors: Anchors, pages_dir: Path
) -> None:
    """Empty the pages directory and write the marker, the index and one page per item."""
    if pages_dir.exists():
        shutil.rmtree(pages_dir)
    pages_dir.mkdir(parents=True)
    (pages_dir / PAGES_MARKER).write_text(sitting.token + "\n", encoding=ENCODING)
    (pages_dir / INDEX).write_text(index_page(sitting), encoding=ENCODING)
    count = len(sitting.items)
    for item, sides in zip(sitting.items, shown, strict=True):
        folder = pages_dir / str(item.item)
        for side in sides:
            target = folder / side.folder if side.folder else folder
            target.mkdir(parents=True, exist_ok=True)
            for render in side.evidence.renders:
                shutil.copyfile(render, target / f"{_view(render)}{PNG}")
        if sitting.kind == "score":
            page = score_page(item, count, sides[0].evidence, anchors)
        else:
            page = pair_page(item, count, sides[0].evidence, sides[1].evidence)
        (folder / INDEX).write_text(page, encoding=ENCODING)


def _build(evidence: Evidence) -> SittingBuild:
    return SittingBuild(
        set=evidence.build.set,
        id=evidence.build.id,
        run=evidence.build.run,
        schematic_sha256=evidence.build.schematic_sha256,
    )


def _read(set_dir: Path) -> tuple[Result, ...] | str:
    try:
        results = read_set(set_dir)
    except ManifestUnreadable as unreadable:
        return str(unreadable)
    return results or f"{set_dir} holds no results with a manifest.json"


def _settle(wanted: Sitting) -> Sitting | str:
    """The record to page from: the existing one when it is the same sitting, else the new one."""
    if not (wanted.directory / SITTING_FILE).exists():
        return wanted
    try:
        recorded = read_sitting(wanted.directory)
    except SittingUnreadable as unreadable:
        return str(unreadable)
    difference = same_sitting(recorded, wanted)
    if difference:
        return (
            f"{wanted.directory} already holds sitting {recorded.name}, and {difference}; a "
            "sitting is fixed once written, so name a new one with --sitting"
        )
    return recorded


def publish(
    wanted: Sitting, shown: Sequence[Sequence[Shown]], anchors: Anchors, pages_root: Path
) -> int:
    settled = _settle(wanted)
    if isinstance(settled, str):
        return usage(settled)
    pages_dir = pages_root / settled.name
    try:
        prepare_pages_dir(pages_dir, settled.token)
    except PagesRefused as refused:
        return usage(str(refused))
    if settled is wanted:
        write_sitting(settled)
    write_pages(settled, shown, anchors, pages_dir)
    noun = "build" if settled.kind == "score" else "pair"
    print(f"sitting: {settled.directory}")
    print(f"pages: {pages_dir}")
    print(f"{len(settled.items)} {noun}{'' if len(settled.items) == 1 else 's'}")
    for prompt_id, reason in settled.skipped:
        print(f"skipped {prompt_id}: {reason}")
    print(
        "serve with: uv run python -m benchmarks.compare serve "
        f"{settled.directory} --pages-root {pages_root}"
    )
    return 0


def score(
    set_dir: Path,
    *,
    only: Sequence[str],
    sitting: str,
    results_root: Path,
    pages_root: Path,
    anchors: Anchors,
) -> int:
    results = _read(set_dir)
    if isinstance(results, str):
        return usage(results)
    ids = select([result.id for result in results], only)
    if isinstance(ids, str):
        return usage(ids)
    items: list[SittingItem] = []
    shown: list[list[Shown]] = []
    for number, result in enumerate((result for result in results if result.id in ids), start=1):
        found = gather(result)
        if isinstance(found, NoEvidence):
            note = "" if GITIGNORE_NOTE in found.reason else f"; {GITIGNORE_NOTE}"
            return usage(f"{result.id} has no evidence to score: {found.reason}{note}")
        items.append(
            SittingItem(
                item=number,
                id=result.id,
                prompt=result.prompt,
                builds={SCORE_BUILD: _build(found)},
                left=None,
            )
        )
        shown.append([Shown(found, "")])
    wanted = Sitting(
        kind="score",
        name=sitting,
        token=secrets.token_hex(16),
        sets=(set_dir.name,),
        anchors_source=anchors.source,
        anchors_sha256=anchors.sha256,
        seed=None,
        items=tuple(items),
        skipped=(),
        directory=score_sitting_dir(results_root, set_dir.name, sitting),
    )
    return publish(wanted, shown, anchors, pages_root)


def _not_delivered(result: Result | None, set_name: str, prompt_id: str) -> str | None:
    if result is None:
        return f"{set_name} holds no {prompt_id}"
    if result.status != DELIVERED or result.delivered is None:
        return f"{set_name}'s {prompt_id} is {result.status}, not {DELIVERED}"
    return None


def pairwise(
    first_set: Path,
    second_set: Path,
    *,
    only: Sequence[str] | None,
    sitting: str,
    seed: int | None,
    results_root: Path,
    pages_root: Path,
    anchors: Anchors,
) -> int:
    if first_set.name == second_set.name:
        return usage(f"{first_set.name} is named twice; a pair needs two sets")
    first_results = _read(first_set)
    if isinstance(first_results, str):
        return usage(first_results)
    second_results = _read(second_set)
    if isinstance(second_results, str):
        return usage(second_results)
    firsts = {result.id: result for result in first_results}
    seconds = {result.id: result for result in second_results}
    known = [*firsts, *(prompt_id for prompt_id in seconds if prompt_id not in firsts)]
    ids = select(known, only)
    if isinstance(ids, str):
        return usage(ids)
    directory = pairwise_sitting_dir(results_root, first_set.name, second_set.name, sitting)
    if seed is None and (directory / SITTING_FILE).exists():
        try:
            seed = read_sitting(directory).seed
        except SittingUnreadable as unreadable:
            return usage(str(unreadable))
    if seed is None:
        seed = secrets.randbits(32)
    draw = random.Random(seed)
    items: list[SittingItem] = []
    shown: list[list[Shown]] = []
    skipped: list[tuple[str, str]] = []
    for prompt_id in ids:
        first, second = firsts.get(prompt_id), seconds.get(prompt_id)
        if first and second and first.prompt != second.prompt:
            return usage(
                f"{prompt_id} is {first.prompt!r} in {first_set.name} but {second.prompt!r} in "
                f"{second_set.name}; a pair shows two builds of one prompt"
            )
        reason = _not_delivered(first, first_set.name, prompt_id) or _not_delivered(
            second, second_set.name, prompt_id
        )
        if reason or first is None or second is None:
            skipped.append((prompt_id, reason or "not delivered"))
            continue
        gathered: dict[str, Evidence] = {}
        for side, result in (("first", first), ("second", second)):
            found = gather(result)
            if isinstance(found, NoEvidence):
                if found.status == "no-build":
                    skipped.append((prompt_id, f"{result.set}: {found.reason}"))
                    break
                return usage(
                    f"{result.set}'s {prompt_id} has no evidence to show: {found.reason}; the "
                    "sitting would lose that pair"
                )
            gathered[side] = found
        if len(gathered) < 2:
            continue
        left: Side = "first" if draw.random() < 0.5 else "second"
        right: Side = "second" if left == "first" else "first"
        items.append(
            SittingItem(
                item=len(items) + 1,
                id=prompt_id,
                prompt=first.prompt,
                builds={side: _build(evidence) for side, evidence in gathered.items()},
                left=left,
            )
        )
        shown.append([Shown(gathered[left], "left"), Shown(gathered[right], "right")])
    if not items:
        return usage("no prompt was delivered by both sets, so there is nothing to pair")
    wanted = Sitting(
        kind="pairwise",
        name=sitting,
        token=secrets.token_hex(16),
        sets=(first_set.name, second_set.name),
        anchors_source=anchors.source,
        anchors_sha256=anchors.sha256,
        seed=seed,
        items=tuple(items),
        skipped=tuple(skipped),
        directory=directory,
    )
    return publish(wanted, shown, anchors, pages_root)


def parse_arguments(argv: list[str]) -> argparse.Namespace:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--sitting", required=True, help="the sitting's name")
    common.add_argument(
        "--results-root", type=Path, default=RESULTS_DIR, help="where the sitting record goes"
    )
    common.add_argument(
        "--pages-root", type=Path, default=PAGES_ROOT, help="where the pages directory goes"
    )
    parser = argparse.ArgumentParser(
        prog="benchmarks.compare pages", description="Write the owner's pages for one sitting."
    )
    kinds = parser.add_subparsers(dest="kind", required=True)
    scoring = kinds.add_parser("score", parents=[common], help="score builds of one set")
    scoring.add_argument("set_dir", type=Path)
    scoring.add_argument("--only", required=True, help="comma-separated prompt ids")
    pairing = kinds.add_parser("pairwise", parents=[common], help="pick between two sets' builds")
    pairing.add_argument("first_set", type=Path)
    pairing.add_argument("second_set", type=Path)
    pairing.add_argument("--only", default=None, help="comma-separated prompt ids; all")
    pairing.add_argument("--seed", type=int, default=None, help="fixes the left sides")
    return parser.parse_args(argv)


def _ids(only: str | None) -> list[str] | None:
    if not only:
        return None
    return [name.strip() for name in only.split(",") if name.strip()]


def main(argv: list[str]) -> int:
    arguments = parse_arguments(argv)
    if not SITTING_PATTERN.match(arguments.sitting):
        return usage(f"--sitting {arguments.sitting!r} must be letters, digits, '.', '_' or '-'")
    try:
        anchors = read_anchors()
    except AnchorsMissing as missing:
        return usage(str(missing))
    results_root = arguments.results_root.expanduser().resolve()
    pages_root = arguments.pages_root.expanduser().resolve()
    if arguments.kind == "score":
        only = _ids(arguments.only)
        if not only:
            return usage("pages score needs --only: the ids to score")
        return score(
            arguments.set_dir.expanduser().resolve(),
            only=only,
            sitting=arguments.sitting,
            results_root=results_root,
            pages_root=pages_root,
            anchors=anchors,
        )
    return pairwise(
        arguments.first_set.expanduser().resolve(),
        arguments.second_set.expanduser().resolve(),
        only=_ids(arguments.only),
        sitting=arguments.sitting,
        seed=arguments.seed,
        results_root=results_root,
        pages_root=pages_root,
        anchors=anchors,
    )
