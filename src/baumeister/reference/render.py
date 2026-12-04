"""The catalog, the values and the palette tiers, written out as markdown.

Three ideas carry this module.

**The order is declared and an undeclared module refuses.** `catalog()` sorts by kind then name,
which is right for a catalog and wrong for a document. The reference groups by the module a
function was registered in, in `layout.SECTIONS`, and a module outside that tuple raises rather
than being appended where nobody looks.

**The signature is reformatted, not printed.** `str(inspect.Signature)` renders annotations as
quoted strings and enum defaults as their `repr`, which produces a line no author can copy. The
formatter here drops the quotes, writes an enum default as `Role.PRIMARY`, and leaves `b` its
position but not its annotation, because the conventions section says once what `b` is and
repeating it on every entry costs a few hundred tokens to say nothing.

**Nothing on the import surface goes undocumented.** Every name in `baumeister.api.__all__` is a
catalog entry, a value, an error or a named extra, and a name that is none of those raises. That
is what makes the file's promise, that the author never has to guess, a condition rather than a
hope.
"""

from __future__ import annotations

import enum
import importlib
import inspect
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from inspect import Parameter, Signature
from types import MappingProxyType
from typing import Final, cast

import baumeister.api as api
from baumeister import __version__
from baumeister.api import CatalogEntry, Kind
from baumeister.blueprint import API_VERSION
from baumeister.palette import LISTED, PaletteTiers
from baumeister.reference import layout
from baumeister.reference.errors import ReferenceUndocumented, ReferenceUnordered

WIDTH: Final = 96
CONTEXT: Final = "b"
NAMESPACE: Final = "minecraft:"
RECEIVERS: Final = frozenset({"self", "cls"})


@dataclass(frozen=True)
class Chapter:
    """One `##` section of the document: what the contents list calls it, and what is under it."""

    title: str
    body: str
    rows: tuple[str, ...] = ()
    """Extra contents lines, already indented, for a chapter with groups under it."""


@dataclass(frozen=True)
class Rendered:
    """The document, and the markdown of each catalog entry so the budget can be read per entry."""

    markdown: str
    entries: Mapping[str, str]


def render(tiers: PaletteTiers) -> Rendered:
    """The whole reference. Raises when the catalog or the import surface outruns the layout."""
    _check_surface()
    primitives, primitive_rows, primitive_bodies = _kind(
        Kind.PRIMITIVE, layout.PRIMITIVES_INTRO, layout.PRIMITIVES_EMPTY
    )
    techniques, technique_rows, technique_bodies = _kind(
        Kind.TECHNIQUE, layout.TECHNIQUES_INTRO, layout.TECHNIQUES_EMPTY
    )
    chapters = (
        Chapter("Writing a blueprint", layout.WRITING_A_BLUEPRINT),
        Chapter("A worked example", _worked_example()),
        Chapter("Coordinates and block states", layout.COORDINATES),
        Chapter("Values", _values()),
        Chapter("Conventions", _conventions()),
        Chapter("The block vocabulary", _vocabulary(tiers)),
        Chapter("The raw escape hatch", layout.RAW_HATCH),
        Chapter("Primitives", primitives, primitive_rows),
        Chapter("Techniques", techniques, technique_rows),
    )
    return Rendered(
        markdown=_document(chapters),
        entries=MappingProxyType({**primitive_bodies, **technique_bodies}),
    )


def signature_line(name: str, signature: Signature) -> str:
    """One readable call line: `b` bare, annotations unquoted, enum defaults as `Type.MEMBER`."""
    parts = list(_parameters(signature))
    returns = _annotation(signature.return_annotation)
    tail = f") -> {returns}" if returns else ")"
    flat = f"{name}({', '.join(parts)}{tail}"
    if len(flat) <= WIDTH:
        return flat
    return _wrapped(name, parts, tail)


def _document(chapters: Sequence[Chapter]) -> str:
    blocks = [
        layout.FRONT_MATTER,
        f"# {layout.TITLE}",
        _header(),
        layout.OPENING,
        _contents(chapters),
    ]
    for chapter in chapters:
        blocks.append(f"## {chapter.title}")
        blocks.append(chapter.body)
    return "\n\n".join(blocks) + "\n"


def _header() -> str:
    counts = ", ".join(
        f"{len(api.catalog(kind))} {kind}{'' if len(api.catalog(kind)) == 1 else 's'}"
        for kind in Kind
    )
    return (
        f"baumeister {__version__}, API version {API_VERSION}, {counts}.\n"
        f"Generated from the code by `uv run baumeister reference`; it is never edited by hand,\n"
        f"because a docstring is the only place any of it is written down."
    )


def _contents(chapters: Sequence[Chapter]) -> str:
    lines = ["## Contents", ""]
    for chapter in chapters:
        lines.append(f"- [{chapter.title}]({_anchor(chapter.title)})")
        lines.extend(chapter.rows)
    return "\n".join(lines)


def _anchor(title: str) -> str:
    kept = [character for character in title.lower() if character.isalnum() or character in " -"]
    return "#" + "".join(kept).replace(" ", "-")


def _kind(kind: Kind, intro: str, empty: str) -> tuple[str, tuple[str, ...], dict[str, str]]:
    """The chapter body for one kind, its contents rows, and each entry's own markdown."""
    grouped = _grouped(kind)
    if not grouped:
        return f"{intro}\n\n{empty}", (), {}
    blocks = [intro]
    rows: list[str] = []
    bodies: dict[str, str] = {}
    for section, entries in grouped:
        blocks.append(f"### {section.title}")
        blocks.append(_module_intro(section.module))
        names = ", ".join(f"`{found.name}`" for found in entries)
        rows.append(f"  - [{section.title}]({_anchor(section.title)}): {names}")
        for found in entries:
            body = _entry(found)
            bodies[found.name] = body
            blocks.append(body)
    return "\n\n".join(blocks), tuple(rows), bodies


def _grouped(kind: Kind) -> tuple[tuple[layout.Section, tuple[CatalogEntry, ...]], ...]:
    entries = api.catalog(kind)
    declared = {section.module: section for section in layout.SECTIONS}
    for found in entries:
        if found.module not in declared:
            raise ReferenceUnordered(
                f"{found.name} is registered in {found.module}, which the reference's section "
                f"order does not name; add it to SECTIONS in baumeister/reference/layout.py with "
                f"the heading it should read under, so the document's order stays a decision "
                f"rather than an accident of the import graph"
            )
    grouped: list[tuple[layout.Section, tuple[CatalogEntry, ...]]] = []
    for section in layout.SECTIONS:
        inside = tuple(found for found in entries if found.module == section.module)
        if inside:
            grouped.append((section, inside))
    return tuple(grouped)


def _module_intro(name: str) -> str:
    """The first paragraph of the module's own docstring, so a group's intro cannot drift."""
    doc = inspect.getdoc(importlib.import_module(name)) or ""
    return " ".join(doc.split("\n\n")[0].split())


def _entry(found: CatalogEntry) -> str:
    return (
        f"#### `{found.name}`\n\n"
        f"```\n{signature_line(found.name, found.signature)}\n```\n\n"
        f"{found.doc}"
    )


def _worked_example() -> str:
    return "\n\n".join(
        (
            layout.WORKED_EXAMPLE_INTRO,
            f"```python\n{layout.WORKED_EXAMPLE}\n```",
            layout.WORKED_EXAMPLE_NOTES,
        )
    )


def _values() -> str:
    blocks = [layout.VALUES_INTRO]
    for name in layout.VALUES:
        blocks.append(_value(name))
    blocks.append("### Also exported")
    blocks.append(_extras())
    return "\n\n".join(blocks)


def _value(name: str) -> str:
    found = getattr(api, name, None)
    if found is None:
        raise ReferenceUndocumented(
            f"the reference's values section names {name}, which baumeister.api does not export; "
            f"export it or take it out of VALUES in baumeister/reference/layout.py"
        )
    lines = [f"### `{name}`"]
    if not isinstance(found, type):
        lines.append(_alias(name, found))
        return "\n\n".join(lines)
    value: type[object] = found
    lines.append(_class_doc(name, value))
    if issubclass(value, enum.Enum):
        lines.append(_enum_members(name, value))
    rendered = list(_members(name, value))
    if rendered:
        lines.append("\n\n".join(rendered))
    return "\n\n".join(lines)


def _enum_members(name: str, value: type[enum.Enum]) -> str:
    return "Members: " + ", ".join(f"`{name}.{member.name}`" for member in value) + "."


def _alias(name: str, found: object) -> str:
    prose = layout.ALIASES.get(name)
    if prose is None:
        raise ReferenceUndocumented(
            f"{name} is a type alias, which carries no docstring, and ALIASES in "
            f"baumeister/reference/layout.py has no sentence for it"
        )
    return f"```\n{name} = {_bare_types(str(found))}\n```\n\n{prose}"


def _class_doc(name: str, found: type[object]) -> str:
    doc = inspect.cleandoc(found.__doc__ or "")
    if not doc.strip():
        raise ReferenceUndocumented(
            f"{name} has no docstring, and the values section is generated from docstrings; a "
            f"documented value with nothing to say is worse than one that is missing"
        )
    return doc


def _members(owner: str, value: type[object]) -> Iterator[str]:
    receiver = _receiver(owner)
    for name, attribute in cast(Mapping[str, object], vars(value)).items():
        if name.startswith("_") or f"{owner}.{name}" in layout.HIDDEN:
            continue
        rendered = _member(value, owner, receiver, name, attribute)
        if rendered is not None:
            yield rendered


def _member(
    value: type[object], owner: str, receiver: str, name: str, attribute: object
) -> str | None:
    """One documented member, labelled the way it is called: on the type, or on an instance."""
    if isinstance(attribute, classmethod | staticmethod):
        bound = cast(Callable[..., object], getattr(value, name))
        return _member_line(f"{owner}.{name}", bound)
    if isinstance(attribute, property):
        getter = attribute.fget
        if getter is None:
            return None
        return _member_line(f"{receiver}.{name}", getter, call=False)
    if inspect.isfunction(attribute):
        return _member_line(f"{receiver}.{name}", attribute)
    return None


def _member_line(
    label: str,
    function: Callable[..., object],
    *,
    call: bool = True,
) -> str | None:
    """A member with no docstring is left out rather than printed as an empty row."""
    doc = inspect.getdoc(function)
    if not doc or not doc.strip():
        return None
    signature = inspect.signature(function)
    parameters = list(signature.parameters.values())
    if parameters and parameters[0].name in RECEIVERS:
        signature = signature.replace(parameters=parameters[1:])
    if call:
        line = f"{label}({', '.join(_parameters(signature))}){_returns(signature)}"
    else:
        line = f"{label}{_returns(signature)}"
    body = "\n".join(f"  {part}" if part else "" for part in doc.splitlines())
    return f"- `{line}`\n\n{body}"


def _returns(signature: Signature) -> str:
    returns = _annotation(signature.return_annotation)
    return f" -> {returns}" if returns else ""


def _receiver(name: str) -> str:
    """`MaterialSet` reads back as `material_set`, so a member line reads like calling code."""
    letters = [
        f"_{character.lower()}" if character.isupper() and index else character.lower()
        for index, character in enumerate(name)
    ]
    return "".join(letters)


def _extras() -> str:
    lines: list[str] = []
    for name in api.__all__:
        gloss = layout.EXTRAS.get(name)
        if gloss is not None:
            lines.append(f"- `{name}`: {gloss}")
    return "\n".join(lines)


def _conventions() -> str:
    return f"{layout.CONVENTIONS}\n\n{_errors()}"


def _errors() -> str:
    lines: list[str] = []
    for name in sorted(_error_names()):
        found = cast(type, getattr(api, name))
        summary = (inspect.getdoc(found) or "").strip().splitlines()[0]
        lines.append(f"- `{name}`: {summary}")
    return "\n".join(lines)


def _error_names() -> set[str]:
    return {
        name
        for name in api.__all__
        if isinstance(getattr(api, name), type) and issubclass(getattr(api, name), Exception)
    }


def _check_surface() -> None:
    documented = (
        {found.name for found in api.catalog()}
        | set(layout.VALUES)
        | _error_names()
        | set(layout.EXTRAS)
    )
    missing = sorted(set(api.__all__) - documented)
    if missing:
        raise ReferenceUndocumented(
            f"baumeister.api exports {', '.join(missing)}, and the reference documents none of "
            f"them; every public name is a catalog entry, a value in VALUES, an ApiError or a "
            f"line in EXTRAS, because a name an author can import and cannot look up is the "
            f"guess this file exists to remove"
        )


def _vocabulary(tiers: PaletteTiers) -> str:
    blocks = [layout.VOCABULARY_INTRO]
    for tier in LISTED:
        blocks.append(f"### The {tier} tier")
        groups = tiers.groups[tier]
        blocks.append(
            "\n".join(
                f"- **{group}**: {', '.join(_bare(name) for name in names)}"
                for group, names in groups.items()
                if names
            )
        )
    if tiers.unrendered:
        blocks.append("### Blocks that do not draw")
        blocks.append(layout.UNRENDERED_INTRO)
        blocks.append(", ".join(sorted(_bare(name) for name in tiers.unrendered)))
    return "\n\n".join(blocks)


def _bare(name: str) -> str:
    return name.removeprefix(NAMESPACE)


def _parameters(signature: Signature) -> Iterator[str]:
    """Every parameter, with the bare `*` put back in front of the keyword-only ones."""
    starred = False
    for parameter in signature.parameters.values():
        if parameter.kind is Parameter.VAR_POSITIONAL:
            starred = True
        if parameter.kind is Parameter.KEYWORD_ONLY and not starred:
            starred = True
            yield "*"
        yield _parameter(parameter)


def _parameter(parameter: Parameter) -> str:
    if parameter.kind is Parameter.VAR_POSITIONAL:
        return f"*{parameter.name}"
    if parameter.kind is Parameter.VAR_KEYWORD:
        annotation = _annotation(parameter.annotation)
        return f"**{parameter.name}: {annotation}" if annotation else f"**{parameter.name}"
    if parameter.name == CONTEXT:
        return CONTEXT
    annotation = _annotation(parameter.annotation)
    written = f"{parameter.name}: {annotation}" if annotation else parameter.name
    if parameter.default is Parameter.empty:
        return written
    return f"{written} = {_default(parameter.default)}"


def _annotation(annotation: object) -> str:
    if annotation is Parameter.empty or annotation is Signature.empty:
        return ""
    if isinstance(annotation, str):
        return annotation
    if isinstance(annotation, type):
        return annotation.__name__
    return _bare_types(str(annotation))


def _default(value: object) -> str:
    if isinstance(value, enum.Enum):
        return f"{type(value).__name__}.{value.name}"
    if isinstance(value, str):
        return f'"{value}"'
    return repr(value)


def _bare_types(text: str) -> str:
    """`baumeister.block.BlockState` is a name the author imports, not a path they type."""
    parts: list[str] = []
    for chunk in text.replace("[", "[ ").replace("]", " ]").split():
        parts.append(chunk.rpartition(".")[2] if "." in chunk else chunk)
    return " ".join(parts).replace("[ ", "[").replace(" ]", "]")


def _wrapped(name: str, parts: Sequence[str], tail: str) -> str:
    indent = " " * (len(name) + 1)
    lines: list[str] = []
    current = f"{name}("
    for index, part in enumerate(parts):
        piece = part + ("," if index < len(parts) - 1 else "")
        candidate = current + (" " if current.strip() and not current.endswith("(") else "") + piece
        if len(candidate) > WIDTH and not current.endswith("("):
            lines.append(current)
            current = indent + piece
            continue
        current = candidate
    lines.append(current + tail)
    return "\n".join(lines)
