"""The author's whole import surface, read as one thing.

This is the file that says what `from baumeister.api import ...` offers and what it does not.
It also holds what `API_VERSION` is and what a catalog entry looks like whatever is registered.
The catalog's contents are named where they are written, not here, so this file stays true as
each step adds to it.
"""

import re
from pathlib import Path
from types import ModuleType

import pytest

import baumeister.api as api
from baumeister.block import BlockState
from baumeister.blueprint import API_VERSION, load_blueprint

FIXTURES = Path("fixtures")

SHIPPED = (
    "hut.py",
    "gate_p1.py",
    "gate_p2.py",
    "gate_p2_defects.py",
    "coverage.py",
)


def sorting(name: str) -> tuple[int, str]:
    """Constants, then classes, then functions, which is how every package here writes `__all__`."""
    if name.isupper():
        return (0, name)
    if name[:1].isupper():
        return (1, name)
    return (2, name)


def test_all_is_sorted_the_way_every_other_package_sorts_it() -> None:
    assert list(api.__all__) == sorted(api.__all__, key=sorting)


def test_all_names_exactly_the_public_names_of_the_module() -> None:
    public = {
        name
        for name, value in vars(api).items()
        if not name.startswith("_") and not isinstance(value, ModuleType)
    }

    assert set(api.__all__) == public


def test_every_exported_name_resolves() -> None:
    for name in api.__all__:
        assert getattr(api, name) is not None


def test_the_vocabulary_reads_as_a_blueprint_author_would_write_it() -> None:
    region = api.Region.sized((0, 0, 0), width=15, height=4, length=12)
    materials = api.MaterialSet.of("cobblestone", trim="stripped_spruce_log")

    assert region.volume == 15 * 4 * 12
    assert region.inset(1, y=0).size == (13, 4, 10)
    assert region.face(api.Direction.UP).height == 1
    assert materials.blocks(api.Role.TRIM) == (BlockState("stripped_spruce_log"),)
    assert api.Direction.NORTH in api.HORIZONTAL
    assert issubclass(api.BadRegion, Exception)


def test_the_catalog_is_well_formed_whatever_is_in_it() -> None:
    entries = api.catalog()
    names = [found.name for found in entries]

    assert len(set(names)) == len(names)
    assert entries == tuple(sorted(entries, key=lambda found: (str(found.kind), found.name)))
    for found in entries:
        assert next(iter(found.signature.parameters), None) == "b"
        assert found.doc.strip()


def test_every_entry_comes_back_under_its_own_kind_and_under_no_other() -> None:
    for kind in api.Kind:
        for found in api.catalog(kind):
            assert found.kind is kind
    assert sum(len(api.catalog(kind)) for kind in api.Kind) == len(api.catalog())


def test_the_api_version_is_one() -> None:
    assert API_VERSION == 1


@pytest.mark.parametrize("name", SHIPPED)
def test_every_shipped_fixture_blueprint_loads_at_version_one(name: str) -> None:
    loaded = load_blueprint(FIXTURES / name)

    assert callable(loaded.build)


def test_every_exported_error_is_an_api_error() -> None:
    """One name covers the whole refusal surface, which is what the reference says in a sentence.

    Without the base exported, that sentence has to enumerate the leaves, which is both longer
    and less true: a leaf added later would not be in it.
    """
    errors = [
        name
        for name in api.__all__
        if isinstance(getattr(api, name), type) and issubclass(getattr(api, name), Exception)
    ]

    assert "ApiError" in errors
    for name in errors:
        assert issubclass(getattr(api, name), api.ApiError), name


STANDARD = frozenset({"None", "Sequence"})
"""Names a Python author already has without this package: `None`, and the abstract collection
types a signature takes a list or a tuple under. `tests/test_reference_prose.py` exempts the same
set from the reference's own rule, for the same reason."""


def test_every_type_in_a_registered_signature_is_importable_from_here() -> None:
    """A signature the author reads names nothing they cannot get from this one import."""
    written = " ".join(
        str(parameter.annotation)
        for found in api.catalog()
        for name, parameter in found.signature.parameters.items()
        if name != "b"
    )

    for name in re.findall(r"(?<![.\w])[A-Z][A-Za-z0-9_]*", written):
        assert name in STANDARD or hasattr(api, name), name
