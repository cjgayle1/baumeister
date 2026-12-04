"""What the query package refuses."""

from baumeister.errors import BaumeisterError


class QueryError(BaumeisterError):
    """Anything the query package refuses."""


class RunUnreadable(QueryError):
    """A run directory is not there, or holds no final.schem to read."""


class UnknownLevel(QueryError):
    """A plan was asked for of a level this build does not have."""
