"""The conditions that make the reference documentation rather than an API dump.

The reader of this file has never seen `src/`, has no access to this repository, and is judged on
whether they can write a building from the reference alone. Three things would quietly break
that, and each of them is cheap to state as a predicate:

- a docstring that cites a decision number, which is a dead end to someone who cannot open the
  document it names;
- a parameter with no clause anywhere saying what it means, which is a guess;
- a type in a signature that is documented nowhere, which is a guess about what to pass.

These read the catalog and the generated file directly rather than a list of names, so they cover
every primitive and technique whenever it landed, and a later batch cannot reintroduce the same
hole fifteen more times.
"""

import builtins
import re
from typing import Final

import pytest

import baumeister.api as api
from baumeister.api import CatalogEntry
from baumeister.reference import render_reference
from baumeister.reference.layout import EXTRAS, SHARED_PARAMETERS, VALUES

CITATION: Final = re.compile(r"\b(?:D|DP)\d+\b|\bADR-\d+\b")
CAPITALISED: Final = re.compile(r"(?<![.\w])[A-Z][A-Za-z0-9_]*\b")
"""A capitalised word, but not the member half of a `Role.PRIMARY` default."""
ENTRY_SIGNATURE: Final = re.compile(r"(?ms)^#### `[a-z_]+`\n\n```\n(.*?)\n```")
MEMBER_LINE: Final = re.compile(r"(?m)^- `(.+)`$")
CONTEXT: Final = "b"

FROM_TYPING: Final = frozenset(
    {"Iterator", "Iterable", "Sequence", "Mapping", "Any", "Self", "Random"}
)
"""Names a Python author already resolves without this file telling them."""

FIXES: Final = (
    "either name the parameter in the function's own docstring, one clause saying what it means "
    "and what its values or units are, or add it to SHARED_PARAMETERS in "
    "baumeister/reference/layout.py and explain it once in the Conventions prose"
)


def catalog() -> list[CatalogEntry]:
    return list(api.catalog())


@pytest.mark.parametrize("found", catalog(), ids=lambda found: found.name)
def test_no_registered_docstring_cites_a_decision_number(found: CatalogEntry) -> None:
    """The reader of this docstring has never seen docs/. A citation is a dead end to them."""
    cited = CITATION.findall(found.doc)

    assert not cited, (
        f"{found.name}'s docstring cites {', '.join(cited)}, which means nothing to a reader "
        f"outside this repository; move the reasoning to the module docstring or a comment, "
        f"neither of which the reference prints past a module's first paragraph"
    )


def test_nothing_the_reference_prints_cites_a_decision_number() -> None:
    """The same rule for every docstring the file renders, not only the registered ones."""
    markdown = render_reference().markdown
    cited = sorted(set(CITATION.findall(markdown)))

    assert not cited, (
        f"the generated reference carries {', '.join(cited)}; a value's docstring, a module's "
        f"first paragraph and the hand-written prose are all read by someone who cannot open the "
        f"document being cited"
    )


@pytest.mark.parametrize("found", catalog(), ids=lambda found: found.name)
def test_every_parameter_is_either_shared_or_named_in_its_own_docstring(
    found: CatalogEntry,
) -> None:
    """The one condition that says an author never has to guess a parameter."""
    unexplained = [
        name
        for name in found.signature.parameters
        if name != CONTEXT
        and name not in SHARED_PARAMETERS
        and not re.search(rf"\b{re.escape(name)}\b", found.doc)
    ]

    assert not unexplained, f"{found.name} never says what {', '.join(unexplained)} is; {FIXES}"


def test_every_type_in_a_registered_signature_is_documented() -> None:
    """A capitalised name in an annotation that is neither a builtin nor a value is a hole."""
    holes: dict[str, set[str]] = {}
    for found in api.catalog():
        for name in _undocumented(_signature_text(found)):
            holes.setdefault(name, set()).add(found.name)

    assert not holes, (
        f"{ {name: sorted(where) for name, where in holes.items()} } appear in a signature the "
        f"author reads and are documented nowhere; put each on baumeister.api and in VALUES in "
        f"baumeister/reference/layout.py, or take it out of the signature"
    )


def test_every_type_in_a_printed_signature_is_documented() -> None:
    """The same rule for the values section, which prints signatures of its own."""
    markdown = render_reference().markdown
    printed = ENTRY_SIGNATURE.findall(markdown) + MEMBER_LINE.findall(markdown)
    holes = sorted({name for line in printed for name in _undocumented(line)})

    assert not holes, (
        f"the reference prints {', '.join(holes)} in a signature and documents none of them; a "
        f"type an author is handed and cannot look up is exactly the guess this file removes"
    )


def test_the_shared_parameters_are_each_explained_once_in_the_conventions() -> None:
    conventions = render_reference().markdown.split("## Conventions")[1]

    for name in SHARED_PARAMETERS:
        assert f"**`{name}`**" in conventions


def test_every_shared_parameter_is_a_parameter_something_actually_takes() -> None:
    """A name explained once and used nowhere is prose the author reads for nothing."""
    taken = {name for found in api.catalog() for name in found.signature.parameters}

    assert set(SHARED_PARAMETERS) <= taken


def _signature_text(found: CatalogEntry) -> str:
    parts = [
        str(parameter.annotation)
        for name, parameter in found.signature.parameters.items()
        if name != CONTEXT
    ]
    return " ".join([*parts, str(found.signature.return_annotation)])


def _undocumented(text: str) -> set[str]:
    known = (
        set(VALUES)
        | set(EXTRAS)
        | FROM_TYPING
        | set(dir(builtins))
        | {found.name for found in api.catalog()}
        | {name for name in api.__all__ if name[:1].isupper()}
    )
    return {name for name in CAPITALISED.findall(text) if name not in known}
