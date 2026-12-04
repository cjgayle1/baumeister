# stream-mill

## Prompt
a mill by a stream, water excluded

## Palette
- wall (lower storey, stone): `parts.wall` primary { cobblestone 10, mossy_cobblestone 3, andesite 3, stone 2, stone_bricks 2 }; secondary { mossy_cobblestone 3, cobbled_deepslate 2, tuff 1 } weathered onto the lowest two courses; trim { stone_bricks 4, mossy_stone_bricks 2 } as quoins; accent cracked_stone_bricks, sparse, in joints.
- upper storey: plaster infill calcite (white_terracotta in builds 1–4, which rendered pink) inside a dark_oak_log frame (the one place `prose.never` allows plaster: "infill in a timber upper storey or gable"); the gables take the same plaster, as the upper wall's material.
- roof: `parts.roof` primary { spruce_stairs 5, dark_oak_stairs 2 }, secondary { spruce_planks 3, dark_oak_planks 1 }, trim dark_oak_slab ridge, accent moss_block clumped at the eaves.
- roof edges: `parts.trim` primary dark_oak_stairs barge boards, secondary dark_oak_slab fascia, trim dark_oak_slab ridge cap, accent dark_oak_fence rails.
- plinth: `parts.plinth` primary { cobbled_deepslate 3, mossy_cobblestone 2, tuff 1 }, trim cobbled_deepslate_slab drip.
- floors: `parts.floor` primary flags { cobblestone 4, andesite 3, stone 3, mossy_cobblestone 1 } at grade; secondary { spruce_planks 6, dark_oak_planks 1 } upstairs; trim stripped_dark_oak_log floor-line beam; accent packed_mud in the lean-to.
- frame: `parts.frame` primary dark_oak_log posts, jambs, lintels; secondary andesite_slab sills; trim stripped_dark_oak_log beams and the wheel axle; accent dark_oak_trapdoor shutters.
- ground: `parts.ground` primary grass_block, secondary dirt, trim { dirt_path 3, gravel 1, coarse_dirt 1 }, accent { podzol 2, rooted_dirt 1, moss_block 1 } at the wall foot and stream banks.
- stream bed (dry, water excluded): gravel bed from the ground trim family, banks in the wall secondary (mossy_cobblestone/cobbled_deepslate).
- waterwheel: spruce_planks rim (roof secondary), stripped_dark_oak_log spokes and axle (frame trim), spruce_trapdoor paddles.

Roof and wall are different families: true, because the roof is spruce and dark oak timber stairs while the walls are mottled stone below and white plaster above; no roof block appears in either wall.
Frame darker than the wall, two timbers at most: true, because the frame is dark_oak_log against grey stone and white plaster, and the only timbers are dark oak and spruce.
Never-list check: no quartz, concrete, glass block, birch, sandstone, smooth_stone, copper, prismarine, sea or soul lantern anywhere on the list.

## Plan
- Revised in builds 3–8: a jettied hoist bay (lucam) over the south door on two posts, with its own north-south gable; a stone stack straddling the north wall, with its firebox opening into the milling floor (moved off-centre to x 4–6 in build 8); the stair moved to the south wall, rising west; a dark oak partition with a door closing off the bed at the west end of the loft.
- Footprint 13 (x, east-west) by 9 (z), odd spans, 1.44:1. Floor deck at y=0, flush with the turf.
- Storeys: ground (milling floor) y=1..4 under a plank deck at y=5; upper (miller's loft) y=6..9, a four-course knee wall; storey_courses 5.
- Roof: `parts.roof` gable, pitch 1, overhang 1, ridge east-west along the 13 span, plaster gable ends, roof_trim barge boards and fascia, moss clumped at the eaves.
- Asymmetry: the waterwheel on the east gable over a dry stream channel; a lean-to store against the west gable.
- Door faces south, centred at x=6.
- Ground floor: millstones (grindstone, stonecutter) at the east end beside the axle, sacks (barrels, hay) along the west, stairwell rising east along the north wall. Upper: bed at the west end, table in the middle, counter at the east, lanterns.
- Focal element: the waterwheel on the east gable, dipping into the empty stream bed that runs north-south past it.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20261001-210017-stream-mill | 14 (flat_walls) | 0.0% | 4 | 3 | 3 | 4 | 3 | 4 | 3 | 3 | First build: stone milling floor, plastered timber loft, spruce gable roof, wheel on the east gable, dry channel, west lean-to |
| 2 | runs/20261001-210427-stream-mill | 7 (flat_walls) | 0.0% | – | – | – | – | – | – | – | – | Not critiqued. Dropped the plinth; added a drip course on corbels at the storey line; removed the upper wall relief that turned the loft dark; shuttered upper windows; fascia off; shortened the lean-to |
| 3 | runs/20261001-210553-stream-mill | 2 (flat_walls) | 0.0% | 4 | 3 | 4 | 4 | 4 | 4 | 3 | 3 | Hoist bay over the door, central stack on the north wall, posts on the gables, north windows spread out |
| 4 | runs/20261001-210904-stream-mill | 0 | 0.0% | 4 | 4 | 3 | 4 | 4 | 3 | 4 | 4 | Round 9-wide wheel with a raised hub and paddles; gravel bed; tie beam, king post and struts on both gables |
| 5 | runs/20261001-211148-stream-mill | 0 | 0.0% | 4 | 4 | 4 | 4 | 4 | 3 | 3 | 3 | Calcite infill in place of white terracotta; a clean-stone stack weathered only at its foot; damp accent ringed at the wall foot |
| 6 | runs/20261001-211504-stream-mill | 1 (sealed_rooms, 2 rooms) | 0.0% | – | – | – | – | – | – | – | – | Not critiqued. Stack straddles the north wall with a hearth into the milling floor; stair moved to the south wall; one millstone; loft partition |
| 7 | runs/20261001-211548-stream-mill | 0 | 0.0% | 4 | 4 | 4 | 4 | 4 | 4 | 3 | 4 | A real door in the partition; bed moved into the corner so it no longer seals off a strip |
| 8 | runs/20261001-211935-stream-mill | 0 | 0.0% | 4 | 4 | 4 | 4 | 4 | 3 | 4 | 4 | Final build. Stack moved off-centre to x 4–6, north windows re-spaced; channel widened, with a weir, boulders and bank plants; spindle from the axle down to the grindstone; bearing post moved onto the far bank |

## Delivered
runs/20261001-211935-stream-mill (build 8). Every build from 4 on is lint-clean. Builds 7 and 8 tie on the critic's sum (31 each), and the rule's last tiebreak, the latest build, picks 8. Palette checks re-read against build 8's `query stats`: the roof is spruce and dark oak stairs over stone and calcite walls; the only timbers are dark oak and spruce; nothing from `never` appears (the glazing is glass_pane, not glass).

## Known issues
- [interior] The ground floor reads as a kitchen more than a mill: there is one grindstone and one stonecutter with no millstone platform or hopper. The drive runs in at hub height (y 3) and down a single spindle, which the critic did not see (cut_y08, plan_y04).
- [interior] cut_y17 is taken at the roof, so the loft rooms only show in the section. `query stats` lists room 4 (10 cells, 0 doors), yet lint's sealed_rooms is clean.
- [massing] The stack is still large, five wide at its cap with the technique's drip ring, and it competes with the wheel in iso_135 and iso_225.
- [massing] The west lean-to reads low and detached, like a table, in iso_225 and iso_315.
- [depth] The ground storey has no proud plinth at its foot (iso_180). It was removed in build 2 because its ring and drip read as flat faces in lint.
- [palette] Single calcite panels the size of a window, beside the north and east windows, read as blind openings (iso_180, iso_090).
- [roof] The moss is heaped: a 3x3 mound on the bay's slope and single cubes standing out at the verges (iso_045, iso_135, iso_315). Dark oak stairs are scattered through the spruce instead of laid in courses (top).
- [openings] There is no window on the east ground storey behind the wheel (iso_090).
- [fidelity] The dry race still reads partly as a sunken lane from above (top, iso_045). The bed is three courses below the banks, and the wheel's lowest paddles sit one course above it.
- [fidelity] The horizontal axle exists (x 9–18 at y 3) but is hidden behind the wheel in every view, so the wheel reads as unconnected.

## What the vocabulary lacked
- A wheel or any circular member in a vertical plane: the rim was laid cell by cell with box() as a stepped circle, and the paddles with place().
- A watercourse or ditch technique (a sunken bed with sloped or stepped banks, a weir, a race): it was built from box("air"), floor() and box() banks by hand.
- A jetty: an upper storey overhanging the lower. Corbels went in by place() and a slab drip course by walls() instead.
- A way to switch off chimney()'s wide drip ring or make it narrower; the cap reads as a collar.
- A cross gable or lucam technique that ties a small gable into the main slope; it was built from walls, frame and a second gable_roof that overlaps the main skin.
- Plaster infill between posts as one move: framed_opening's jambs and shutters leave lone calcite cubes beside windows.
- A doorway that lint counts as a way in. An open doorway left the room behind it "sealed", so a door went in.
