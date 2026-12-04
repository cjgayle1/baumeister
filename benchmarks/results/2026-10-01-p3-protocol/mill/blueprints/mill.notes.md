# Mill by a stream (water excluded)

Blueprint: `blueprints/mill.py`, seed 1.

## Design
- **Mill body**, 11 x 9: a mossy rubble ground floor with stone-brick quoins and buttresses
  capped with stairs. Above it a timber-framed storey of calcite panels in a dark oak frame
  (sole plate, wall plate, posts) with shuttered, framed windows.
- **Roof**: a steep spruce gable with spruce-plank gable ends, a dark oak verge and ridge,
  a dormer on each slope, gable windows, upturned-stair brackets under the eaves, and a
  sack-hoist arm with a chain under each dormer.
- **Stream**: a dry channel 5 wide with banks of mossy rubble and stone-brick coping, and a
  bed of gravel, cobble and coarse dirt. No water is placed.
- **Wheel**: an undershot wheel, radius 5, with dark oak rims, fence spokes and twelve
  spruce paddles. It sits on a stripped-spruce axle that runs from a pier on the far bank,
  through the east wall, to a pit wheel and upright shaft inside.
- **Site**: a sluice gate upstream (posts, head beam, chains, the gate half drawn) and a
  railed plank footbridge downstream. A woodshed lean-to with log stacks stands on the west
  wall. The yard has a path, a lantern post, sacks and plants.
- **Interior**: on the ground floor, millstones on a hurst frame with a hopper, the gearing,
  barrels, a grindstone, hanging lanterns, and a railed stairwell up. In the loft, the
  miller's bed, a counter of stores, hay sacks and wall torches.

## Iterations
1. First pass. The wheel was a clunky box and some paddles floated. There were flat faces at
   the fascia, the wall-plate course and the roof courses, and raw cells were 6.9% (over the
   5% ceiling).
2. Rebuilt the wheel with paddles, spokes and axle drawn by `beam`/`pillar`, which brought raw
   down to 3.6%. Added dormers on both slopes and eave brackets, and dropped the fascia.
3. Added gable windows (their sills break the eave course on the gables) and hoist arms
   (which break it on the slopes). Closed the diagonal gaps in the rim. Stopped laying turf
   over the channel and carving it out, so carve is now 0%.
4. Traced the rim by angle and spaced the paddles evenly. Removed the diagonal arms, which
   didn't read and floated. Switched the plaster to calcite and dressed the yard.

## Delivered
Run `runs/20261001-174511-mill`: lint 9/9 clean, raw 3.6%, carve 0.0%, 2213 cells.
`runs/20261001-174511-mill/final.schem`
