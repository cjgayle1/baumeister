"""What the reference generator refuses."""

from baumeister.errors import BaumeisterError


class ReferenceError(BaumeisterError):
    """The reference cannot be generated, or the committed file is not what the code makes."""


class ReferenceUnordered(ReferenceError):
    """A registered function's module is not in the declared section order."""


class ReferenceUndocumented(ReferenceError):
    """The layout names a value that is not on `baumeister.api`, or one with nothing to say."""


class ReferenceOverBudget(ReferenceError):
    """The file or one entry is over the budget the author reads it under."""


class ReferenceStale(ReferenceError):
    """The committed file is out of date with the code."""
