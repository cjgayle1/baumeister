"""The comparison report of P5 D8: any stored sets in one markdown file.

    uv run python -m benchmarks.compare SET [SET ...] [--judge LABEL] [--replicates X,Y]

Lint per D7, the judge's rubric with the owner's scores beside it, agreement, the pairwise tally
and the noise floor of D3, all read from files the results tree commits: each result's
`manifest.json`, the delivered `lint.json`, the hash of `run/final.schem`, the judge's
`judgement.json` files and the owner's sitting records and answers. Nothing is re-run, so a clone
regenerates the report byte for byte. `report.build` reads the records into a `Comparison`, and
`report.render` is the only place text is formatted.
"""

from __future__ import annotations

import argparse
import statistics
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from itertools import combinations
from pathlib import Path
from typing import Final, cast

from baumeister.lint import CheckName
from benchmarks.judge import (
    CHECKOUT,
    JUDGE_DIR,
    LINES,
    PAIRWISE_DIR,
    RUN_DIR,
    SCHEMATIC,
    read_judgements,
)
from benchmarks.manifest import ManifestUnreadable, Result, read_set
from benchmarks.owner import (
    OWNER_DIR,
    Sitting,
    SittingUnreadable,
    read_answers,
    read_sitting,
)
from benchmarks.session import ENCODING, read_object, sha256_of

RESULTS_DIR: Final = CHECKOUT / "benchmarks" / "results"
RESULTS_SOURCE: Final = "benchmarks/results"
COMPARE_DIR: Final = "compare"
USAGE_EXIT: Final = 2
DELIVERED: Final = "delivered"
CHECKS: Final = tuple(CheckName)
KEYS: Final = tuple(key for key, _ in LINES)
ALL_LINES: Final = "all"
ALL_TITLE: Final = "All lines"
TITLES: Final = {**dict(LINES), ALL_LINES: ALL_TITLE}
SCORED: Final = "scored"
JUDGED: Final = "judged"
NOT_MEASURED: Final = "not measured"
SCHEMA_1_ARM: Final = "none, P4 runner"
SCHEMA_1_SEAL: Final = "none: the operator's settings were loaded"
HASH_WIDTH: Final = 12


@dataclass(frozen=True)
class Floor:
    """The noise floor of one metric (PD13): the larger of the sources that exist."""

    test_retest: float | None
    run_to_run: float | None

    @property
    def value(self) -> float | None:
        known = [each for each in (self.test_retest, self.run_to_run) if each is not None]
        return max(known) if known else None

    def verdict(self, difference: float | None, *, noise_pair: bool) -> str:
        if noise_pair:
            return "the noise pair"
        if difference is None:
            return "-"
        if self.value is None:
            return "no floor"
        return "beyond" if abs(difference) > self.value else "within"


@dataclass(frozen=True)
class LintRecord:
    """One delivered build's stored `lint.json`."""

    counts: Mapping[str, int]
    findings: int
    raw: float | None
    carve: float | None

    @property
    def clean_checks(self) -> int:
        return sum(1 for check in CHECKS if self.counts[check] == 0)

    @property
    def all_clean(self) -> bool:
        return self.clean_checks == len(CHECKS)


@dataclass(frozen=True)
class LintSummary:
    """A set's lint per D7."""

    builds: int
    units: Mapping[str, str]
    clean: Mapping[str, int]
    findings: Mapping[str, int]
    raw: tuple[float, ...]
    carve: tuple[float, ...]
    all_clean: int

    def metric(self, key: str) -> float | None:
        """The value a difference is taken of: shares as fractions, findings per build."""
        if self.builds == 0:
            return None
        if key == "all_clean":
            return self.all_clean / self.builds
        if key == "raw_median":
            return statistics.median(self.raw) if self.raw else None
        if key == "carve_median":
            return statistics.median(self.carve) if self.carve else None
        check, _, what = key.rpartition(":")
        if what == "clean":
            return self.clean[check] / self.builds
        return self.findings[check] / self.builds


@dataclass(frozen=True)
class Metric:
    key: str
    title: str
    share: bool
    """A share, whose difference is in percentage points; otherwise a mean."""


LINT_METRICS: Final = (
    *(
        metric
        for check in CHECKS
        for metric in (
            Metric(f"{check}:clean", f"{check}, share clean", True),
            Metric(f"{check}:findings", f"{check}, findings per build", False),
        )
    ),
    Metric("raw_median", "raw share, median", True),
    Metric("carve_median", "carve share, median", True),
    Metric("all_clean", "clean on all nine, share", True),
)
RUBRIC_METRICS: Final = tuple(Metric(key, TITLES[key], False) for key in (*KEYS, ALL_LINES))


@dataclass(frozen=True)
class Identity:
    """Which judge read a label: the four things a label holds one of."""

    model: str | None
    anchors: str | None
    instructions: str | None
    schema: str | None


@dataclass(frozen=True)
class Label:
    """One score label of one set: its fresh scored builds and every record's status."""

    name: str
    repeat_of: str | None
    identity: Identity
    statuses: Mapping[str, str]
    scores: Mapping[str, Mapping[str, int]]


@dataclass(frozen=True)
class OwnerScore:
    sitting: str
    scores: Mapping[str, int]
    anchors: str | None
    submitted_at: str


@dataclass(frozen=True)
class SetData:
    name: str
    results: tuple[Result, ...]
    lint: Mapping[str, LintRecord]
    lint_summary: LintSummary
    labels: tuple[Label, ...]
    judge: Label | None
    judge_state: str
    """"judged", "not judged" or "not judged under LABEL"."""
    owner: Mapping[str, OwnerScore]

    def result(self, prompt_id: str) -> Result | None:
        return next((result for result in self.results if result.id == prompt_id), None)


@dataclass(frozen=True)
class DiffRow:
    metric: Metric
    first: float | None
    second: float | None
    difference: float | None
    floor: Floor
    verdict: str
    paired: int | None = None
    """Prompts both sets had judged, for a rubric row."""


@dataclass(frozen=True)
class PairDiff:
    first: str
    second: str
    rows: tuple[DiffRow, ...]


@dataclass(frozen=True)
class Agreement:
    set: str
    label: str
    identity: Identity
    owner_anchors: tuple[str, ...]
    builds: int
    lines: Mapping[str, tuple[float, float, float]]
    """line or "all": (exact share, within-one share, mean of judge minus owner)."""


@dataclass(frozen=True)
class PairJudge:
    directory: str
    label: str
    first: str
    second: str
    outcomes: Mapping[str, str]
    """id: the winning set's name, "tie", or the record's status."""


@dataclass(frozen=True)
class PairOwner:
    directory: str
    sitting: str
    first: str
    second: str
    picks: Mapping[str, str]
    """id: the set the owner picked."""
    items: int


@dataclass(frozen=True)
class PairAgreement:
    sitting: str
    label: str
    directory: str
    agree: int
    disagree: int
    tie: int
    no_verdict: int


@dataclass(frozen=True)
class Retest:
    labels: tuple[str, ...]
    builds: int
    scores: int
    identical: int
    lines: Mapping[str, float]


@dataclass(frozen=True)
class Comparison:
    command: str
    sets: tuple[SetData, ...]
    judge_label: str | None
    replicates: tuple[str, str] | None
    lint_diffs: tuple[PairDiff, ...]
    rubric_diffs: tuple[PairDiff, ...]
    agreements: tuple[Agreement, ...]
    pair_judges: tuple[PairJudge, ...]
    pair_owners: tuple[PairOwner, ...]
    pair_agreements: tuple[PairAgreement, ...]
    retest: Retest | None
    excluded: tuple[str, ...]
    prompts: tuple[tuple[int, str], ...] = field(default=())


def _integer(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def _section(record: Mapping[str, object], key: str) -> dict[str, object]:
    value = record.get(key)
    return cast(dict[str, object], value) if isinstance(value, dict) else {}


def _string(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _share(section: object) -> float | None:
    if not isinstance(section, dict):
        return None
    return _number(cast(dict[str, object], section).get("share"))


def read_lint(path: Path) -> LintRecord | None:
    record = read_object(path)
    if record is None:
        return None
    checks = _section(record, "checks")
    counts: dict[str, int] = {}
    for check in CHECKS:
        count = _integer(_section(checks, check).get("count"))
        if count is None:
            return None
        counts[check] = count
    findings = _integer(record.get("findings"))
    return LintRecord(
        counts=counts,
        findings=findings if findings is not None else sum(counts.values()),
        raw=_share(record.get("raw")),
        carve=_share(record.get("carve")),
    )


def _units(results: Sequence[Result]) -> dict[str, str]:
    for result in results:
        if result.delivered is None or result.delivered.lint is None:
            continue
        record = read_object(result.directory / result.delivered.lint)
        if record is None:
            continue
        checks = _section(record, "checks")
        units = {check: _string(_section(checks, check).get("unit")) for check in CHECKS}
        if all(units.values()):
            return {check: cast(str, unit) for check, unit in units.items()}
    return {check: "-" for check in CHECKS}


def summarise_lint(records: Mapping[str, LintRecord], units: Mapping[str, str]) -> LintSummary:
    builds = list(records.values())
    return LintSummary(
        builds=len(builds),
        units=units,
        clean={check: sum(1 for each in builds if each.counts[check] == 0) for check in CHECKS},
        findings={check: sum(each.counts[check] for each in builds) for check in CHECKS},
        raw=tuple(each.raw for each in builds if each.raw is not None),
        carve=tuple(each.carve for each in builds if each.carve is not None),
        all_clean=sum(1 for each in builds if each.all_clean),
    )


def _identity(record: Mapping[str, object]) -> Identity:
    judge = _section(record, "judge")
    return Identity(
        model=_string(judge.get("model")),
        anchors=_string(_section(record, "anchors").get("sha256")),
        instructions=_string(_section(judge, "instructions").get("sha256")),
        schema=_string(judge.get("schema_sha256")),
    )


class Reader:
    """Reads the records once, and says what it left out and why."""

    def __init__(self, results_root: Path) -> None:
        self.results_root = results_root
        self.excluded: set[str] = set()
        self.hashes: dict[Path, str | None] = {}

    def schematic(self, result: Result) -> str | None:
        path = result.directory / RUN_DIR / SCHEMATIC
        if path not in self.hashes:
            self.hashes[path] = sha256_of(path) if path.is_file() else None
        return self.hashes[path]

    def exclude(self, text: str) -> None:
        self.excluded.add(text)

    def lint(self, set_name: str, results: Sequence[Result]) -> dict[str, LintRecord]:
        records: dict[str, LintRecord] = {}
        for result in results:
            where = f"`{set_name}` {result.id}"
            if result.status != DELIVERED or result.delivered is None:
                self.exclude(f"{where}: not delivered ({result.status})")
                continue
            if result.delivered.lint is None:
                self.exclude(f"{where}: the manifest names no lint.json")
                continue
            path = result.directory / result.delivered.lint
            record = read_lint(path) if path.is_file() else None
            if record is None:
                state = "unreadable" if path.is_file() else "missing"
                self.exclude(f"{where}: {result.delivered.lint} is {state}")
                continue
            records[result.id] = record
        return records

    def labels(self, set_name: str, results: Sequence[Result]) -> list[Label]:
        judge_root = self.results_root / set_name / JUDGE_DIR
        if not judge_root.is_dir():
            return []
        by_id = {result.id: result for result in results}
        labels: list[Label] = []
        for label_dir in sorted(path for path in judge_root.iterdir() if path.is_dir()):
            records = [
                record for record in read_judgements(label_dir) if record.get("kind") == "score"
            ]
            if not records:
                continue
            statuses: dict[str, str] = {}
            scores: dict[str, dict[str, int]] = {}
            for record in records:
                prompt_id = str(record.get("id"))
                status = str(record.get("status"))
                statuses[prompt_id] = status
                where = f"`{set_name}` {prompt_id}: the judgement under {label_dir.name}"
                if status != SCORED:
                    self.exclude(f"{where} is {status}")
                    continue
                result = by_id.get(prompt_id)
                recorded = _string(_section(record, "build").get("schematic_sha256"))
                if result is None or recorded is None or recorded != self.schematic(result):
                    self.exclude(f"{where} is stale: the build changed after it was judged")
                    continue
                line_scores = _section(record, "scores")
                found = {key: _integer(_section(line_scores, key).get("score")) for key in KEYS}
                if any(score is None for score in found.values()):
                    self.exclude(f"{where} lacks a line's score")
                    continue
                scores[prompt_id] = cast(dict[str, int], found)
            labels.append(
                Label(
                    name=label_dir.name,
                    repeat_of=_string(records[0].get("repeat_of")),
                    identity=_identity(records[0]),
                    statuses=statuses,
                    scores=scores,
                )
            )
        return labels

    def sittings(self, owner_dir: Path, where: str) -> list[Sitting]:
        if not owner_dir.is_dir():
            return []
        found: list[Sitting] = []
        for directory in sorted(path for path in owner_dir.iterdir() if path.is_dir()):
            try:
                found.append(read_sitting(directory))
            except SittingUnreadable:
                self.exclude(f"{where} owner sitting {directory.name}: its record is unreadable")
        return found

    def owner_scores(self, set_name: str, results: Sequence[Result]) -> dict[str, OwnerScore]:
        by_id = {result.id: result for result in results}
        chosen: dict[str, OwnerScore] = {}
        sittings_of: dict[str, list[str]] = {}
        owner_dir = self.results_root / set_name / OWNER_DIR
        for sitting in self.sittings(owner_dir, f"`{set_name}`"):
            if sitting.kind != "score":
                continue
            for answer in read_answers(sitting.directory):
                prompt_id = str(answer.get("id"))
                where = f"`{set_name}` {prompt_id}: the owner's answer in {sitting.name}"
                result = by_id.get(prompt_id)
                recorded = _string(_section(answer, "build").get("schematic_sha256"))
                if result is None or recorded is None or recorded != self.schematic(result):
                    self.exclude(f"{where} is stale: the build changed after it was scored")
                    continue
                line_scores = _section(answer, "scores")
                found = {key: _integer(_section(line_scores, key).get("score")) for key in KEYS}
                if any(score is None for score in found.values()):
                    self.exclude(f"{where} lacks a line's score")
                    continue
                score = OwnerScore(
                    sitting=sitting.name,
                    scores=cast(dict[str, int], found),
                    anchors=_string(_section(answer, "anchors").get("sha256")),
                    submitted_at=str(answer.get("submitted_at", "")),
                )
                sittings_of.setdefault(prompt_id, []).append(sitting.name)
                earlier = chosen.get(prompt_id)
                if earlier is None or _later(score.submitted_at, earlier.submitted_at):
                    chosen[prompt_id] = score
        for prompt_id, names in sorted(sittings_of.items()):
            if len(names) > 1:
                self.exclude(
                    f"`{set_name}` {prompt_id}: scored by the owner in {', '.join(sorted(names))}; "
                    f"the later answer, in {chosen[prompt_id].sitting}, is used"
                )
        return chosen

    def pair_judges(self, pair_dir: Path, sets: Mapping[str, SetData]) -> list[PairJudge]:
        judges: list[PairJudge] = []
        for label_dir in sorted(
            path for path in pair_dir.iterdir() if path.is_dir() and path.name != OWNER_DIR
        ):
            records = [
                record for record in read_judgements(label_dir) if record.get("kind") == "pairwise"
            ]
            if not records:
                continue
            first, second = _pair_names(pair_dir.name)
            outcomes: dict[str, str] = {}
            for record in records:
                prompt_id = str(record.get("id"))
                status = str(record.get("status"))
                where = f"pair {pair_dir.name} {prompt_id}: the judgement under {label_dir.name}"
                if status != JUDGED:
                    outcomes[prompt_id] = status
                    self.exclude(f"{where} is {status}")
                    continue
                builds = _section(record, "builds")
                stale = False
                for side, set_name in (("first", first), ("second", second)):
                    result = sets[set_name].result(prompt_id) if set_name in sets else None
                    recorded = _string(_section(builds, side).get("schematic_sha256"))
                    if result is None or recorded != self.schematic(result):
                        stale = True
                if stale:
                    outcomes[prompt_id] = "stale"
                    self.exclude(f"{where} is stale: a build changed after it was judged")
                    continue
                winner = record.get("winner")
                outcomes[prompt_id] = (
                    first if winner == "first" else second if winner == "second" else "tie"
                )
            judges.append(PairJudge(pair_dir.name, label_dir.name, first, second, outcomes))
        return judges

    def pair_owners(self, pair_dir: Path, sets: Mapping[str, SetData]) -> list[PairOwner]:
        owners: list[PairOwner] = []
        first, second = _pair_names(pair_dir.name)
        for sitting in self.sittings(pair_dir / OWNER_DIR, f"pair {pair_dir.name}"):
            if sitting.kind != "pairwise":
                continue
            items = {item.id: item for item in sitting.items}
            picks: dict[str, str] = {}
            for answer in read_answers(sitting.directory):
                prompt_id = str(answer.get("id"))
                item = items.get(prompt_id)
                pick = answer.get("pick")
                where = f"pair {pair_dir.name} {prompt_id}: the owner's pick in {sitting.name}"
                if item is None or pick not in ("left", "right"):
                    self.exclude(f"{where} does not match the sitting's record")
                    continue
                stale = False
                for build in item.builds.values():
                    result = sets[build.set].result(prompt_id) if build.set in sets else None
                    if result is None or build.schematic_sha256 != self.schematic(result):
                        stale = True
                if stale:
                    self.exclude(f"{where} is stale: a build changed after the sitting")
                    continue
                picks[prompt_id] = item.on("left" if pick == "left" else "right").set
            owners.append(
                PairOwner(pair_dir.name, sitting.name, first, second, picks, len(sitting.items))
            )
        return owners


def _later(candidate: str, current: str) -> bool:
    try:
        return datetime.fromisoformat(candidate) > datetime.fromisoformat(current)
    except ValueError:
        return candidate > current


def _pair_names(directory: str) -> tuple[str, str]:
    first, _, second = directory.partition("--")
    return first, second


def _mean(values: Sequence[float]) -> float | None:
    return sum(values) / len(values) if values else None


def build_mean(scores: Mapping[str, int]) -> float:
    return sum(scores[key] for key in KEYS) / len(KEYS)


def line_value(scores: Mapping[str, int], key: str) -> float:
    return build_mean(scores) if key == ALL_LINES else float(scores[key])


def rubric_mean(table: Mapping[str, Mapping[str, int]], key: str) -> float | None:
    return _mean([line_value(table[prompt_id], key) for prompt_id in sorted(table)])


Compared = tuple[float | None, float | None, float | None, int | None]
"""(first value, second value, second minus first, prompts paired or None)."""


def paired_difference(
    first: Mapping[str, Mapping[str, int]], second: Mapping[str, Mapping[str, int]], key: str
) -> Compared:
    """The two sets' means over the prompts both had judged, and the mean difference."""
    common = sorted(set(first) & set(second))
    a = _mean([line_value(first[i], key) for i in common])
    b = _mean([line_value(second[i], key) for i in common])
    differences = [line_value(second[i], key) - line_value(first[i], key) for i in common]
    return a, b, _mean(differences), len(common)


def retest_of(sets: Sequence[SetData]) -> Retest | None:
    """The judge's test-retest over every chosen label's repeats (PD13)."""
    names: list[str] = []
    changes: dict[str, list[float]] = {key: [] for key in (*KEYS, ALL_LINES)}
    builds = scores = identical = 0
    for data in sets:
        if data.judge is None:
            continue
        for label in data.labels:
            if label.repeat_of != data.judge.name:
                continue
            common = sorted(set(label.scores) & set(data.judge.scores))
            if not common:
                continue
            names.append(f"{label.name} of {data.judge.name} in `{data.name}`")
            for prompt_id in common:
                before, after = data.judge.scores[prompt_id], label.scores[prompt_id]
                builds += 1
                for key in KEYS:
                    change = abs(after[key] - before[key])
                    changes[key].append(change)
                    scores += 1
                    identical += change == 0
                changes[ALL_LINES].append(abs(build_mean(after) - build_mean(before)))
    if not names:
        return None
    return Retest(
        labels=tuple(names),
        builds=builds,
        scores=scores,
        identical=identical,
        lines={key: cast(float, _mean(values)) for key, values in changes.items()},
    )


def _diffs(
    sets: Sequence[SetData],
    metrics: Sequence[Metric],
    difference: Callable[[SetData, SetData, Metric], Compared],
    test_retest: Callable[[Metric], float | None],
    replicates: tuple[str, str] | None,
) -> tuple[PairDiff, ...]:
    by_name = {data.name: data for data in sets}
    run_to_run: dict[str, float | None] = {}
    if replicates:
        x, y = by_name[replicates[0]], by_name[replicates[1]]
        for metric in metrics:
            _, _, found, _ = difference(x, y, metric)
            run_to_run[metric.key] = abs(found) if found is not None else None
    pairs: list[PairDiff] = []
    for first, second in combinations(sets, 2):
        noise_pair = replicates is not None and {first.name, second.name} == set(replicates)
        rows: list[DiffRow] = []
        for metric in metrics:
            a, b, found, paired = difference(first, second, metric)
            floor = Floor(test_retest(metric), run_to_run.get(metric.key))
            rows.append(
                DiffRow(
                    metric=metric,
                    first=a,
                    second=b,
                    difference=found,
                    floor=floor,
                    verdict=floor.verdict(found, noise_pair=noise_pair),
                    paired=paired,
                )
            )
        pairs.append(PairDiff(first.name, second.name, tuple(rows)))
    return tuple(pairs)


def _lint_difference(first: SetData, second: SetData, metric: Metric) -> Compared:
    a, b = first.lint_summary.metric(metric.key), second.lint_summary.metric(metric.key)
    return a, b, (b - a if a is not None and b is not None else None), None


def _rubric_scores(data: SetData) -> Mapping[str, Mapping[str, int]]:
    return data.judge.scores if data.judge else {}


def _rubric_difference(first: SetData, second: SetData, metric: Metric) -> Compared:
    return paired_difference(_rubric_scores(first), _rubric_scores(second), metric.key)


def agreement_of(data: SetData) -> list[Agreement]:
    found: list[Agreement] = []
    for label in data.labels:
        if label.repeat_of is not None:
            continue
        common = sorted(set(label.scores) & set(data.owner))
        if not common:
            continue
        lines: dict[str, tuple[float, float, float]] = {}
        for key in (*KEYS, ALL_LINES):
            keys = KEYS if key == ALL_LINES else (key,)
            gaps = [
                label.scores[prompt_id][each] - data.owner[prompt_id].scores[each]
                for prompt_id in common
                for each in keys
            ]
            lines[key] = (
                sum(1 for gap in gaps if gap == 0) / len(gaps),
                sum(1 for gap in gaps if abs(gap) <= 1) / len(gaps),
                sum(gaps) / len(gaps),
            )
        owner_anchors = sorted(
            {anchors for prompt_id in common if (anchors := data.owner[prompt_id].anchors)}
        )
        found.append(
            Agreement(
                set=data.name,
                label=label.name,
                identity=label.identity,
                owner_anchors=tuple(owner_anchors),
                builds=len(common),
                lines=lines,
            )
        )
    return found


def pair_agreement_of(
    owners: Sequence[PairOwner], judges: Sequence[PairJudge]
) -> list[PairAgreement]:
    found: list[PairAgreement] = []
    for owner in owners:
        for judge in judges:
            if {judge.first, judge.second} != {owner.first, owner.second}:
                continue
            agree = disagree = tie = no_verdict = 0
            for prompt_id, picked in sorted(owner.picks.items()):
                outcome = judge.outcomes.get(prompt_id)
                if outcome == picked:
                    agree += 1
                elif outcome in (judge.first, judge.second):
                    disagree += 1
                elif outcome == "tie":
                    tie += 1
                else:
                    no_verdict += 1
            found.append(
                PairAgreement(
                    owner.sitting, judge.label, judge.directory, agree, disagree, tie, no_verdict
                )
            )
    return found


def _choose_label(
    name: str, labels: Sequence[Label], wanted: str | None
) -> tuple[Label | None, str] | str:
    if wanted is not None:
        label = next((each for each in labels if each.name == wanted), None)
        return (label, "judged") if label else (None, f"not judged under {wanted}")
    originals = [label for label in labels if label.repeat_of is None]
    if len(originals) > 1:
        return (
            f"{name} holds more than one judge label "
            f"({', '.join(each.name for each in originals)}); name one with --judge"
        )
    if not originals:
        return None, "not judged"
    return originals[0], "judged"


def command_line(
    set_names: Sequence[str], judge_label: str | None, replicates: tuple[str, str] | None
) -> str:
    parts = [
        "uv run python -m benchmarks.compare",
        *(f"{RESULTS_SOURCE}/{name}" for name in set_names),
    ]
    if judge_label:
        parts.append(f"--judge {judge_label}")
    if replicates:
        parts.append(f"--replicates {replicates[0]},{replicates[1]}")
    return " ".join(parts)


def build(
    set_dirs: Sequence[Path],
    *,
    judge_label: str | None,
    replicates: tuple[str, str] | None,
    results_root: Path,
) -> Comparison | str:
    """Read the sets and their records into a Comparison, or say in one line why not."""
    names = [path.name for path in set_dirs]
    repeated = sorted({name for name in names if names.count(name) > 1})
    if repeated:
        return f"{', '.join(repeated)} is named twice; compare a set with itself through a copy"
    if replicates is not None:
        unknown = [name for name in replicates if name not in names]
        if unknown:
            return f"--replicates names {', '.join(unknown)}, which is not among the compared sets"
        if replicates[0] == replicates[1]:
            return "--replicates names one set twice; it takes two compared sets"
    loaded: list[tuple[str, tuple[Result, ...]]] = []
    for path in set_dirs:
        try:
            results = read_set(path)
        except ManifestUnreadable as unreadable:
            return str(unreadable)
        if not results:
            return f"{path} holds no results with a manifest.json"
        loaded.append((path.name, results))
    prompts: dict[str, tuple[str, str]] = {}
    for name, results in loaded:
        for result in results:
            known = prompts.get(result.id)
            if known and known[0] != result.prompt:
                return (
                    f"{result.id} is {known[0]!r} in {known[1]} but {result.prompt!r} in {name}; "
                    "prompts are frozen, so one of the sets is broken"
                )
            prompts.setdefault(result.id, (result.prompt, name))
    reader = Reader(results_root)
    sets: list[SetData] = []
    for name, results in loaded:
        lint = reader.lint(name, results)
        labels = reader.labels(name, results)
        chosen = _choose_label(name, labels, judge_label)
        if isinstance(chosen, str):
            return chosen
        sets.append(
            SetData(
                name=name,
                results=results,
                lint=lint,
                lint_summary=summarise_lint(lint, _units(results)),
                labels=tuple(labels),
                judge=chosen[0],
                judge_state=chosen[1],
                owner=reader.owner_scores(name, results),
            )
        )
    by_name = {data.name: data for data in sets}
    pair_judges: list[PairJudge] = []
    pair_owners: list[PairOwner] = []
    for first, second in combinations(names, 2):
        for directory in (f"{first}--{second}", f"{second}--{first}"):
            pair_dir = results_root / PAIRWISE_DIR / directory
            if pair_dir.is_dir():
                pair_judges += reader.pair_judges(pair_dir, by_name)
                pair_owners += reader.pair_owners(pair_dir, by_name)
    pair_judges.sort(key=lambda judge: (judge.label, judge.directory))
    pair_owners.sort(key=lambda owner: (owner.sitting, owner.directory))
    retest = retest_of(sets)

    def rubric_retest(metric: Metric) -> float | None:
        return retest.lines.get(metric.key) if retest else None

    prompt_order = sorted(
        {(result.index, result.id) for _, results in loaded for result in results}
    )
    return Comparison(
        command=command_line(names, judge_label, replicates),
        sets=tuple(sets),
        judge_label=judge_label,
        replicates=replicates,
        lint_diffs=_diffs(
            sets,
            LINT_METRICS,
            _lint_difference,
            lambda _: None,
            replicates,
        ),
        rubric_diffs=_diffs(
            sets,
            RUBRIC_METRICS,
            _rubric_difference,
            rubric_retest,
            replicates,
        ),
        agreements=tuple(agreement for data in sets for agreement in agreement_of(data)),
        pair_judges=tuple(pair_judges),
        pair_owners=tuple(pair_owners),
        pair_agreements=tuple(pair_agreement_of(pair_owners, pair_judges)),
        retest=retest,
        excluded=tuple(sorted(reader.excluded)),
        prompts=tuple(prompt_order),
    )


def _zero(text: str) -> str:
    """A rounded zero printed without a sign."""
    stripped = text.lstrip("+-")
    return stripped if not any(digit in "123456789" for digit in stripped) else text


def percent(share: float | None) -> str:
    return "-" if share is None else _zero(f"{share:.1%}")


def number(value: float | None) -> str:
    return "-" if value is None else _zero(f"{value:.2f}")


def signed(value: float | None, *, share: bool) -> str:
    if value is None:
        return "-"
    if share:
        return _zero(f"{value * 100:+.1f}") + " pp"
    return _zero(f"{value:+.2f}")


def magnitude(value: float | None, *, share: bool) -> str:
    if value is None:
        return "-"
    return f"{_zero(f'{value * 100:.1f}')} pp" if share else number(value)


def counted(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"


def money(value: float | None) -> str:
    return "-" if value is None else f"${value:.2f}"


def short(value: str | None) -> str:
    return f"`{value[:HASH_WIDTH]}`" if value else "-"


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> list[str]:
    return [
        "| " + " | ".join(_cell(each) for each in header) + " |",
        "|" + "---|" * len(header),
        *("| " + " | ".join(_cell(each) for each in row) + " |" for row in rows),
    ]


def _distinct(values: Sequence[str | None]) -> str:
    found = sorted({value for value in values if value is not None})
    return ", ".join(found) if found else "-"


def _median(values: Sequence[float]) -> float | None:
    return statistics.median(values) if values else None


def _sets_section(sets: Sequence[SetData]) -> list[str]:
    def row(title: str, cell: Callable[[SetData], str]) -> list[str]:
        return [title, *(cell(data) for data in sets)]

    def arm(data: SetData) -> str:
        return _distinct(
            [
                SCHEMA_1_ARM if result.schema == 1 else f"{result.arm} ({short(result.arm_sha256)})"
                for result in data.results
            ]
        )

    def commit(data: SetData) -> str:
        return _distinct(
            [
                f"{short(result.commit)}" + (" (dirty)" if result.dirty else "")
                for result in data.results
                if result.commit
            ]
        )

    def seal(data: SetData) -> str:
        return _distinct(
            [SCHEMA_1_SEAL if result.schema == 1 else result.seal for result in data.results]
        )

    def delivered(data: SetData) -> str:
        count = sum(1 for result in data.results if result.status == DELIVERED)
        return f"{len(data.results)} prompts, {count} delivered"

    def cost(data: SetData) -> str:
        known = [result.cost_usd for result in data.results if result.cost_usd is not None]
        unknown = len(data.results) - len(known)
        return money(sum(known)) + (f" ({unknown} unknown)" if unknown else "")

    def wall_clock(data: SetData) -> str:
        seconds = [
            result.wall_clock_seconds
            for result in data.results
            if result.wall_clock_seconds is not None
        ]
        middle = _median(seconds)
        source = _distinct([result.wall_clock_source for result in data.results])
        return "-" if middle is None else f"{middle / 60:.1f} ({source})"

    def builds(data: SetData) -> str:
        counts = [result.build_count for result in data.results if result.build_count is not None]
        middle = _median([float(count) for count in counts])
        return "-" if middle is None else f"{middle:g}"

    rows = [
        row("manifest schema", lambda data: _distinct([str(r.schema) for r in data.results])),
        row("arm", arm),
        row("commit", commit),
        row("model", lambda data: _distinct([r.model for r in data.results])),
        row("Claude Code", lambda data: _distinct([r.claude_version for r in data.results])),
        row("seal", seal),
        row("prompts", delivered),
        row("author cost, latest attempts", cost),
        row("median wall clock, minutes", wall_clock),
        row("median builds", builds),
    ]
    return [
        "## The sets",
        "",
        *table(["", *(f"`{data.name}`" for data in sets)], rows),
        "",
    ]


def _share_cell(
    values: Sequence[float], builds: int, pick: Callable[[Sequence[float]], float]
) -> str:
    if not values:
        return NOT_MEASURED
    text = percent(pick(values))
    return text if len(values) == builds else f"{text} ({len(values)} of {builds} measured)"


def _diff_tables(diffs: Sequence[PairDiff], *, paired: bool) -> list[str]:
    lines: list[str] = []
    for pair in diffs:
        header = ["metric", f"`{pair.first}`", f"`{pair.second}`", "difference"]
        if paired:
            header.append("prompts paired")
        header += ["floor", "verdict"]
        rows: list[list[str]] = []
        for row in pair.rows:
            share = row.metric.share
            value = percent if share else number
            cells = [row.metric.title, value(row.first), value(row.second)]
            cells.append(signed(row.difference, share=share))
            if paired:
                cells.append(str(row.paired or 0))
            cells += [magnitude(row.floor.value, share=share), row.verdict]
            rows.append(cells)
        lines += [f"`{pair.second}` against `{pair.first}`:", "", *table(header, rows), ""]
    return lines


def _lint_section(comparison: Comparison) -> list[str]:
    sets = comparison.sets
    rows: list[list[str]] = []
    for check in CHECKS:
        cells = [f"{check} ({sets[0].lint_summary.units[check]})"]
        for data in sets:
            summary = data.lint_summary
            cells.append(
                f"{summary.clean[check]}/{summary.builds} clean, {summary.findings[check]} findings"
            )
        rows.append(cells)
    for title, values, pick in (
        ("raw share, median", "raw", _median),
        ("raw share, maximum", "raw", max),
        ("carve share, median", "carve", _median),
        ("carve share, maximum", "carve", max),
    ):
        rows.append(
            [
                title,
                *(
                    _share_cell(
                        cast(Sequence[float], getattr(data.lint_summary, values)),
                        data.lint_summary.builds,
                        cast(Callable[[Sequence[float]], float], pick),
                    )
                    for data in sets
                ),
            ]
        )
    rows.append(
        [
            "clean on all nine",
            *(f"{data.lint_summary.all_clean}/{data.lint_summary.builds}" for data in sets),
        ]
    )
    prompt_rows: list[list[str]] = []
    for index, prompt_id in comparison.prompts:
        cells = [str(index), prompt_id]
        for data in sets:
            record = data.lint.get(prompt_id)
            result = data.result(prompt_id)
            if record is not None:
                cells.append(
                    f"clean {record.clean_checks}/{len(CHECKS)}, {record.findings} findings, "
                    f"raw {percent(record.raw) if record.raw is not None else NOT_MEASURED}, "
                    f"carve {percent(record.carve) if record.carve is not None else NOT_MEASURED}"
                )
            elif result is None:
                cells.append("no result")
            elif result.status != DELIVERED:
                cells.append(result.status)
            else:
                cells.append("no lint.json")
        prompt_rows.append(cells)
    return [
        "## Lint",
        "",
        "Per check, `k/n clean, F findings`: the builds on which the check found nothing, of the "
        "delivered builds with a readable stored `lint.json`, and the findings summed over them. "
        "The shares are read from the same files.",
        "",
        *table(["check", *(f"`{data.name}`" for data in sets)], rows),
        "",
        *(
            [
                "Differences, per check against the noise floor (D7). Shares differ in "
                "percentage points.",
                "",
                *_diff_tables(comparison.lint_diffs, paired=False),
            ]
            if comparison.lint_diffs
            else []
        ),
        "Per prompt:",
        "",
        *table(["#", "id", *(f"`{data.name}`" for data in sets)], prompt_rows),
        "",
    ]


def _owner_mean(data: SetData, key: str) -> tuple[float | None, int]:
    table_ = {prompt_id: score.scores for prompt_id, score in data.owner.items()}
    return rubric_mean(table_, key), len(table_)


def _rubric_section(comparison: Comparison) -> list[str]:
    sets = comparison.sets
    lines = ["## The rubric", ""]
    lines.append(
        f"Judge label: `{comparison.judge_label}`."
        if comparison.judge_label
        else "Judge label: each set's one score label."
    )
    lines.append("")
    identities: list[Identity] = []
    for data in sets:
        if data.judge is None:
            lines.append(f"- `{data.name}`: {data.judge_state}")
            continue
        identity = data.judge.identity
        identities.append(identity)
        lines.append(
            f"- `{data.name}`: `{data.judge.name}`, model `{identity.model}`, anchors "
            f"{short(identity.anchors)}, instructions {short(identity.instructions)}, schema "
            f"{short(identity.schema)}"
        )
    lines.append("")
    if len(set(identities)) > 1:
        lines += [
            "**The sets were read by different judges** (model, anchors, instructions or schema "
            "differ), so their columns were read by different instruments.",
            "",
        ]
    rows: list[list[str]] = []
    for key in (*KEYS, ALL_LINES):
        cells = [TITLES[key]]
        for data in sets:
            if data.judge is None:
                cell = data.judge_state
            else:
                scores = data.judge.scores
                mean = rubric_mean(scores, key)
                cell = f"{number(mean)} (n={len(scores)})"
            owner_mean, owner_n = _owner_mean(data, key)
            if owner_n:
                cell += f"; owner {number(owner_mean)} (n={owner_n})"
            cells.append(cell)
        rows.append(cells)
    lines += [
        "Mean score per line over the builds judged `scored` with an unchanged schematic; the "
        "owner's mean over the builds they scored, where there are any.",
        "",
        *table(["line", *(f"`{data.name}`" for data in sets)], rows),
        "",
    ]
    if comparison.rubric_diffs:
        lines += [
            "Differences, paired by prompt: each set's mean over the prompts both had judged, and "
            "the mean of the second set's score minus the first's.",
            "",
            *_diff_tables(comparison.rubric_diffs, paired=True),
        ]
    for data in sets:
        lines += [f"Per prompt, `{data.name}`:", ""]
        if data.judge is None and not data.owner:
            lines += [f"{data.judge_state.capitalize()}.", ""]
            continue
        prompt_rows: list[list[str]] = []
        for index, prompt_id in comparison.prompts:
            if data.result(prompt_id) is None:
                continue
            judged = data.judge.scores.get(prompt_id) if data.judge else None
            status = (
                data.judge.statuses.get(prompt_id, "not judged") if data.judge else "not judged"
            )
            if status == SCORED and judged is None:
                status = "stale"
            owner = data.owner.get(prompt_id)
            cells = [str(index), prompt_id, status]
            for key in KEYS:
                cell = str(judged[key]) if judged else "-"
                if owner:
                    cell += f" / owner {owner.scores[key]}"
                cells.append(cell)
            prompt_rows.append(cells)
        lines += [*table(["#", "id", "judge", *KEYS], prompt_rows), ""]
    return lines


def _agreement_section(comparison: Comparison) -> list[str]:
    lines = ["## Agreement with the owner", ""]
    if not comparison.agreements and not comparison.pair_agreements:
        return [*lines, "The owner has scored no build a judge label scored.", ""]
    for agreement in comparison.agreements:
        identity = agreement.identity
        marked = (
            " (the owner scored against "
            f"{', '.join(short(each) for each in agreement.owner_anchors)})"
            if agreement.owner_anchors and agreement.owner_anchors != (identity.anchors,)
            else ""
        )
        lines += [
            f"`{agreement.label}` in `{agreement.set}`: model `{identity.model}`, anchors "
            f"{short(identity.anchors)}{marked}, {counted(agreement.builds, 'build')} in common.",
            "",
            *table(
                ["line", "exact", "within one", "judge minus owner"],
                [
                    [TITLES[key], percent(exact), percent(within), signed(gap, share=False)]
                    for key, (exact, within, gap) in agreement.lines.items()
                ],
            ),
            "",
        ]
    if comparison.pair_agreements:
        lines += [
            "Pairwise, the judge's winner against the owner's pick:",
            "",
            *table(
                [
                    "owner sitting",
                    "judge label",
                    "pair",
                    "agree",
                    "disagree",
                    "judge tie",
                    "no verdict",
                ],
                [
                    [
                        each.sitting,
                        each.label,
                        each.directory,
                        str(each.agree),
                        str(each.disagree),
                        str(each.tie),
                        str(each.no_verdict),
                    ]
                    for each in comparison.pair_agreements
                ],
            ),
            "",
        ]
    return lines


def _pairwise_section(comparison: Comparison) -> list[str]:
    lines = ["## Pairwise", ""]
    if not comparison.pair_judges and not comparison.pair_owners:
        return [*lines, "No pairwise judgement or owner sitting covers the compared sets.", ""]
    for first, second in combinations([data.name for data in comparison.sets], 2):
        pair = {first, second}
        judges = [judge for judge in comparison.pair_judges if {judge.first, judge.second} == pair]
        owners = [owner for owner in comparison.pair_owners if {owner.first, owner.second} == pair]
        if not judges and not owners:
            continue
        rows: list[list[str]] = []
        for judge in judges:
            outcomes = list(judge.outcomes.values())
            rows.append(
                [
                    f"judge `{judge.label}` ({judge.directory})",
                    str(outcomes.count(first)),
                    str(outcomes.count(second)),
                    str(outcomes.count("tie")),
                    str(outcomes.count("failed")),
                    str(outcomes.count("no-build") + outcomes.count("no-evidence")),
                    "-",
                ]
            )
        for owner in owners:
            picks = list(owner.picks.values())
            rows.append(
                [
                    f"owner `{owner.sitting}` ({owner.directory})",
                    str(picks.count(first)),
                    str(picks.count(second)),
                    "-",
                    "-",
                    "-",
                    str(owner.items - len(owner.picks)),
                ]
            )
        lines += [
            f"`{first}` and `{second}`:",
            "",
            *table(
                [
                    "by",
                    f"`{first}` wins",
                    f"`{second}` wins",
                    "ties",
                    "failed",
                    "no build",
                    "unanswered",
                ],
                rows,
            ),
            "",
        ]
        columns = [f"judge `{judge.label}`" for judge in judges] + [
            f"owner `{owner.sitting}`" for owner in owners
        ]
        prompt_rows: list[list[str]] = []
        for index, prompt_id in comparison.prompts:
            cells = [judge.outcomes.get(prompt_id, "-") for judge in judges]
            cells += [owner.picks.get(prompt_id, "-") for owner in owners]
            if all(cell == "-" for cell in cells):
                continue
            prompt_rows.append([str(index), prompt_id, *cells])
        lines += [*table(["#", "id", *columns], prompt_rows), ""]
    return lines


def _noise_section(comparison: Comparison) -> list[str]:
    lines = ["## Noise floor", ""]
    retest = comparison.retest
    if retest is None:
        lines += ["Judge test-retest: no repeat of the judge label was found.", ""]
    else:
        lines += [
            f"Judge test-retest: {', '.join(retest.labels)}; "
            f"{counted(retest.builds, 'build')} re-scored, "
            f"{retest.identical} of {retest.scores} line scores identical "
            f"({percent(retest.identical / retest.scores if retest.scores else None)}).",
            "",
            *table(
                ["line", "mean absolute change"],
                [[TITLES[key], number(value)] for key, value in retest.lines.items()],
            ),
            "",
        ]
    replicates = comparison.replicates
    if replicates is None:
        lines += ["Run-to-run: no replicate pair was named (`--replicates X,Y`).", ""]
    else:
        noise = next(
            (
                pair
                for pair in comparison.lint_diffs
                if {pair.first, pair.second} == set(replicates)
            ),
            None,
        )
        rubric = next(
            (
                pair
                for pair in comparison.rubric_diffs
                if {pair.first, pair.second} == set(replicates)
            ),
            None,
        )
        rows = [
            [row.metric.title, magnitude(row.floor.run_to_run, share=row.metric.share)]
            for pair in (noise, rubric)
            if pair is not None
            for row in pair.rows
        ]
        lines += [
            f"Run-to-run: the replicate pair `{replicates[0]}` and `{replicates[1]}`, the same arm "
            "run twice; each metric's absolute difference between them.",
            "",
            *table(["metric", "run-to-run"], rows),
            "",
        ]
    lines += [
        "The rule: a metric's floor is the larger of its judge test-retest change and its "
        "run-to-run difference, where each exists. A difference whose magnitude is above the "
        "floor is `beyond` it, otherwise `within`; with neither source it has `no floor`. Lint has "
        "no test-retest term, since it is deterministic given the build. The test-retest term is "
        "the change of one build's score, which is larger than the wobble of a set's mean over "
        "many builds, so as a floor for a difference of means it is conservative.",
        "",
    ]
    return lines


def render(comparison: Comparison) -> str:
    """The report's text; the only place a number is formatted."""
    names = ", ".join(data.name for data in comparison.sets)
    lines = [
        f"# Comparison: {names}",
        "",
        "Regenerate with:",
        "",
        "```",
        comparison.command,
        "```",
        "",
        "Every number here is read from the stored results; nothing is re-run.",
        "",
        *_sets_section(comparison.sets),
        *_lint_section(comparison),
        *_rubric_section(comparison),
        *_agreement_section(comparison),
        *_pairwise_section(comparison),
        *_noise_section(comparison),
        "## Not compared",
        "",
        *([f"- {each}" for each in comparison.excluded] or ["Nothing was left out."]),
        "",
    ]
    return "\n".join(lines)


def default_out(results_root: Path, names: Sequence[str]) -> Path:
    return results_root / COMPARE_DIR / f"{'--'.join(names)}.md"


def parse_arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="benchmarks.compare",
        description="Compare stored benchmark sets in one markdown report (P5 D8).",
    )
    parser.add_argument("sets", nargs="+", type=Path, help="set directories, in column order")
    parser.add_argument("--judge", default=None, help="the score label read from every set")
    parser.add_argument(
        "--replicates", default=None, help="X,Y: two compared sets whose difference is the noise"
    )
    parser.add_argument(
        "--results-root",
        type=Path,
        default=RESULTS_DIR,
        help="where judge/, owner/ and pairwise/ are read",
    )
    parser.add_argument("--out", type=Path, default=None, help="the report's path")
    return parser.parse_args(argv)


def usage(message: str) -> int:
    print(message, file=sys.stderr)
    return USAGE_EXIT


def main(argv: list[str]) -> int:
    arguments = parse_arguments(argv)
    replicates: tuple[str, str] | None = None
    if arguments.replicates is not None:
        named = [name.strip() for name in str(arguments.replicates).split(",")]
        if len(named) != 2 or not all(named):
            return usage("--replicates takes two set names: X,Y")
        replicates = (named[0], named[1])
    set_dirs = [path.expanduser().resolve() for path in arguments.sets]
    results_root = arguments.results_root.expanduser().resolve()
    comparison = build(
        set_dirs, judge_label=arguments.judge, replicates=replicates, results_root=results_root
    )
    if isinstance(comparison, str):
        return usage(comparison)
    out = (
        arguments.out.expanduser().resolve()
        if arguments.out
        else default_out(results_root, [path.name for path in set_dirs])
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(comparison), encoding=ENCODING)
    print(out)
    return 0
