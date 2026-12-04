"""The generator, read as the one artifact the blueprint author is handed.

Four things are tested here and nothing else. Completeness: every registered function appears
exactly once. Order: the headings follow the declared section order, and a module outside it
refuses. Budget: the file and every entry are under their ceilings, with the measured figures in
the failure so it says how far over. And the signature formatter, pinned against the three shapes
that `str(inspect.Signature)` renders badly.

What the prose has to say is `tests/test_reference_prose.py`'s, and the committed
`skills/baumeister/reference/api.md` plus `--check` is this file's golden, so nothing here pins
whole text.
"""

import re
import shutil
from pathlib import Path
from typing import Final

import pytest

import baumeister.api as api
from baumeister.api import Kind, Region, registration
from baumeister.blueprint import BuildContext, load_blueprint, run_blueprint
from baumeister.palette import PaletteTiers, Tier, default_tiers, load_tiers
from baumeister.reference import (
    BUDGET_TOKENS,
    ENTRY_BUDGET_TOKENS,
    REFERENCE_FILE,
    REFERENCE_PATH,
    REGENERATE,
    SKILL_DIR,
    ReferenceStale,
    ReferenceUnordered,
    check_skill,
    estimated_tokens,
    render_reference,
    signature_line,
)
from baumeister.reference.layout import SECTIONS, VALUES, WORKED_EXAMPLE
from baumeister.registry import default_registry

HEADING: Final = re.compile(r"(?m)^#### `([a-z_]+)`$")
CHAPTER: Final = re.compile(r"(?m)^## ")

OUTSIDE: Final = "tests.test_reference"


@pytest.fixture
def reference_markdown() -> str:
    return render_reference().markdown


def test_every_registered_name_appears_exactly_once_as_a_heading(reference_markdown: str) -> None:
    found = HEADING.findall(reference_markdown)

    assert sorted(found) == sorted(entry.name for entry in api.catalog())
    assert len(found) == len(set(found))


def test_the_headings_read_in_the_declared_section_order_then_by_name(
    reference_markdown: str,
) -> None:
    expected: list[str] = []
    for kind in Kind:
        for section in SECTIONS:
            expected.extend(
                sorted(found.name for found in api.catalog(kind) if found.module == section.module)
            )

    assert HEADING.findall(reference_markdown) == expected


def test_a_module_outside_the_declared_order_refuses_and_names_itself() -> None:
    def gazebo(b: BuildContext, region: Region) -> Region:
        """A throwaway primitive registered from a module the layout does not name."""
        return region

    gazebo.__module__ = OUTSIDE
    api.primitive(gazebo)
    try:
        with pytest.raises(ReferenceUnordered) as refusal:
            render_reference()
    finally:
        del registration._CATALOG["gazebo"]  # pyright: ignore[reportPrivateUsage]

    assert OUTSIDE in str(refusal.value)
    assert "gazebo" in str(refusal.value)


def test_the_whole_file_is_under_the_budget() -> None:
    made = render_reference()

    assert made.tokens <= BUDGET_TOKENS, (
        f"{made.characters:,} characters, about {made.tokens:,} estimated tokens, against a "
        f"budget of {BUDGET_TOKENS:,}"
    )


def test_no_single_entry_is_over_the_entry_budget() -> None:
    made = render_reference()

    over = {name: size for name, size in made.sizes.items() if size > ENTRY_BUDGET_TOKENS}

    assert not over, (
        f"{over} against a ceiling of {ENTRY_BUDGET_TOKENS:,} estimated tokens per entry; the "
        f"largest that fits is {max(made.sizes.values()):,}"
    )


def test_the_measured_figures_are_the_ones_the_summary_reports() -> None:
    made = render_reference()

    assert made.characters == len(made.markdown)
    assert made.tokens == estimated_tokens(made.markdown)
    assert made.entries == len(api.catalog())
    assert f"{made.entries} entries" in made.summary
    assert f"{BUDGET_TOKENS:,} budget" in made.summary


def test_the_estimate_is_conservative_and_never_called_a_count() -> None:
    assert estimated_tokens("") == 0
    assert estimated_tokens("x" * 35) == 10
    assert estimated_tokens("x" * 36) == 11


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        (
            "beam",
            "beam(b, region: Region, materials: Materials, *, role: Role = Role.PRIMARY) -> Region",
        ),
        (
            "ladder",
            'ladder(b, region: Region, *, facing: Direction, block: str | BlockState = "ladder")'
            " -> Region",
        ),
        (
            "flat_roof",
            "flat_roof(b, region: Region, materials: Materials, *, overhang: int = 1) -> Region",
        ),
    ],
)
def test_the_formatter_is_pinned_against_the_shapes_that_render_badly(
    name: str, expected: str
) -> None:
    found = api.entry(name)

    assert signature_line(found.name, found.signature) == expected


def test_a_signature_too_long_for_one_line_wraps_under_its_own_name() -> None:
    found = api.entry("gable_roof")

    lines = signature_line(found.name, found.signature).splitlines()

    assert len(lines) > 1
    assert lines[0].startswith("gable_roof(b, region: Region")
    assert all(line.startswith(" " * len("gable_roof(")) for line in lines[1:])
    assert lines[-1].endswith("-> Region")
    assert all(len(line) <= 100 for line in lines)


def test_b_keeps_its_place_and_loses_its_annotation() -> None:
    for found in api.catalog():
        line = signature_line(found.name, found.signature)

        assert line.startswith(f"{found.name}(b, ")
        assert "BuildContext" not in line


def test_no_signature_is_printed_the_way_inspect_prints_it(reference_markdown: str) -> None:
    assert "<Role.PRIMARY" not in reference_markdown
    assert "'Region'" not in reference_markdown


def test_every_group_intro_is_the_first_paragraph_of_its_own_module_docstring(
    reference_markdown: str,
) -> None:
    assert "The eight primitives that build the mass: solids, planes and members." in (
        reference_markdown
    )
    assert "The four roof families, one course loop, and every corner left to the finalizer." in (
        reference_markdown
    )


def test_the_contents_list_names_every_group_and_every_entry(reference_markdown: str) -> None:
    contents = reference_markdown.split("## Writing a blueprint")[0]

    for title in ("Massing", "Openings", "Roofs", "Interior", "Post-hoc"):
        assert f"[{title}](#{title.lower()})" in contents
    for found in api.catalog():
        assert f"`{found.name}`" in contents


def test_the_values_section_documents_every_type_the_layout_names(
    reference_markdown: str,
) -> None:
    for name in VALUES:
        assert f"### `{name}`" in reference_markdown


def test_the_block_vocabulary_lists_both_tiers_by_group_and_without_the_namespace(
    reference_markdown: str,
) -> None:
    tiers = default_tiers()
    vocabulary = chapter(reference_markdown, "The block vocabulary")
    listed = [line for line in vocabulary.splitlines() if line.startswith("- **")]

    for tier in (Tier.CORE, Tier.DECOR):
        assert f"### The {tier} tier" in vocabulary
        for group, names in tiers.groups[tier].items():
            assert any(line.startswith(f"- **{group}**") for line in listed)
            for name in names:
                assert name.removeprefix("minecraft:") in vocabulary
    assert all("minecraft:" not in line for line in listed)


def test_the_vocabulary_no_longer_says_a_palette_comes_from_one_tier(
    reference_markdown: str,
) -> None:
    """A style's mossy roof is decor over core walls, so the old sentence was false."""
    vocabulary = chapter(reference_markdown, "The block vocabulary")

    assert "from one tier" not in vocabulary
    assert "core and decor" in vocabulary


def chapter(markdown: str, title: str) -> str:
    """One `##` chapter of the document, cut on the heading rather than on the two characters."""
    return CHAPTER.split(markdown.split(f"## {title}", 1)[1], 1)[0]


def test_the_techniques_chapter_lists_every_technique_under_its_group(
    reference_markdown: str,
) -> None:
    """Written against the section order rather than a list of titles, so a later batch that
    registers a new group is covered without this test being edited again."""
    techniques = chapter(reference_markdown, "Techniques")
    contents = reference_markdown.split("## Writing a blueprint")[0]
    registered = api.catalog(Kind.TECHNIQUE)
    groups = [
        section
        for section in SECTIONS
        if any(found.module == section.module for found in registered)
    ]

    assert registered
    assert groups
    assert "None are registered yet" not in techniques
    for found in registered:
        assert f"#### `{found.name}`" in techniques
    for section in groups:
        assert f"### {section.title}" in techniques
        assert f"[{section.title}](#{section.title.lower().replace(' ', '-')})" in contents


SMALL_TIERS: Final = (
    "schema = 2\n"
    "[render]\n"
    "unrendered = [{unrendered}]\n"
    "[core]\n"
    'masonry = ["cobblestone"]\n'
    "[decor]\n"
    'light = ["sea_lantern"]\n'
)


def tiers_at(tmp_path: Path, *unrendered: str) -> PaletteTiers:
    written = tmp_path / "tiers.toml"
    listed = ", ".join(f'"{name}"' for name in unrendered)
    written.write_text(SMALL_TIERS.format(unrendered=listed), encoding="utf-8")
    return load_tiers(default_registry(), path=written)


def test_an_explicit_tier_file_is_what_the_vocabulary_is_read_from(tmp_path: Path) -> None:
    made = render_reference(tiers_at(tmp_path))
    vocabulary = chapter(made.markdown, "The block vocabulary")

    assert "cobblestone" in vocabulary
    assert "sea_lantern" in vocabulary
    assert "mossy_cobblestone" not in vocabulary


def test_a_tier_file_with_no_annotation_carries_no_does_not_draw_section(tmp_path: Path) -> None:
    made = render_reference(tiers_at(tmp_path))

    assert "Blocks that do not draw" not in made.markdown


def test_an_annotated_block_is_named_as_one_that_will_not_draw(tmp_path: Path) -> None:
    made = render_reference(tiers_at(tmp_path, "sea_lantern"))
    vocabulary = chapter(made.markdown, "The block vocabulary")

    assert "### Blocks that do not draw" in vocabulary
    assert "magenta placeholder" in vocabulary
    assert vocabulary.rstrip().endswith("sea_lantern")


def test_the_shipped_annotation_is_carried_into_the_committed_file() -> None:
    tiers = default_tiers()
    vocabulary = chapter(REFERENCE_PATH.read_text(encoding="utf-8"), "The block vocabulary")

    assert tiers.unrendered
    for name in tiers.unrendered:
        assert name.removeprefix("minecraft:") in vocabulary


def _copied(tmp_path: Path) -> Path:
    copy = tmp_path / "skill"
    shutil.copytree(SKILL_DIR, copy)
    return copy


def test_check_passes_against_the_committed_directory() -> None:
    made = check_skill()

    assert made.reference.entries == len(api.catalog())


def test_check_refuses_a_mutated_copy_and_names_the_command_that_fixes_it(
    tmp_path: Path,
) -> None:
    copy = _copied(tmp_path)
    reference = copy / REFERENCE_FILE
    reference.write_bytes(reference.read_bytes() + b"stray\n")

    with pytest.raises(ReferenceStale) as refusal:
        check_skill(copy)

    assert REGENERATE in str(refusal.value)
    assert str(copy) in str(refusal.value)


def test_check_refuses_a_directory_without_the_files_and_says_how_to_make_it(
    tmp_path: Path,
) -> None:
    with pytest.raises(ReferenceStale) as refusal:
        check_skill(tmp_path / "nothing")

    assert REGENERATE in str(refusal.value)


def test_every_catalog_entry_carries_its_docstring_whole(reference_markdown: str) -> None:
    for found in api.catalog():
        assert found.doc.splitlines()[0] in reference_markdown


def test_the_worked_example_in_the_reference_actually_builds(tmp_path: Path) -> None:
    """The one claim in this file a reader cannot check for themselves, so the suite checks it."""
    written = tmp_path / "cottage.py"
    written.write_text(WORKED_EXAMPLE + "\n", encoding="utf-8")

    grid = run_blueprint(load_blueprint(written), seed=1)

    assert grid.bounds() is not None
    assert len(grid) > 0
    assert all(event.label for event in grid.events), "the example places nothing raw"
