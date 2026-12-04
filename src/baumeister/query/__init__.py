"""A finished run, read back in words: a floor plan, what the build is made of, one cell.

Two promises hold this package together. It reads and never writes: `query` answers questions
about a run that already exists and leaves nothing behind, so running it twice is the same as
running it once. And it starts no process, reads no asset and touches no network: the answers are
pure functions of a grid that came out of `final.schem` (D16), so every test for them sits in the
fast lane with no marker.

This is the import surface. Nothing outside the package reaches into its modules.
"""

from baumeister.query.answers import Answer, block_answer, plan_answer, stats_answer
from baumeister.query.errors import QueryError, RunUnreadable, UnknownLevel
from baumeister.query.source import RunSource, read_run

__all__ = [
    "Answer",
    "QueryError",
    "RunSource",
    "RunUnreadable",
    "UnknownLevel",
    "block_answer",
    "plan_answer",
    "read_run",
    "stats_answer",
]
