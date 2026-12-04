"""The module a blueprint imports from.

Everything the building API offers an author arrives here, and nothing outside `baumeister.api`
reaches into `region`, `materials` or `registration`. Every primitive and technique in it is a
free function taking `b` first (D16), so a helper an author writes inside a blueprint has exactly
the shape of a shipped one and is promoted by a file move and a decorator.

`Region` says where, `MaterialSet` says what out of, and `@primitive` and `@technique` put a
function in the catalog and label every cell it writes.

Every refusal from this module is an `ApiError`, and a refusal stops the build: `run_blueprint`
turns it into one line naming the blueprint's own file and the line in it that raised. The base
is exported beside its leaves (D-P6 of the step 5 plan) because the generated reference needs one
name for the whole error family, and because a surface that exports ten leaves and not the thing
they share reads as an accident. So does a signature carrying a type the author cannot import,
which is why `Find`, `Pattern`, `Weighted`, `BlockState` and `Cell` are here: every name in a
printed signature resolves to something on this module.
"""

from baumeister.api.errors import (
    ApiError,
    BadContext,
    BadRegion,
    BadWeight,
    EmptyRegion,
    NotRegisterable,
    UnknownRegistration,
)
from baumeister.api.interior import (
    BadRun,
    NoSupport,
    NotALight,
    NotAPartition,
    Support,
    interior_wall,
    ladder,
    light,
    place,
    stair_run,
    support_of,
)
from baumeister.api.massing import beam, box, ceiling, floor, frame, hollow_box, pillar, walls
from baumeister.api.materials import Materials, MaterialSet, Role, Weighted
from baumeister.api.openings import BadOpening, door, doorway, window, window_grid
from baumeister.api.postprocess import (
    BadChance,
    Find,
    NotAMaterialChange,
    Pattern,
    replace,
    scatter,
)
from baumeister.api.region import HORIZONTAL, Direction, Region
from baumeister.api.registration import CatalogEntry, Kind, catalog, entry, primitive, technique
from baumeister.api.roofs import (
    BadRoof,
    Ridge,
    RoofPlan,
    flat_roof,
    gable_roof,
    hip_roof,
    shed_roof,
)
from baumeister.api.techniques.depth import BadRelief, plinth, quoins, wall_relief
from baumeister.api.techniques.ground import BadApron, apron
from baumeister.api.techniques.interior import (
    BadFurnishing,
    Cluster,
    furnish,
    hearth,
    light_rhythm,
    stairwell,
)
from baumeister.api.techniques.openings import framed_opening, window_row
from baumeister.api.techniques.roof import BadChimney, chimney, dormer, lean_to, roof_trim
from baumeister.api.techniques.weathering import BadWeather, weather
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext
from baumeister.grid import Cell

__all__ = [
    "HORIZONTAL",
    "ApiError",
    "BadApron",
    "BadChance",
    "BadChimney",
    "BadContext",
    "BadFurnishing",
    "BadOpening",
    "BadRegion",
    "BadRelief",
    "BadRoof",
    "BadRun",
    "BadWeather",
    "BadWeight",
    "BlockState",
    "BuildContext",
    "CatalogEntry",
    "Cell",
    "Cluster",
    "Direction",
    "EmptyRegion",
    "Find",
    "Kind",
    "MaterialSet",
    "Materials",
    "NoSupport",
    "NotALight",
    "NotAMaterialChange",
    "NotAPartition",
    "NotRegisterable",
    "Pattern",
    "Region",
    "Ridge",
    "Role",
    "RoofPlan",
    "Support",
    "UnknownRegistration",
    "Weighted",
    "apron",
    "beam",
    "box",
    "catalog",
    "ceiling",
    "chimney",
    "door",
    "doorway",
    "dormer",
    "entry",
    "flat_roof",
    "floor",
    "frame",
    "framed_opening",
    "furnish",
    "gable_roof",
    "hearth",
    "hip_roof",
    "hollow_box",
    "interior_wall",
    "ladder",
    "lean_to",
    "light",
    "light_rhythm",
    "pillar",
    "place",
    "plinth",
    "primitive",
    "quoins",
    "replace",
    "roof_trim",
    "scatter",
    "shed_roof",
    "stair_run",
    "stairwell",
    "support_of",
    "technique",
    "wall_relief",
    "walls",
    "weather",
    "window",
    "window_grid",
    "window_row",
]
