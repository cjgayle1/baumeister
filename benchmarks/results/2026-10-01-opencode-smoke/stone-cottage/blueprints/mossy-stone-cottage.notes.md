# mossy-stone-cottage

## Prompt
a stone cottage with a mossy roof

## Palette
- WALL: parts.wall — primary cobblestone 10 / mossy_cobblestone 3 / andesite 3 / stone 2 / stone_bricks 2; secondary (weather, lowest two courses) mossy_cobblestone 3 / cobbled_deepslate 2 / tuff 1; trim (quoins + wall_relief bands) stone_bricks 4 / mossy_stone_bricks 2; accent (weather, sparse) cracked_stone_bricks.
- ROOF: alternates.roof.stone (the prompt asks for a mossy roof) — primary mossy_cobblestone_stairs 5 / cobblestone_stairs 3 / mossy_stone_brick_stairs 2; secondary mossy_cobblestone 2 / cobblestone 1; trim (ridge, odd span) mossy_cobblestone; accent moss_block, laid by weather(role=ACCENT, reshape=true) in clumps at the eaves (chance 0.55) and in whole bays over the slopes (chance 0.12), never sprinkled.
- TRIM (roof edges): parts.trim — dark_oak_stairs barge boards, dark_oak_slab fascia and ridge cap. The timber edge is what keeps the stone roof a plane of its own over stone walls.
- PLINTH: parts.plinth — cobbled_deepslate 3 / mossy_cobblestone 2 / tuff 1, drip cobbled_deepslate_slab; reserves at the south door, west door and east window bays.
- FLOOR: parts.floor — primary mixed flags at grade, secondary spruce 6 / dark_oak 1 boards on the loft, accent packed_mud (scullery earth floor).
- FRAME: parts.frame — dark_oak_log posts/jambs/lintels, andesite_slab sills, dark_oak_trapdoor shutters.
- GROUND: parts.ground — grass_block turf, dirt subsoil, dirt_path 3 / gravel 1 / coarse_dirt 1 path, accent podzol 2 / rooted_dirt 1 / moss_block 1 weathered in clumps at the wall foot.
- On top of the tables (furniture, glazing, lights, plants): spruce_door, glass_pane, spruce_stairs/spruce_planks/spruce_fence (flight), lantern + campfire, red_bed / barrel / brown_carpet / crafting_table / spruce_slab / stripped_spruce_log / dark_oak_slab (furnishing), oak_log firewood, garden plants.

Roof and wall are different families: true, with prose.roof's one exception — the stone alternate is the table the style gives for exactly this prompt, and it is carried by the moss laid heavily in clumps at the eaves and in bays, the dark oak barge boards, fascia and ridge cap from parts.trim, and the stair texture against the wall's full blocks. Re-read against the delivered histogram: moss_block 30+ on the skin, dark_oak_stairs/slab edging both present. True.
Frame darker than the wall, two timbers at most: true — dark_oak_log (98) and its dark oak trims read dark against the grey mottle; the only other timber is spruce for boards, the flight and the doors. True.

Never check: no quartz, concrete, prismarine, copper, soul/sea light, glass block, birch, sandstone or smooth_stone anywhere; lint off_palette clean.

## Plan
- Footprint 11 x 7 (odd spans, long side ~1.5x the short), ridge east-west along the long side.
- Ground storey 5 courses (y=1..5, storey_courses), loft deck at y=6, knee wall to y=8.
- Roof: alternates.roof.stone, gable, pitch 1, overhang 1; eave y=9, ridge y=13; ends in the wall mix; dormers south (x=2..4) and north (x=5..7) on the skin_y+1 faces from RoofPlan.
- Asymmetry: chimney stack on the north wall (x=8..10, out to z=-2) run to y=16 with the hearth opening south into the hall; a lean-to wood store on the north wall west end (x=0..6); two gabled dormers.
- Doors: front door south at x=5 (path leaves south, centred), garden door west at z=3.
- Rooms: hall east (hearth, table against the partition, flight x=3..8 rising west to the loft); scullery west (earth floor, counter on the north wall, west window, passage doorway in the partition); loft open to the ridge (bed on the south side, standing lanterns, dormers + west/east loft windows). Focal element: the mossy stone roof over the timber-edged gables, with the chimney stack and dormers.
- Rafter-tail notches (eave + fascia cells knocked to air) on south/east/west break the long eave and fascia runs; the north is broken by the stack. Relief bands (stone_bricks mix, proud) break the long south and east wall runs.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 20261001-183225 | 6 flat_walls + 1 sealed_rooms | 0.0% | 5 | 4 | 5 | 5 | 4 | 4 | 5 | 4 | first build |
| 2 | 20261001-185020 | 0 (clean) | 0.0% | 5 | 5 | 5 | 5 | 4 | 5 | 5 | 4 | counter off the west door (sealed scullery), table clear of the passage, windows to y=4..5 so sills stop re-seating the drip course, wall_relief bands south+east, north dormer, eave/fascia notches, lantern to x=4 |
| 3 | 20261001-185459 | 0 (clean) | 0.0% | 5 | 5 | 5 | 5 | 4 | 5 | 5 | 5 | west gable lost one ground window (busy cluster), eave moss 0.7 -> 0.55 |

## Delivered
runs/20261001-185459-mossy-stone-cottage — the rule: lint-clean (0 findings) beats build 1; of the two clean builds it is the latest and scored highest (sum 39 vs 38).

## Known issues
- The stacked ground+loft window pairs share a frame column on the west and east gables (seen in iso_090/iso_135); reads slightly modular, left as-is.
- The south facade's two window bays flank the door near-symmetrically; the dormer above-left and the relief bands keep it from reading as a mirror (iso_045).
- Two rafters' worth of notched eave cells per side break the long eave/fascia faces; at a glance they read as aged rafter tails (top, iso_045).

## What the vocabulary lacked
- A way to hang a lantern from an iron_chain: `place` refuses a lantern whose support is a chain, so the lantern hangs straight off the eave instead.
- window_row cannot place a 1x2 framed opening in a 4-cell stretch (frame width + margins need 5), so the south row was laid as two hand-framed openings.
- framed_opening jambs and lintels are flush with the wall, so window frames cannot break a flat-wall run the way a builder's projecting frames would; only sills stand proud.
- A dormer face cannot be 3 courses tall over a pitch-1 span-7 roof (it runs off the slope), so dormers are 2-course and the loft windows sit low.
