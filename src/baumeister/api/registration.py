"""What makes a function part of the building API, and what makes its writes attributable.

A technique is a plain function marked by a decorator, and the catalog is generated from the
code, so it cannot drift from what actually exists (D6). The reference generator, lint's raw
count and later the studio all read the same catalog.

One decorator does two jobs, because D6's rule and D3's rule are the same rule read from two
ends: a function in the catalog is API-native, and API-native is what its writes are labelled as.
At import the decorator records the function; at call time it pushes the function's name onto the
context's label stack, so every cell written beneath it carries that name on its placement event.
A second mechanism for attribution would be a second thing to keep in step with the catalog.

The label is the innermost registered function (DP7). A technique that calls a primitive leaves
the primitive's name on the cell, because that names what actually wrote it. Lint's raw share
does not care which name it is, only that there is one: a cell with no label was written straight
through `b.set_block` or `b.fill` by the blueprint, and that is a raw placement.

Registration refuses at import, which is the cheapest place to catch any of it: a function whose
first parameter is not `b` (D16), a function with no docstring, because the reference the gate
measures is generated from docstrings and an empty row is worse than a failed import (DP8), and a
name already in the catalog.

The catalog comes out sorted by kind then name, not in import order (DP9), so the reference's
order is a property of the code rather than of the import graph.
"""

from __future__ import annotations

import difflib
import functools
import inspect
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from inspect import Signature
from typing import Final, cast

from baumeister.api.errors import BadContext, NotRegisterable, UnknownRegistration
from baumeister.blueprint import BuildContext

CONTEXT: Final = "b"
SUGGESTIONS: Final = 3

Registerable = Callable[..., object]


class Kind(StrEnum):
    PRIMITIVE = "primitive"
    TECHNIQUE = "technique"


@dataclass(frozen=True)
class CatalogEntry:
    """One registered function, and everything the reference generator reads (D11)."""

    name: str
    kind: Kind
    signature: Signature
    doc: str
    module: str
    function: Callable[..., object]


_CATALOG: Final[dict[str, CatalogEntry]] = {}


def primitive[F: Registerable](function: F) -> F:
    """Registers a building primitive: a free function taking `b` first (D16)."""
    return _registered(function, Kind.PRIMITIVE)


def technique[F: Registerable](function: F) -> F:
    """Registers a named technique: a free function taking `b` first (D6, D16)."""
    return _registered(function, Kind.TECHNIQUE)


def catalog(kind: Kind | None = None) -> tuple[CatalogEntry, ...]:
    """Everything registered, sorted by kind then name (DP9), or one kind of it."""
    wanted = [found for found in _CATALOG.values() if kind is None or found.kind is kind]
    return tuple(sorted(wanted, key=_by_kind_then_name))


def entry(name: str) -> CatalogEntry:
    """One registered function by name, the way `Registry.entry` finds a block."""
    found = _CATALOG.get(name)
    if found is None:
        raise UnknownRegistration(f"nothing in the catalog goes by {name}{_suggestion(name)}")
    return found


def _registered[F: Registerable](function: F, kind: Kind) -> F:
    name = function.__name__
    _registerable(function, name, kind)
    wrapper = _labelling(function, name)
    _CATALOG[name] = CatalogEntry(
        name=name,
        kind=kind,
        signature=inspect.signature(function),
        doc=inspect.getdoc(function) or "",
        module=function.__module__,
        function=wrapper,
    )
    return cast(F, wrapper)


def _registerable(function: Registerable, name: str, kind: Kind) -> None:
    parameters = list(inspect.signature(function).parameters)
    if not parameters or parameters[0] != CONTEXT:
        raise NotRegisterable(
            f"a {kind} takes the build context first and calls it {CONTEXT}, and {name} takes "
            f"{_listed(parameters) or 'nothing'}; every registered function has one shape, so a "
            f"helper written inside a blueprint is promoted by a file move and a decorator"
        )
    if not (inspect.getdoc(function) or "").strip():
        raise NotRegisterable(
            f"{name} has no docstring, and the API reference the author reads is generated from "
            f"docstrings and signatures (D11); a registered function with none is an empty row"
        )
    taken = _CATALOG.get(name)
    if taken is not None:
        raise NotRegisterable(
            f"{name} is already registered as a {taken.kind} by {taken.module}, and the catalog "
            f"is keyed by name"
        )


def _labelling(function: Registerable, name: str) -> Registerable:
    @functools.wraps(function)
    def wrapper(*args: object, **kwargs: object) -> object:
        context = args[0] if args else None
        if not isinstance(context, BuildContext):
            raise BadContext(
                f"{name} takes the build context first, and it was called with "
                f"{'nothing' if not args else repr(context)}; a primitive is a free function, "
                f"so the call reads {name}(b, ...)"
            )
        with context.labelled(name):
            return function(*args, **kwargs)

    return wrapper


def _by_kind_then_name(found: CatalogEntry) -> tuple[str, str]:
    return (str(found.kind), found.name)


def _suggestion(name: str) -> str:
    close = difflib.get_close_matches(name, _CATALOG, n=SUGGESTIONS)
    if not close:
        return f"; the catalog holds {len(_CATALOG)} registered functions"
    return f"; did you mean {_listed(close)}?"


def _listed(values: Iterator[str] | list[str]) -> str:
    return ", ".join(values)
