# Blacksmith's workshop — notes

Blueprint: `blueprints/smithy.py`, built with `--seed 1`.

## Design
- **Massing**: 13 x 9 fieldstone hall (cobblestone/andesite/mossy), 6 courses to the eave,
  45° deepslate-tile gable roof with spruce barge boards, ridge east–west.
- **Chimney**: a 5-wide brick forge stack straddling the north wall, battered base, drip ring
  and pot, rising three courses over the ridge. Its firebox opens south into the hall as the
  forge (dressed with `hearth`: log jambs and bressummer, deepslate lining, campfire), with
  the wide firebox gathered into a single flue.
- **Front**: a half-pitch deepslate catslide veranda over the door on log posts, sheltering a
  shoeing bay (anvil, quench cauldron, hay, barrel); an eyebrow dormer above it lights the loft.
- **Texture**: stone-brick quoins, spruce posts standing proud on both gables, framed windows
  with sills and open shutters, plank gable ends with framed loft lights, patchy moss.
- **Interior**: hall with forge, anvil, blast furnace, grindstone, smithing table, quench tub
  and a counter of barrels/furnace/crafting table along the east wall; hanging lanterns. A
  railed spruce stairwell up the west wall leads to a plank storage loft (barrels, hay, lanterns).

## Iterations
1. East-gable chimney, open hall, lean-to: long flat roof/eave faces, floating lean-to posts.
2. Added loft, moved chimney to the north wall so it punches through the north slope.
3. Gabled porch over the door collided messily with the main eave; replaced with a 7-wide
   catslide veranda and a central dormer, which also broke the south eave runs.
4. Widened the stack for a 3-wide forge; bricked the firebox shoulders so only the flue opens.

Lint: 0 findings across all 9 checks, 0% raw cells.

## Delivered
Run `runs/20261001-170930-smithy` — `runs/20261001-170930-smithy/final.schem`
