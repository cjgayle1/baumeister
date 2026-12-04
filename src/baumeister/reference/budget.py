"""How big the reference is allowed to get, and how its size is estimated.

The generated file is effectively the prompt the blueprint author reads before it writes anything
(`docs/04-building-api.md`, Ergonomics), so its size is a property worth holding rather than
watching. Two ceilings hold it: one on the whole file, one on any single entry. The per-entry
ceiling is the one that bites first and in the right place, because a function drifting into an
essay is caught in the change that writes it rather than as a total that went over for no
locatable reason.

The budget is set for the end of the phase rather than for today's catalog. Fitting it to the
twenty-two primitives that exist now would leave it to fail somewhere in the middle of the
technique batches, with no warning and nobody who owned the number. The figures it was set from,
all measured rather than guessed:

- At 22 primitives and no techniques, the file is about 42,600 characters, an estimated 12,170
  tokens. The 22 entry bodies are 15,320 of those characters, a mean of 696 and a largest of
  1,452 for `stair_run`; the other 27,300 are the values, the block vocabulary, the worked
  example and the prose, which do not grow with the catalog.
- Fifteen techniques at the measured mean of 696 characters, plus their chapter's intro and
  contents rows, add about 11,300 characters. That projects the finished phase at roughly 53,900
  characters, an estimated 15,400 tokens.
- 18,000 leaves about 2,600 tokens of headroom at the end of the phase, a seventh of the budget,
  which is enough for technique docstrings that run fatter than a primitive's without being so
  loose that the number stops meaning anything. It is roughly nine percent of a 200k context, so
  the author reads the whole vocabulary and still has room to think.

There is no tokenizer in this tree and there will not be one: ADR-004 and ADR-011 keep model
machinery out of Baumeister entirely, and vendoring one vocabulary to measure a file read by a
different model would be a guess wearing a lab coat. The estimate is a character ratio, stated
below, and the exact character count is reported beside it so anyone with a tokenizer can
re-derive the real number without reading this module.
"""

import math
from typing import Final

CHARACTERS_PER_TOKEN: Final = 3.5
"""Below the 3.6 to 4.0 English prose runs at, so the estimate is high and the budget bites
early: it reports more tokens than a tokenizer would find."""

BUDGET_TOKENS: Final = 24_000
"""The whole file, projected to the end of the phase with room that is actually there.

Raised from 18,000 on 2026-09-20, after batch one landed and the projection could be made from
techniques rather than from primitives. The original figure assumed a technique would cost what
a primitive costs, a measured mean of 696 characters. It does not: the five techniques of batch
one average 969, because a technique's docstring carries what it composes and when to reach for
it, which a primitive's does not have to. Measured at 22 primitives and 5 techniques the file is
15,409 estimated tokens; the remaining ten techniques project it to about 19,150.

18,000 would therefore have failed somewhere inside batch three, which is exactly the failure
this constant was set to prevent, one phase later than expected. The answer is the number, not
shorter entries: this file is the product surface the P3 gate measures, and trimming what an
entry says to fit a ceiling degrades the thing under test. 24,000 is about 12 percent of a 200k
context, so the author still reads the whole vocabulary and has room to think, and the per-entry
ceiling below is untouched and still bites first."""

ENTRY_BUDGET_TOKENS: Final = 450
"""Any one primitive or technique: its heading, its signature and its docstring.

The check that bites first. `stair_run`, the longest thing in the catalog, sits at 415, so this
is a real ceiling rather than a formality: a function drifting into an essay is caught in the
change that writes it, where somebody can do something about it.
"""


def estimated_tokens(text: str) -> int:
    """`ceil(len(text) / CHARACTERS_PER_TOKEN)`. An estimate, and never called a count."""
    return math.ceil(len(text) / CHARACTERS_PER_TOKEN)
