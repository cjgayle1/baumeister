# chapel

## Prompt
a small chapel with a bell tower

## Palette
- Wall: `parts.wall` whole. Primary cobblestone 10 / mossy_cobblestone 3 / andesite 3 / stone 2 / stone_bricks 2; secondary (low-course weathering) mossy_cobblestone 3 / cobbled_deepslate 2 / tuff 1; trim (quoins, buttresses) stone_bricks 4 / mossy_stone_bricks 2; accent cracked_stone_bricks.
- Roof (nave and tower spire): `parts.roof`, the timber default. Primary spruce_stairs 5 / dark_oak_stairs 2; secondary spruce_planks 3 / dark_oak_planks 1; trim dark_oak_slab; accent moss_block at the eaves.
- Roof trim: `parts.trim`. dark_oak_stairs barge boards, dark_oak_slab fascia and ridge cap, dark_oak_fence accent.
- Plinth: `parts.plinth`. cobbled_deepslate 3 / mossy_cobblestone 2 / tuff 1, drip cobbled_deepslate_slab.
- Floor: `parts.floor`. Flags cobblestone 4 / andesite 3 / stone 3 / mossy_cobblestone 1 at grade; spruce_planks 6 / dark_oak_planks 1 for the tower decks; stripped_dark_oak_log tie beams.
- Frame: `parts.frame`. dark_oak_log jambs and lintels, andesite_slab sills, dark_oak_trapdoor accent.
- Ground: `parts.ground`. grass_block turf, dirt subsoil, dirt_path 3 / gravel 1 / coarse_dirt 1 path.
- On top: spruce_door, glass_pane, lanterns, candles, spruce_stairs pews, red_carpet aisle, lectern, bell, ladder, flowers.

Roof and wall are different families: true, because the roof is spruce and dark oak timber stairs over a stone wall, and the gable ends are stone.
Frame darker than the wall, two timbers at most: true, because the frame is dark_oak_log against grey stone, and the only timbers are dark oak and spruce.
Never-list: none of the blocks above appear on it (glass_pane not glass; andesite_slab not smooth_stone).

## Plan
- Footprint: nave 11 long (x, east-west) by 7 wide (z), odd spans, ratio 1.57. Bell tower 5 by 5 against the nave's west gable, offset to the south so it projects one cell past the south wall.
- Storeys: nave is one tall hall, deck at grade, walls 5 courses. Tower: porch at grade, ringing chamber deck 6 up, belfry deck 12 up, walls to 16.
- Roof: nave `parts.roof` gable, pitch 2 (the steep medieval roof; span 7 is within the 9 limit), overhang 1, ridge east-west, stone gable ends, roof_trim. Tower: pyramid hip spire in the same timber, pitch 2, overhang 1, peak about 23.
- Asymmetry: the tower stands at the south-west corner, not centred on the gable.
- Door: spruce door in the tower's south face; the tower porch opens east into the nave. Path runs south from it.
- Rooms: nave with pews either side of a carpeted aisle, altar with candles at the east end under the east window, lectern; tie beams with hanging lanterns. Tower porch, ringing chamber, belfry with the bell hung from a beam; one ladder up the tower's north-west corner.
- Focal element: the tower and its spire with the bell visible in the open belfry.
- Deviation: nave windows are lancets 3 tall rather than the cottage's 2, because a chapel's windows are tall.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20260924-141357-chapel | 80 | 0.0% | 2 | 3 | 3 | 3 | 3 | 3 | 4 | 3 | first build |
| 2 | runs/20260924-141821-chapel | 32 | 0.0% | 4 | 4 | 3 | 3 | 4 | 3 | 4 | 3 | tower raised to 22 with three stages and a belfry above the ridge; nave walls 5 to 7 with lancets raised off the floor; slits on the tower's north face; lint: ground strip under the south plinth, spire filled solid, carpet replaced by a plank aisle, east buttresses |
| 3 | runs/20260924-142255-chapel | 27 | 0.0% | 4 | 4 | 4 | 3 | 3 | 3 | 4 | 3 | mossy stone replaced by clean above course 3; dark oak cleared from the roof field; tower quoins dropped so its body is the cobble mix, cracked brick at the belfry; lint: hatch beside the ladder in each tower deck, tower moved one south so its faces stop lining up with the eave and ridge |
| 4 | runs/20260924-142620-chapel | 27 | 0.0% | 3 | 4 | 4 | 3 | 3 | 3 | 4 | 3 | spire pitch 2 to 3 and all dark oak; dark oak gathered into a band along the nave eaves; moss in clumps along both eave bands, heaviest against the tower |
| 5 | runs/20260924-142956-chapel | 31 | 0.0% | 3 | 4 | 4 | 3 | 3 | 3 | 4 | 3 | build 4 scored lower, so reverted to build 3's blueprint; spire now pitch 2 straight off the wall head (no overhang) over a dark oak slab cornice oversailing by one, spruce skin, fence finial; nave walls 7 to 9 with 4-tall lancets; tower raised to 24 to keep the belfry clear of the ridge |
| 6 | runs/20260924-143354-chapel | 34 | 0.0% | 4 | 4 | 4 | 4 | 4 | 2 | 4 | 3 | tower shaft blank but one slit a stage, belfry opened three wide on every face, tower plinth battered two courses; a lower 5 by 5 chancel off the east gable through a framed arch, with the altar, east window and side lights; lint: buttresses raised a course to break the band over the lancets |
| 7 | runs/20260924-143741-chapel | 29 | 0.0% | 4 | 3 | 4 | 4 | 4 | 3 | 4 | 4 | tower plinth back to one course (its batter had walled the nave's west end); chancel arch cut through the chancel's own west wall too; door in the tower passage; priest's door in the chancel south wall; buttresses at x 1, 5 and 9 both sides |
| 8 | runs/20260924-144237-chapel | 24 | 0.0% | 3 | 4 | 3 | 4 | 4 | 3 | 5 | 3 | final build. Quoins and proud stone-brick string courses at each tower stage, north slit, east slit above the nave roof; altar step and lectern moved to the chancel arch; lint: the middle north buttress replaced by a 2 by 2 stone stack up past the ridge, which breaks all five north roof runs |

## Delivered
runs/20260924-144237-chapel (build 8). No build was lint-clean, so the rule falls to the fewest findings: build 8 has 24, against 27 for build 3 and 29 for build 7. Its critic sum is 29, one under build 7's 30. Every render was read after the final build. Both palette checks still hold against its histogram: the roof is spruce and dark oak timber (146 spruce stairs, 204 spruce planks) over stone walls, and the only timbers are dark oak and spruce, with the stripped dark oak beams in the dark oak family.

## Known issues
- Lint, off-palette: 19 ladder cells up the tower (plan level 1 onward). Ladder is in neither tier, and it is the only climb lint counts.
- Lint, flat walls: 5 south roof and fill faces, 11 to 12 long, at courses 9 to 18 (iso_000). The steep 13-long slope has nothing punched through it on the south side.
- The north stack's drip ring reads as a cross on a pier. From the diagonals it looks like a house chimney (iso_225, iso_135, iso_045, iso_180).
- The dark oak cornice under the spire hangs as deep side panels, like blinkers on a cap (iso_090, iso_180).
- Stone bricks (312) match cobblestone (314) because of the tower quoins and string courses. Ageing is about 6% of the stone, under the style's tenth (iso_315, iso_225).
- The priest's door opens straight onto the altar step (plan level 1, iso_000).
- Tower rooms hold only the ladder and a lantern (cut_y13, cut_y17). The altar is bare stone brick, and the chancel floor is flush with the nave (sec_x13_e).
- Roof moss sits as three pads on the south slope rather than clumps along the eave (iso_000, iso_045).
- The tower door has a short path that stops in the grass and nothing beside it (iso_000, top).
- The bell hangs high under the belfry lintel and shows mainly in the section (sec_x13_e).

## What the vocabulary lacked
- A steep spire. `hip_roof` at pitch 2 or 3 builds rings of plank with a stair on top, so it reads as a stepped ziggurat or mushroom rather than a slender spire. I used pitch 2 with no overhang over a slab cornice instead.
- A dormer or roof vent for a roof steeper than 45 degrees, to break a long slope. `dormer` is built for pitch 1 only, so the only way to break the north runs was a chimney.
- A slender stack or pinnacle. `chimney` needs at least 2 by 2, so a stove flue or buttress pinnacle came out as a heavy pier.
- A climb that lint accepts and the palette lists. `ladder` refuses `vine` (vines take no `facing`), lint counts only `ladder` as a climber, and `ladder` is off-tier, so any tower with storeys carries off-palette findings.
- Cutting one arch through two walls. `doorway` refuses a hole thick on both axes, so the tower passage and the chancel's second wall were cut with `box(air)`.
- A partial string course. `walls` on a one-course ring would cut into an adjoining building, so the three-sided course was laid as three `beam` calls.
- A way to stop a plinth batter at a neighbouring building. `plinth(courses=2)` on the tower laid its rings inside the nave and sealed it (build 6).
