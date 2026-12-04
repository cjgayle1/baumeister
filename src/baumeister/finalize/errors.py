from baumeister.errors import BaumeisterError


class FinalizeError(BaumeisterError):
    """The finalizer cannot work out the states a build should carry."""


class ShapeFactsInvalid(FinalizeError):
    """The committed shape facts table is missing, unreadable, or not for the pinned drop."""


class FinalizeDidNotSettle(FinalizeError):
    """Recomputing states kept changing them past the pass limit."""


class DoorHalfMissing(FinalizeError):
    """A door half stands without its other half (P7)."""
