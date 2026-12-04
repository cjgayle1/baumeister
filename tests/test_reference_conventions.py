"""The conventions an author should not have to buy with a build cycle, asserted one by one.

A prose test earns its keep here for a reason this repository has already paid for once. The
reference is the whole of what a blueprint author is given, and the first author handed it spent
four probe builds recovering things the library knew and did not say: which way a stair's `facing`
points, where a roof's eave and ridge land, that `box` takes air, that `frame` on a flat region is
a ring and not a slab. Every one of those cost a build cycle. A later edit that tidied one of these
sentences away would cost the next author the same cycle, silently, and the only place that would
show up is in a gate score.

So each row names a convention and a pattern that matches the **fact** rather than the wording.
The patterns are deliberately loose about phrasing and strict about the load-bearing words, so
prose can be rewritten and the test still says whether the fact survived.
"""

import re
from typing import Final

import pytest

from baumeister.reference import render_reference

MARKDOWN: Final = render_reference().markdown

CONVENTIONS: Final[tuple[tuple[str, str], ...]] = (
    (
        "K1 a stair's facing is the direction the surface ascends toward",
        r"facing`? is the direction the surface ascends toward",
    ),
    ("K1 stated with an eave to read it against", r"falling to the north carries `facing=south`"),
    ("K2 the eave lands one course above the wall top", r"eave lands one course\s+above the wall"),
    ("K2 the overhang reaches all four sides", r"`overhang` cells outside on all four sides"),
    ("K2 the returned region includes the overhang", r"returns includes that overhang"),
    ("K2 the ridge arithmetic", r"eave \+ \(\(span - 1\) // 2\) \* pitch"),
    ("K2 what span means", r"span`? the footprint across the\s+slope axis plus twice the overhang"),
    ("K3 an upper storey needs a knee wall", r"upper storey needs a knee wall"),
    ("K3 the deck goes below the eave", r"lay the deck below the eave"),
    ("K4 box accepts air", r'`"air"` is a material here like any other'),
    (
        "K5 walls on one course draws the ring",
        r"one course tall this draws that course's\s+perimeter ring",
    ),
    ("K5 frame counts axes and not faces", r"near the region on two of its three \*\*axes\*\*"),
    (
        "K5 and so is a ring on a flat region",
        r"the perimeter ring `walls` draws and not a solid slab",
    ),
    (
        "K6 scatter refuses a shape change",
        r"substitution that would change a cell's shape is refused",
    ),
    ("K6 with dirt path named", r"`dirt_path` cannot become `gravel`"),
    ("K7 support_of is the weaker question", r"weaker half of what `place` asks"),
    (
        "K8 one scale per build, and what it is",
        r"`1024` divided by the longest side of its\s+bounding box",
    ),
    ("K8 the floor and the ceiling on it", r"floored at 8 pixels a block and capped at 48"),
    ("K8 up to 21 on the longest side sits at the cap", r"21 blocks or fewer"),
    ("K8 so ground inside that costs nothing", r"ground\s+inside that costs nothing"),
    (
        "K8 past it the ground costs detail in every view",
        r"Past 21 the scale falls[\s\S]{0,120}costs detail in every\s+view",
    ),
    ("K9 query and the view names answer in build space", r"read back is in build space"),
    (
        "K9 the cut and section names carry those numbers",
        r"`cut_y06` or\s+a `sec_x04` is a build-space one",
    ),
    (
        "K9 the default set is per storey plus a section",
        r"one cutaway per storey found in the build and one section",
    ),
    (
        "K9 query stats prints the offset on its origin row",
        r"query stats`?\s+prints[\s\S]{0,80}`origin`",
    ),
    ("K9 and lint prints both frames", r"lint prints every location in\s+both frames"),
    ("K10 a blueprint can print", r"ordinary Python, so it can `print`"),
    (
        "K11 the palette count is what you choose, not what gets placed",
        r"count is of what you choose,\s+not of what gets placed",
    ),
    ("K11 and is not the number a build reports", r"two numbers are not the same number"),
    (
        "K12 trim is a role and ends is a parameter",
        r"A role is a set a call draws from, never a parameter",
    ),
    ("K12 declare trim as a full block or a slab", r"trim`? as a full block or a slab"),
    ("K12 or the ridge has no facing", r"ridge drawn from stairs is written with no\s+facing"),
    (
        "K13 the flat-wall check reads every course a room stands in",
        r"at every course a room stands in, from a storey's floor up to its ceiling",
    ),
    (
        "K13 so a roof slope and a plinth ring read as faces",
        r"roof slope, a plinth ring, gable\s+fill and a terrace edge all sit at courses a room "
        r"stands in",
    ),
    (
        "K13 the threshold is a run of nine",
        r"nine or more positions long is a finding; eight\s+is not",
    ),
    ("K13 depth means occlusion and not material", r"Depth means occlusion, not material"),
    (
        "K13 with the things that do not break a run named",
        r"quoin in a second stone at the same\s+depth",
    ),
    (
        "K13 the three kinds a finding names",
        r"`wall` has room air behind it.*`roof` is a run mostly made of",
    ),
    ("K13 and the fix has to be deterministic", r"you do about it has to be deterministic"),
    ("K14 reserve takes one bay or several", r"takes one bay or a list of them"),
    ("K14 a quoin writes nothing inside a bay", r"writes nothing inside a bay"),
    (
        "K14 a plinth and an apron keep the ground in front of one clear",
        r"write nothing in the ground in front\s+of a bay",
    ),
    ("K14 a row and a relief cut the run", r"cut the run at every bay"),
    (
        "K14 a stretch that holds nothing is refused",
        r"too short to hold one opening or one band is\s+refused",
    ),
    (
        "K14 and a blank stretch is asked for by growing the bay",
        r"grow the bay to the\s+wall's end",
    ),
    (
        "K15 what dresses a region reaches around it and says how far",
        r"reach around it by\s+design, and each one's entry says how far",
    ),
)
"""One row per convention: what it says, and a pattern that matches the fact and not the wording."""


@pytest.mark.parametrize(
    ("convention", "pattern"), CONVENTIONS, ids=[row[0] for row in CONVENTIONS]
)
def test_the_reference_states_the_convention(convention: str, pattern: str) -> None:
    assert re.search(pattern, MARKDOWN), (
        f"the reference no longer states {convention}; it was recovered by an author through a "
        f"probe build once and writing it down is what stops the next one paying for it again. "
        f"If the wording moved, move the pattern with it; if the fact moved, the behaviour "
        f"changed and this row is the place to say so"
    )


def test_the_load_bearing_one_is_a_general_convention_and_not_a_note_on_one_primitive() -> None:
    """K1 belongs where a person hand-building a slope looks, which is the coordinates chapter and
    not `stair_run`'s entry: it governs every stair a blueprint writes, not one call's parameter."""
    coordinates = MARKDOWN.partition("## Coordinates and block states")[2].partition("\n## ")[0]

    assert "the direction the surface ascends toward" in coordinates


def test_every_convention_is_asserted_somewhere_in_the_table() -> None:
    """A parametrized test over nothing passes, which is how this file could rot in silence."""
    named = {row[0].split()[0] for row in CONVENTIONS}

    assert named == {f"K{number}" for number in range(1, 16)}


def test_the_roofs_are_no_longer_said_to_be_the_only_calls_that_reach_outside() -> None:
    """Fourteen techniques reach around their region by design, so the old claim was false."""
    assert "The four roofs are the one exception" not in MARKDOWN
