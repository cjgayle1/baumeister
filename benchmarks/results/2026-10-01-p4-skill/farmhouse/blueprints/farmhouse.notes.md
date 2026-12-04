# farmhouse

## Prompt
a farmhouse with an attached barn

## Palette
- wall: `parts.wall` — primary cobblestone 10, mossy_cobblestone 3, andesite 3, stone 2, stone_bricks 2; secondary (damp foot, weather) mossy_cobblestone 3, cobbled_deepslate 2, tuff 1; trim (quoins) stone_bricks 4, mossy_stone_bricks 2; accent cracked_stone_bricks.
- roof: `parts.roof` — primary spruce_stairs 5, dark_oak_stairs 2; secondary spruce_planks 3, dark_oak_planks 1; trim dark_oak_slab (ridge); accent moss_block (eave clumps).
- roof trim: `parts.trim` — dark_oak_stairs barge boards, dark_oak_slab fascia and ridge cap, dark_oak_fence accent.
- plinth: `parts.plinth` — cobbled_deepslate 3, mossy_cobblestone 2, tuff 1; drip cobbled_deepslate_slab.
- floor: `parts.floor` — ground flags cobblestone 4, andesite 3, stone 3, mossy_cobblestone 1; upper boards spruce_planks 6, dark_oak_planks 1; joists stripped_dark_oak_log; barn floor accent packed_mud.
- frame: `parts.frame` — dark_oak_log posts, jambs, lintels; andesite_slab sills; stripped_dark_oak_log floor-line beam; dark_oak_trapdoor shutters.
- ground: `parts.ground` — grass_block turf, dirt subsoil, path dirt_path 3 / gravel 1 / coarse_dirt 1, damp accent podzol 2 / rooted_dirt 1 / moss_block 1.
- doors spruce_door, glazing glass_pane, lights lantern on iron_chain or posts.

Roof and wall are different families: true, because the roof is spruce and dark oak timber stairs and planks while every wall block is stone (cobble, andesite, stone bricks, deepslate, tuff); gable ends are the wall's stone.
Frame darker than the wall, two timbers at most: true, because the frame is dark_oak_log against grey stone, and the only timbers in the building are dark oak (frame, trim) and spruce (roof, boards, doors).
Never-list check: no block above is on `never` (glass_pane not glass, andesite_slab not smooth_stone).

## Plan
- Footprint: farmhouse 11 x 7 (x 0..10, z 2..8), ridge east-west; barn 9 x 11 (x 10..18, z 0..10) attached on the house's east gable, ridge north-south, so the plan is a T and the barn's gable faces the yard.
- Storeys: house two storeys at 5 courses (deck y0, upper deck y5), walls to y9 so the upper room has a 4-course knee wall under the eave at y10. Barn one tall storey (walls to y6) with a hay loft deck at y5 over its north half.
- Roofs: `parts.roof` timber gables, pitch 1, overhang 1. House ridge y14, barn ridge y12, so the barn steps down from the house; gable ends in wall stone; roof_trim on both.
- Asymmetry: a chimney stack on the house's west gable (opposite the barn), and the barn itself on the east.
- Doors: house front door south (z 8, x 5, centred on the odd span); barn double-wide doorway on its south gable (x 13..15); a doorway through the shared wall from the kitchen into the barn.
- Rooms: house ground = hall-kitchen with the hearth on the west wall, table, counter; stair along the north wall rising east to the upper floor. Upper = bedroom with bed, chest and lamps. Barn ground = stalls of fences, hay, composter; ladder to the loft; loft of hay.
- Focal element: the barn's south gable with its big framed doorway and loft door, beside the house front.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20261001-190248-farmhouse | 30 | 0.0% | 4 | 4 | 4 | 3 | 4 | 4 | 4 | 4 | First build: T plan, stone house and barn, spruce roofs, west stack. |
| 2 | runs/20261001-190915-farmhouse | 5 | 0.0% | 4 | 4 | 3 | 4 | 3 | 3 | 4 | 3 | House verge over barn cleared, moss to eaves only, plain spruce slopes with dark eave course; attic boarded over a ceiling; back door, hoods, barn posts, stair to loft; threshold fixed. |
| 3 | runs/20261001-191422-farmhouse | 10 | 0.0% | 4 | 4 | 4 | 3 | 4 | 4 | 4 | 4 | Upper storey dark oak frame with calcite infill; clean-stone chimney; moss clumps; mossy stone kept low; barn hay hatch dormer; eave brackets. |
| 4 | runs/20261001-191828-farmhouse | 1 | 0.0% | 4 | 4 | 3 | 3 | 4 | 4 | 4 | 3 | Eave pockets filled; two upper windows per side so plaster shows; post and tie beam on the plaster east gable; uneven moss in eaves and valleys; lower hatch. |
| 5 | runs/20261001-192325-farmhouse | 3 | 0.0% | 4 | 4 | 4 | 3 | 4 | 4 | 4 | 3 | One shutter leaf per window so stone and plaster show; damp ground moved to wall-foot strips; cracked joints in dressed stone; hatch dormer removed. |
| 6 | runs/20261001-192749-farmhouse | 2 | 0.0% | 4 | 4 | 4 | 3 | 4 | 3 | 4 | 4 | Barn roof trimmed before the house is built, so no stray trim lands in the valley; house east gable turned into a stone firewall; plain chimney drip; small dormer on the barn's east slope. |
| 7 | runs/20261001-193146-farmhouse | 1 | 0.0% | 4 | 4 | 4 | 4 | 4 | 3 | 4 | 4 | Hay hood dormer at the barn's east eave with a boarded door; loft-edge rail; barrels in the barn. |
| 8 | runs/20261001-193541-farmhouse | 0 | 0.0% | 4 | 4 | 4 | 4 | 4 | 4 | 3 | 4 | Fixed a wall torch that had replaced a tread on the barn loft stair (lights now go in first, stair has a plank stringer); cooking corner by the hearth; gated stall with trough; hoist beam (clears the last flat-wall finding). Final build. |

## Delivered
runs/20261001-193541-farmhouse (build 8). Chosen by the rule: it is the only lint-clean build, with 0 findings and 0.0% raw. Its critic sum is 31, level with build 7, and it is the latest build. Every render of it was read after the final build. Palette checks re-read against its histogram. Roof: spruce_stairs 157, dark_oak_stairs 65, spruce_planks 181, dark_oak_planks 45, dark_oak_slab 35, which is timber, against a stone wall (cobblestone, andesite, stone, stone_bricks, deepslate, tuff), so roof and wall are different families: true. Timbers: dark_oak_* and spruce_* only, with the frame dark_oak_log 157 against grey stone, so frame darker than wall, two timbers at most: true. No `never` block appears.

## Known issues
- fidelity: the barn reads as a lower wing of the house: same stone, ridge two courses below the house, small windows (iso_045, iso_000).
- massing: the barn crosses the house's east end symmetrically (a balanced T, not an L) (top, iso_180).
- depth: the barn's north gable is blank stone above its one window (iso_180).
- depth: a flush 3x3 calcite panel in the middle of the house's upper south wall reads as a gap in the frame (iso_000).
- palette: a moss clump on the house's south slope climbs three cells up from the eave (iso_000, iso_045). The damp ground spots sit near the edge of the 2-cell apron (top).
- roof: the hoist beam stands past the dormer, and the dormer face is boarded rather than a framed loft door (iso_000, iso_090). The chimney's andesite-slab drip ring reads wide and pale (iso_090, iso_000).
- openings: the barn's south doorway is an open 3-wide hole with no leaves (iso_000). The house's north door has no step or path (iso_180).
- interior: the house has one bed. The barn's ground floor is not derived as a room because its doorway is open, so lint does not check its light or access (cut_y06).
- The house's upper storey uses calcite plaster infill. `prose.never` allows this in a timber upper, but no part table lists calcite.

## What the vocabulary lacked
- A wide or double door for a barn opening: `door` is one cell wide, so the 3-wide doorway stayed an open hole.
- A valley or junction between two crossing gables: I built the barn roof first, trimmed it, then cut the house verge back with `box(air)` and swapped stray trim by hand with `replace`.
- An attic fill or ceiling primitive under a pitched roof: the attic was boarded solid column by column with `RoofPlan.skin_y` and `box`, so that no sealed one-high pockets were left.
- Shutters on one side only: `framed_opening(shutters=)` always places both leaves, so single leaves were added with `place`.
- An L or T footprint for `plinth` and `apron`: both take one box, so the two plinths overlap and had to be carved back out of the interiors. The unbuilt corners of the site box had to be filled with turf by hand.
- `light_rhythm` wall torches can overwrite a stair tread with no warning. The broken flight only turned up through `query block`, because the barn is not a derived room.
- `ladder` is off-palette in both tiers, so a loft ladder lints. The barn loft got a stair instead.
- A chimney crown option: the chimney's `trim` drip ring is always a full 5x5 ring, and there is no corbel or pot shape.
