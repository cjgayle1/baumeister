"""What the render package refuses."""

from __future__ import annotations

from typing import TYPE_CHECKING

from baumeister.errors import BaumeisterError

if TYPE_CHECKING:
    from baumeister.render.job import RenderFailure


class RenderError(BaumeisterError):
    """Anything the render package refuses."""


class RendererMissing(RenderError):
    """The Node package is not where BAUMEISTER_RENDERER or the repository layout says."""


class SidecarInvalid(RenderError):
    """A views.json is missing, unreadable, or not the schema this build of baumeister reads."""


class RenderFailed(RenderError):
    """The renderer ran and did not come back with a result.

    `failure` is the reason the renderer named on stdout, and None when the reason had to be read
    off stderr or there was none.
    """

    def __init__(self, message: str, failure: RenderFailure | None = None) -> None:
        super().__init__(message)
        self.failure = failure
