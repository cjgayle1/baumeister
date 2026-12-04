"""What the views package refuses."""

from baumeister.errors import BaumeisterError


class ViewError(BaumeisterError):
    """Anything the views package refuses."""


class EmptyBuild(ViewError):
    """A frame, a level report or a projection was asked for over a grid with nothing in it."""
