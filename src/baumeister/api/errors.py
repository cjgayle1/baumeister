from baumeister.errors import BaumeisterError


class ApiError(BaumeisterError):
    """Something the blueprint author did wrong in a call to the building API."""


class BadRegion(ApiError):
    """A region was asked for from coordinates or a size that cannot make one."""


class EmptyRegion(ApiError):
    """An inset or a sub-region would leave a box with nothing in it. A region is never empty."""


class BadWeight(ApiError):
    """A material role lists a block at a weight of zero or below, so it could never be drawn."""


class NotRegisterable(ApiError):
    """A function cannot be registered: no `b` first, no docstring, or a name already taken."""


class BadContext(ApiError):
    """A primitive or technique was called with something other than the build context first."""


class UnknownRegistration(ApiError):
    """Nothing in the catalog goes by that name."""
