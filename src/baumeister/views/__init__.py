"""Ways of looking at a build: cutting it open, finding its storeys, drawing it flat.

Everything here sits directly on the grid and on nothing else in the engine. It names a camera
and drives none, starts no Node process and reads no asset, so `query` can import it without
paying for a renderer and the renderer can be handed its work already clipped.

This is the import surface. Nothing outside the package reaches into its modules, and `png` is
not exported at all: it is a format writer with no domain in it, `diagram` is its only caller,
and keeping it private is what stops a second image path from growing beside the palette.
"""

from baumeister.views.clip import clip_below, clip_half
from baumeister.views.defaults import ISO_AZIMUTHS, default_views
from baumeister.views.diagram import BACKGROUND, OVERFLOW, PALETTE, Rgb, diagram_png
from baumeister.views.errors import EmptyBuild, ViewError
from baumeister.views.floors import Floor, floor_openings
from baumeister.views.levels import (
    HEADROOM,
    LEVEL_MIN_CELLS,
    LEVEL_SHARE,
    Level,
    LevelReport,
    Section,
    default_section,
    detect_levels,
    levels_by_headroom,
)
from baumeister.views.names import (
    CUT_AZIMUTH,
    ISO_ELEVATION,
    SECTION_ELEVATION,
    SIDE_AZIMUTH,
    TOP_ELEVATION,
    Camera,
    CameraKind,
    Clip,
    FlatView,
    TexturedView,
    UnknownView,
    View,
    clipped,
    parse_view,
    view_name,
)
from baumeister.views.orientation import ORIENTATION_LABEL, ORIENTING, shown_state
from baumeister.views.projection import (
    AIR_CHARACTER,
    ALPHABET,
    COUNT_COLUMN,
    FLOOR_CHARACTER,
    FLOOR_LEGEND,
    FLOOR_LOWEST,
    FLOOR_MANY,
    FLOOR_NONE,
    FLOOR_ONE,
    LEGEND,
    LEGEND_COLLAPSED,
    LEGEND_ORIENTED,
    LETTER_CEILING,
    OVERFLOW_CHARACTER,
    Projection,
    elevation,
    plan,
)
from baumeister.views.space import Axis, BuildSpace, Side, label
from baumeister.views.stats import TOP_MATERIALS, materials, orientations, top_materials

__all__ = [
    "AIR_CHARACTER",
    "ALPHABET",
    "BACKGROUND",
    "COUNT_COLUMN",
    "CUT_AZIMUTH",
    "FLOOR_CHARACTER",
    "FLOOR_LEGEND",
    "FLOOR_LOWEST",
    "FLOOR_MANY",
    "FLOOR_NONE",
    "FLOOR_ONE",
    "HEADROOM",
    "ISO_AZIMUTHS",
    "ISO_ELEVATION",
    "LEGEND",
    "LEGEND_COLLAPSED",
    "LEGEND_ORIENTED",
    "LETTER_CEILING",
    "LEVEL_MIN_CELLS",
    "LEVEL_SHARE",
    "ORIENTATION_LABEL",
    "ORIENTING",
    "OVERFLOW",
    "OVERFLOW_CHARACTER",
    "PALETTE",
    "SECTION_ELEVATION",
    "SIDE_AZIMUTH",
    "TOP_ELEVATION",
    "TOP_MATERIALS",
    "Axis",
    "BuildSpace",
    "Camera",
    "CameraKind",
    "Clip",
    "EmptyBuild",
    "FlatView",
    "Floor",
    "Level",
    "LevelReport",
    "Projection",
    "Rgb",
    "Section",
    "Side",
    "TexturedView",
    "UnknownView",
    "View",
    "ViewError",
    "clip_below",
    "clip_half",
    "clipped",
    "default_section",
    "default_views",
    "detect_levels",
    "diagram_png",
    "elevation",
    "floor_openings",
    "label",
    "levels_by_headroom",
    "materials",
    "orientations",
    "parse_view",
    "plan",
    "shown_state",
    "top_materials",
    "view_name",
]
