"""The building API written out as one markdown file an author can be handed on its own.

Two promises hold this package together. It reads and never writes: the generator is a pure
function from the catalog, the public surface and the shipped palette tiers to a string, and the
one place a file is touched is the caller that asks for `--out` or `--write`. And it starts no
process, reads no asset and touches no network, so every test for it sits in the fast lane with
no marker. For `--write` the package also reads its own styles directory, so the caller can
mirror it beside the reference.

The file it makes is effectively the prompt: it is the whole of what a blueprint author is given
before writing anything. That is why it is committed rather than built on demand, why a drift
check runs in CI, and why its size is held under a budget rather than watched.

This is the import surface. Nothing outside the package reaches into its modules.
"""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

from baumeister.palette import PaletteTiers, default_tiers
from baumeister.reference.budget import (
    BUDGET_TOKENS,
    ENTRY_BUDGET_TOKENS,
    estimated_tokens,
)
from baumeister.reference.errors import (
    ReferenceError,
    ReferenceOverBudget,
    ReferenceStale,
    ReferenceUndocumented,
    ReferenceUnordered,
)
from baumeister.reference.render import render, signature_line
from baumeister.reference.skill import (
    REFERENCE_FILE,
    SKILL_DIR,
    STYLES_DIR,
    SkillCopy,
    SkillDrift,
    check_skill,
    is_generated,
    skill_copy,
    skill_drift,
    walk_files,
)

REFERENCE_PATH: Final = SKILL_DIR / REFERENCE_FILE
"""Where the committed copy lives, relative to the repository root."""

REGENERATE: Final = "uv run baumeister reference --write"


@dataclass(frozen=True)
class Reference:
    """The generated reference and what it measures, so a caller never re-counts it."""

    markdown: str
    entries: int
    characters: int
    tokens: int
    """The conservative estimate from `budget.estimated_tokens`, not a tokenizer's count."""

    sizes: "MappingProxyType[str, int]"
    """Each catalog entry's own estimate, which is where a budget failure is locatable."""

    @property
    def summary(self) -> str:
        """The one line a human reads in a CI log to see the budget filling up over a phase."""
        return (
            f"{self.entries} entries, {self.characters:,} characters, about {self.tokens:,} "
            f"tokens of a {BUDGET_TOKENS:,} budget"
        )


def render_reference(tiers: PaletteTiers | None = None) -> Reference:
    """The whole reference, from the catalog, the public surface and the palette tiers.

    The tiers argument exists so a test can point the generator at a tier file of its own; every
    shipped caller takes the file that ships in the wheel.
    """
    rendered = render(tiers or default_tiers())
    sizes = {name: estimated_tokens(body) for name, body in rendered.entries.items()}
    reference = Reference(
        markdown=rendered.markdown,
        entries=len(rendered.entries),
        characters=len(rendered.markdown),
        tokens=estimated_tokens(rendered.markdown),
        sizes=MappingProxyType(sizes),
    )
    _within_budget(reference)
    return reference


def _within_budget(reference: Reference) -> None:
    over = sorted(
        (name for name, size in reference.sizes.items() if size > ENTRY_BUDGET_TOKENS),
        key=lambda name: -reference.sizes[name],
    )
    if over:
        worst = ", ".join(f"{name} at about {reference.sizes[name]:,}" for name in over)
        raise ReferenceOverBudget(
            f"{worst}, against a ceiling of {ENTRY_BUDGET_TOKENS:,} estimated tokens for any one "
            f"entry; shorten the docstring, or move the part a blueprint author does not need "
            f"into the module docstring, which the reference does not print"
        )
    if reference.tokens > BUDGET_TOKENS:
        raise ReferenceOverBudget(
            f"the reference is {reference.characters:,} characters, about {reference.tokens:,} "
            f"estimated tokens, against a budget of {BUDGET_TOKENS:,}; this file is the whole of "
            f"what a blueprint author is given, so something has to come out of it"
        )


__all__ = [
    "BUDGET_TOKENS",
    "ENTRY_BUDGET_TOKENS",
    "REFERENCE_FILE",
    "REFERENCE_PATH",
    "REGENERATE",
    "SKILL_DIR",
    "STYLES_DIR",
    "Reference",
    "ReferenceError",
    "ReferenceOverBudget",
    "ReferenceStale",
    "ReferenceUndocumented",
    "ReferenceUnordered",
    "SkillCopy",
    "SkillDrift",
    "check_skill",
    "estimated_tokens",
    "is_generated",
    "render_reference",
    "signature_line",
    "skill_copy",
    "skill_drift",
    "walk_files",
]
