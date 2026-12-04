# Farmhouse with attached barn

Blueprint: `blueprints/farmhouse.py`, seed 1.

## Design
- **House** (11 x 9): two storeys. The ground floor is rubble stone (cobblestone, andesite and mossy cobblestone) with stone-brick quoins. The upper floor is calcite plaster with proud dark oak posts. The gable roof is dark oak with spruce barge boards, and there are four plaster dormers. A stone chimney on the west gable has a brick-lined firebox that opens into the kitchen. A small spruce porch covers the front door on the south.
- **Barn** (13 x 13): taller and deeper than the house, and butted against the house's east gable, so the house roof dies into the barn's end wall. It has a two-course stone sill wall, spruce board walls, and proud dark oak posts on three sides. The big open doors are on the east gable, with a hay door above them. There is also a man door on the south and shuttered windows.
- **Interior**: the ground-floor kitchen has a hearth, a table with benches, a counter and hanging lanterns. A stairwell runs up the north wall to two bedrooms split by a partition. Doors join the house to the barn on both floors. The barn has a hay loft reached by a ladder, with a fence rail, stalls along the north wall, and hay and feed stores.
- **Ground**: grass apron with dirt paths to the front door and to the barn doors, plus hay bales and pumpkins in the yard.

## Lint at delivery
- 7 of 9 checks are clean. Raw cells are 0%.
- `off_palette_blocks`: 5 ladder cells (the loft ladder). This is intentional.
- `flat_walls`: 14 findings, all `roof` faces on the eave courses. Wall faces are all clean. The long eave courses of the barn sit at loft courses. I tried barn dormers to break them up, but removed them because they read worse.

## Delivered
Run `runs/20261001-171707-farmhouse` → `runs/20261001-171707-farmhouse/final.schem`
