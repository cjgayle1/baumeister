"""Weathering: moss, lichen and wear grown over a finished surface in patches, the way it grows
on a real building, rather than freckled one cell at a time.

`scatter` rolls a coin per cell, and a coin per cell is what the early cottage's author wrote by
hand over the roof and called polka dots: moss on a stair skin has to sit in clumps of touching
cells to read as moss at all, and it has to be allowed to put a full block where a stair was,
which `scatter` refuses on principle. `weather` is the one call that does both. It draws one
value per candidate cell, smooths each cell's value over the candidates within `cluster` of it,
and weathers exactly the share `chance` asks for, taking the cells with the highest smoothed
value. Patches fall out of the smoothing and the count is exact, so a test can count them.

Everything else is `scatter`'s: `find` narrows the candidates the same way, the found state's
properties carry into the drawn block wherever it accepts them, so a mossy stair keeps its
facing, and a shape change is refused with the same error unless `reshape` asks for it. Those
four rules are the postprocess module's own functions, called here and not written twice.

A weathered cell is written through the raw verbs under the technique's own name, because no
primitive names "this cell, aged"; every cell is labelled and nothing here is a raw placement.
Every refusal about the parameters is a `BadWeather`, this module's own error.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from baumeister.api.errors import ApiError
from baumeister.api.materials import Materials, MaterialSet, Role
from baumeister.api.postprocess import Find, carried, matches, patterns, same_shape
from baumeister.api.region import Region
from baumeister.api.registration import technique
from baumeister.blueprint import BuildContext
from baumeister.grid import AIR, Cell

NO_CLUSTER: Final = 0


class BadWeather(ApiError):
    """A weathering was asked for with a chance or a cluster that could weather nothing."""


@technique
def weather(
    b: BuildContext,
    region: Region,
    material: Materials,
    *,
    chance: float,
    cluster: int = 1,
    find: Find | None = None,
    reshape: bool = False,
    role: Role = Role.PRIMARY,
) -> Region:
    """Age a finished surface in patches: a share of its cells becomes a draw from `material`,
    clumped together rather than freckled.

    `chance` is the share of candidate cells to weather, above 0 and up to 1, and here it is
    exact: 0.3 weathers three cells in ten, rounded, and 1 every one. `find` narrows what counts
    as a candidate, as it does on `scatter`; left out, every placed cell in the region is one.
    `cluster` is how far the clumping reaches, in cells on every axis: each cell's roll is
    averaged with the rolls within `cluster` of it, so the weathered cells come out as patches of
    that size, and `cluster=0` freckles cell by cell as `scatter` does.

    A weathered stair keeps its facing and its half. `reshape=True` lets a full block stand where
    a stair or a slab was, the mossy lump `scatter` refuses, and it is the right call for a roof;
    left `False`, a shape change is refused exactly as `scatter` refuses it. Build the surface
    first and weather it last, because a later call overwrites the patches.

    Draws one value from the build's generator per candidate and one more per weathered cell, so
    the same seed ages the same cells whatever the material set holds. Returns the region.
    """
    if not 0 < chance <= 1:
        raise BadWeather(
            f"a weathering chance is a share of the candidate cells, so it runs above 0 and up "
            f"to 1, and this one is {chance}; 1 weathers every matching cell and 0 would weather "
            f"none, which is the call left out"
        )
    if cluster < NO_CLUSTER:
        raise BadWeather(
            f"cluster is how far a patch reaches in cells, so it is never below zero, and it is "
            f"{cluster}; {NO_CLUSTER} freckles cell by cell"
        )
    palette = MaterialSet.of(material)
    wanted = None if find is None else patterns(find)
    candidates = [
        cell
        for cell in region.cells()
        if (found := b.get_block(cell.x, cell.y, cell.z)).name != AIR.name
        and (wanted is None or matches(found, wanted))
    ]
    noise = [b.rng.random() for _ in candidates]
    value = _smoothed(candidates, noise, cluster)
    ranked = sorted(range(len(candidates)), key=lambda index: (-value[index], index))
    for index in sorted(ranked[: round(chance * len(candidates))]):
        cell = candidates[index]
        found = b.get_block(cell.x, cell.y, cell.z)
        state = carried(found, palette.pick(b.rng, role))
        if not reshape:
            same_shape(cell, found, state)
        b.set_block(cell.x, cell.y, cell.z, state)
    return region


def _smoothed(candidates: Sequence[Cell], noise: Sequence[float], cluster: int) -> list[float]:
    """Each candidate's roll averaged with the rolls of the candidates within `cluster` of it on
    every axis, itself included, which is what turns independent rolls into patches."""
    index = {cell: at for at, cell in enumerate(candidates)}
    reach = range(-cluster, cluster + 1)
    values: list[float] = []
    for cell in candidates:
        near = [
            noise[index[Cell(cell.x + dx, cell.y + dy, cell.z + dz)]]
            for dx in reach
            for dy in reach
            for dz in reach
            if Cell(cell.x + dx, cell.y + dy, cell.z + dz) in index
        ]
        values.append(sum(near) / len(near))
    return values
