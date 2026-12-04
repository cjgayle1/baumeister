# Timber-framed house — notes

Blueprint: `blueprints/timber_house.py`, built with `--seed 1`.

## Design
- 15 x 9 footprint on a cobble/mossy-cobble sill course and plinth, with a grass apron and a dirt path to the front door.
- Ground storey: calcite plaster panels between dark oak posts that stand one cell proud, plus a dark oak top plate. The casement windows have spruce slab sills and spruce trapdoor shutters. Spruce doors front (south) and back (north).
- Upper storey jetties one cell out over the north and south fronts on a log-edged joist deck. The ground posts stand under the jetty line and the upper posts stand proud again. Lights sit straight in the panels under the top plate.
- Attic: a plaster knee wall under a 45° spruce gable roof with dark oak barge boards and ridge, a king post and collar in the west gable, shuttered gable lights, and four eave dormers (two a slope) with timber corner studs.
- An east gable stone stack with a brick-lined kitchen fireplace and a dark oak bressummer.
- Interior: ground floor is a hall with a table and a stair, plus a kitchen with a counter and the hearth. The upper floor has a landing and two bedchambers. The attic is a loft bedroom reached by a second stair. Every room is lit.

## Lint
8 of 9 checks are clean, and 0% of cells are raw. There are 2 remaining `flat_walls` findings, both the eave course of the main roof (north and south, 17 long). That is the overhanging eave itself, and I left it as built.

## Delivered
Run `runs/20261001-165540-timber-house` — `runs/20261001-165540-timber-house/final.schem`
