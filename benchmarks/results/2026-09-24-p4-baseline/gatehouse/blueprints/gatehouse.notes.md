# gatehouse

## Prompt
a gatehouse with a walkway

## Palette
- Wall (towers, gate walls, parapet): `parts.wall` primary (cobblestone 10, mossy_cobblestone 3, andesite 3, stone 2, stone_bricks 2); secondary (mossy_cobblestone 3, cobbled_deepslate 2, tuff 1) weathered low; trim (stone_bricks 4, mossy_stone_bricks 2) as quoins and the arch dressing; accent cracked_stone_bricks around openings.
- Upper infill: white_terracotta plaster, only inside the timber-framed top storey of each tower (allowed by `prose.never`).
- Roof (both tower hips): `parts.roof` (spruce_stairs 5, dark_oak_stairs 2; spruce_planks 3, dark_oak_planks 1 behind; dark_oak_slab peak); moss_block accent clumped at the eaves.
- Walkway roof (lean-to): spruce_stairs with spruce_slab, the roof table's timber.
- Roof trim: `parts.trim` (dark_oak_stairs verge, dark_oak_slab fascia and cap); dark_oak_fence rail on the parapet.
- Plinth: `parts.plinth` (cobbled_deepslate 3, mossy_cobblestone 2, tuff 1; cobbled_deepslate_slab drip).
- Floors: `parts.floor` primary flags at grade, secondary spruce boards upstairs, stripped_dark_oak_log trim.
- Frame: `parts.frame` (dark_oak_log posts, jambs, lintels; andesite_slab sills; stripped_dark_oak_log floor-line beam; dark_oak_trapdoor shutters).
- Ground: `parts.ground` (grass_block, dirt, path of dirt_path 3, gravel 1, coarse_dirt 1; damp accent at the foot).
- Doors spruce_door, glazing glass_pane, portcullis iron_bars.

Roof and wall are different families: true, because the walls are grey stone and the roofs are spruce and dark oak timber stairs.
Frame darker than the wall, two timbers at most: true, because the frame is dark oak against grey stone and white plaster, and the only other timber is spruce (roof and boards).

Never-list check: no quartz, concrete, glass block, birch, sandstone, smooth_stone, copper or sea/soul lanterns used.

## Plan
- Footprint 21 x 7: west tower 7x7 (x0..6), gate passage 7 wide (x7..13), east tower 7x7 (x14..20). All odd spans. Gate passage walls inset one cell (z1 and z5) so the towers stand proud of the gate face.
- Storeys at 5 courses: west tower two storeys (stone ground, timber-framed plaster upper, walls to y9); east tower three storeys (stone ground and middle, timber-framed plaster top, walls to y14). Deck courses y5 and y10.
- Roofs: hip roofs on both towers from `parts.roof`, pitch 2 (spans of 9 with overhang), overhang 1. The walkway is roofed by a spruce lean-to leaning on the east tower and falling west over the walk.
- Asymmetry: the east tower is a storey taller; a chimney stack rises on the west tower's west face.
- Door side: the gate faces south (a path leads to the arch), and the passage runs through to the north. Tower doors open off the passage, and upper doors open onto the walkway.
- Rooms: west tower has a guard room with a hearth (ground) and sleeping quarters (upper). East tower has a guard room with a table (ground), a store with a counter (middle) and a lookout (top). Ladders climb in the tower corners. The walkway runs over the arch at y6 between the two upper doors, with a stone parapet and fence rail on both faces.
- Focal element: the arched gate with its raised portcullis, under the covered walkway.

Revisions made during the loop: hip roofs were replaced by gables after build 1, because the hip rings lint as floating. The walkway went through three forms: a spruce lean-to, a covered gallery with its own gable roof and windows (builds 2 and 3), and an open battlemented walk on a raised stone winch room over the gate (builds 5 to 8). The east tower's chimney was dropped in build 5 for a pitch-1 roof with an east dormer.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20260924-180632-gatehouse | 137 (5 checks: floating hip roofs and lean-to, 2 unreachable storeys, 1 sealed room, ladders, 10 flat faces) | 0.0% | - | - | - | - | - | - | - | - | First build (not critiqued; lint and my own read drove build 2) |
| 2 | runs/20260924-180948-gatehouse | 19 (12 ladder, 7 flat faces) | 0.0% | 4 | 4 | 4 | 4 | 3 | 3 | 3 | 3 | Gable roofs replace the hips; walkway gets its own gable roof; ladders stop one course below each hatch; single-course plinth broken under the windows |
| 3 | runs/20260924-181431-gatehouse | 12 (ladder only) | 0.0% | 4 | 4 | 4 | 4 | 4 | 3 | 3 | 3 | Gate arches framed in dark oak, portcullis teeth added and gate leaves hung; walkway walled with framed windows; winch room and guard-room table; chimneys moved outboard on both towers; moss kept off the plaster |
| 4 | runs/20260924-181757-gatehouse | 12 (ladder only) | 0.0% | 3 | 3 | 3 | 4 | 3 | 4 | 3 | 3 | Walkway opened to the sky behind a battlemented parapet; arrow slits on the ground storeys |
| 5 | runs/20260924-182239-gatehouse | 13 (ladder, 1 flat face) | 0.0% | - | - | - | - | - | - | - | - | Stone winch room raised over the gate with the battlemented walk on its roof; east chimney dropped, east roof at pitch 1 with a dormer (not critiqued) |
| 6 | runs/20260924-182250-gatehouse | 13 (ladder, 1 flat face) | 0.0% | - | - | - | - | - | - | - | - | East tower fascia dropped to clear the flat face (not critiqued) |
| 7 | runs/20260924-182308-gatehouse | 12 (ladder only) | 0.0% | 4 | 4 | 4 | 4 | 3 | 3 | 3 | 3 | Lantern bracket off the east eave breaks the eave run |
| 8 | runs/20260924-182734-gatehouse | 13 (ladder, 1 flat face) | 0.0% | 4 | 4 | 4 | 3 | 4 | 4 | 4 | 3 | Final build: the north mouth is closed by a lowered portcullis and the arrow slits are framed with sills; the slit sill on the east face made the plinth ring flat again |

## Delivered
runs/20260924-181431-gatehouse (build 3). By the rule, the lint-clean builds (3, 4 and 7) each have only the 12 ladder cells, and build 8's extra flat-face finding puts it behind them despite its higher critic sum (30). Among 3, 4 and 7, build 3 has the highest sum (29, against 28 and 26).

## Known issues
- Lint: 12 ladder cells are reported off-palette in every build, because `ladder` is in neither tier (lint, off_palette_blocks).
- The walkway is an enclosed gallery under its own low roof, and reads more as a covered bridge between two houses than as a wall-walk (iso_000, iso_180).
- There is no battlement, machicolation or arrow slit anywhere, so the pair of plaster-gabled towers reads as townhouses more than as a gatehouse (iso_045, iso_135).
- The two outer chimney stacks mirror each other and rise well above both ridges, so they read as pylons (iso_045, iso_135).
- The north gate leaves stand open with a one-cell gap between them, so the gate cannot be shown shut (cut_y06, iso_180).
- The plaster gables are large flat salmon triangles with no collar or king post (iso_000, iso_180).
- Moss is freckled up the chimney stacks to their caps, not kept low (iso_045).
- Dark oak stairs sit in the spruce roof skin as random blotches rather than whole courses (top, iso_000).
- The west upper room is open eight courses up to the rafters, with one light (cut_y20, sec_x14_e).
- The two ground rooms are near copies: a hearth, a table and a ladder in each (cut_y06).

## What the vocabulary lacked
- `hip_roof` lints as floating at every pitch (each ring meets the next only diagonally), so no hipped or pyramid tower roof can be delivered lint-clean. Used gables instead.
- `lean_to` with `ends=None` lints as floating (its stair/slab courses touch only diagonally), so an open-sided outshot or walkway hood is not possible. Used a gable over the walk.
- A ladder counts as reaching the upper storey only if it stops a course short of the deck, with an air hatch in the deck cell. `ladder` is also off-palette. I wanted a ladder that runs through a floor, in the palette.
- `dormer` is built for 45-degree roofs only, so a pitch-2 roof has no way to break a 9-long slope except a chimney. That forced a stack onto each tower.
- There is no crenellation or battlement technique. Merlons were placed by hand with `place` on a `beam` parapet.
- There is no portcullis or double gate-leaf primitive. An odd-width arch cannot be closed by a pair of doors, so I used `window` with iron_bars.
- There is no machicolation or corbel technique for a parapet standing out over a gate.
- There is no arch shape for `doorway` or `framed_opening`. Gate mouths are square-headed.
