# Well house and storage shed

Blueprint: `blueprints/well_house.py`, built with `--seed 1`.

## Design
- **Well house (7 x 7):** a half-open stone well house. It has a stone-brick base course with a slab-capped parapet, stripped-spruce posts at the corners and mid-sides, a timber wall plate, and open bays above the parapet. The roof is a deepslate-tile gable with its ridge running north-south. The gable ends are mottled cobble/andesite, the barge boards are spruce, and there is a slab-and-tile ridge.
- **The well:** a 3 x 3 stone-brick curb (mixed with mossy and cracked bricks) standing two courses above the floor. The lined shaft runs two courses below grade to water. A windlass of two fence uprights carries a log axle that spans the wall plates, with a chain dropping into the eye. Two lanterns hang from the axle.
- **Storage shed (5 x 5):** spruce plank walls on a cobble footing, with spruce log corners and a timber plate. The shed has a framed door facing the well house across the yard, a small window on the north side and one on the south, and a spruce gable roof. Inside, a barrel/composter counter with a shelf and a lantern. A log-store lean-to on the east wall holds stacked oak logs.
- **Yard:** turf and subsoil aprons with gravel/dirt-path walks to both entrances, a water cauldron trough by the well house entrance, and a barrel and a composter in the yard.

## Lint
- Clean on 7 of 9 checks. Raw placement is 0%.
- `off_palette_blocks`: the 2 water cells in the well. These are intended; it is a well.
- `flat_walls`: the west roof slope eave course is 9 long. That is the minimum for a 7-wide house with a 1-cell overhang. I tried a dormer, but it doesn't fit a roof this small (its ridge would rise above the main ridge), and a chimney would be wrong for a well house.

## Delivered
Run `runs/20261001-173538-well-house`, schematic `runs/20261001-173538-well-house/final.schem`.
