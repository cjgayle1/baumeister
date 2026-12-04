# Building API

The building API is the vocabulary the agent writes blueprints in. Its
design sets the token economy, the error rate, and the ceiling of taste the
agent can express. The agent can only be as good as this vocabulary, which
is why the API is built and judged by hand before any agent touches it.

## Philosophy

Two failure modes to avoid:

- **Raw blocks only.** The agent does all the arithmetic, burns tokens on
  coordinates, gets stair corners wrong, and re-derives the same roof from
  scratch every run.
- **Primitives only.** The API becomes a straitjacket and anything not
  anticipated is impossible.

So: **parameterized primitives + named techniques + material sets + a raw
escape hatch**, in plain Python. Novelty comes from composition. The agent
decides the footprint, how masses attach, floors, where the tower goes,
pitch, materials, and techniques, and it can write its own helper functions
inside the blueprint. An architect with a CAD tool has wall and roof objects
too, and no two houses come out the same.

## Blueprints are plain Python

There is no sandbox. The coding agent already runs arbitrary code under the
user's permission model, so a blueprint is an ordinary module that imports
`baumeister` and defines a `build(b)` function. Loops, functions, math, and
comprehensions are all available. Two rules keep compilation deterministic:

- All randomness goes through the build context's seeded generator. The
  seed is recorded in the manifest. Same blueprint, same seed, same grid.
- Blueprints record the API version they were written against.

The module an author imports from is `baumeister.api`, and the building API
is API version 1: `Region`, `MaterialSet`, the registration decorators and
every primitive and technique come from that one import.

## Primitives (starting set)

| Primitive | Purpose |
| --- | --- |
| `box`, `hollow_box` | Filled and hollow cuboids, the massing tools |
| `walls`, `floor`, `ceiling` | Perimeter and plane construction with thickness |
| `gable_roof`, `hip_roof`, `flat_roof`, `shed_roof` | Roof families with pitch, overhang, and material set |
| `window_grid`, `window`, `door` | Openings with placement and state handling |
| `stair_run`, `ladder` | Vertical circulation between levels |
| `interior_wall`, `room` | Interior partitioning |
| `light` | Lanterns, torches, candles, placed with valid supports |
| `frame`, `pillar`, `beam` | Structural lines and corner treatments |
| `scatter`, `replace` | Probabilistic placement and post-hoc substitution |
| `set_blocks`, `get_block` | The raw escape hatch and read-back |

Block state suffixes (`"oak_stairs[facing=north,half=top]"`) are valid
everywhere a block ID is. Primitives set orientation and half states
themselves; the finalizer computes connection and corner states afterward.

## Material sets

A primitive takes a **material set**, not a single block: primary,
secondary, trim, and accent roles, each of which may be a weighted list. A
wall built from `{primary: [cobblestone 0.6, andesite 0.25, tuff 0.15], trim:
stripped_spruce_log}` gets texture noise for free and corner pillars from
the trim role. A bare block string is accepted wherever a set is and means
the primary role. One-off substitutions after the fact go through `replace`
and `scatter`, which do not change geometry. Per-style palettes ship as
default material sets.

## Techniques: the taste layer

Primitives produce shape. Techniques produce taste. A technique is a named,
parameterized effect that encodes how builders do a thing. The vocabulary
comes from the community's own written guides, not from mining geometry
(see `05-data-strategy.md`). Roughly thirty-six recurring techniques were
extracted; the first fifteen or so are implemented in Phase 3.

Grouped, with the names builders use:

- **Massing and silhouette**: primary and secondary masses, silhouette
  test, hierarchy with one focal element, rule of odds for wall lengths,
  deliberate asymmetry, negative space.
- **Depth and texture**: inset and outset by at least one block, the
  one-block-in rule for pillars, alternating wall depth, pilasters and
  outcropped corners, micro-depth trim with stairs, slabs, and trapdoors,
  inset windows with sills, texturing within a block family, gradients
  (linear drip and clustered), highlights with buttons and trapdoors,
  extensions such as bays and balconies, no flat wall over five blocks.
- **Palette**: three to five blocks in primary, secondary, and accent roles
  with 60/30/10 style ratios, biome-appropriate materials.
- **Roofs**: overhang of one to two blocks, gable, hip, gambrel, mansard,
  saltbox, Dutch gable, shed, dome approximation with rotated stairs.
- **Structure and siting**: post-and-beam framing, terraformed footprint,
  cutting into terrain, foundation skirt.
- **Interior**: floors per level, stair or ladder between levels, light
  sources with valid supports, rooms reachable through doors, ceiling
  height of three to four.

Each technique is a function taking the build context first, such as
`shade_walls(b, region, gradient=...)`, `corner_pillars(b, region, material)`,
`inset_windows(b, region, depth=1)`, `roof_overhang(b, roof, blocks=1)`. The
agent composes them; the technique carries the execution.

Validation is per technique: apply it to a test build, render before and
after, and confirm on the corpus that top builds exhibit it.

## Palette discipline

- The **block registry** knows every block in the target drop.
- The **architectural core** (sixty to eighty) is the default vocabulary.
- The **extended decor** tier is available by name.
- Everything else is reachable only through `set_blocks` and is flagged by
  lint.
- **Per-style palettes** are weighted tables per building part, stored as
  data under `src/baumeister/data/styles/`, drawing on core and decor
  alike; a style may not name a block in no tier. The skill has the agent
  choose its palette from the style's tables before it designs anything,
  part by part, one block or one weighted list for each role, which is what
  real builders do.
- Tier boundaries are a knob. Widening the default set is a standing
  experiment for the eval harness, not a settled fact.

## Growth path

When the agent writes a good helper inside a blueprint, it can be promoted
into the library as a primitive or technique. The studio makes candidates
visible: helpers that recur across favorited builds are the ones to
promote. This is how the vocabulary grows from use.

## Ergonomics

- Blueprints are reviewable, diffable, and remixable source files.
- The API reference the agent reads is generated from docstrings and kept
  within a token budget. It is effectively the prompt.
- Primitives log placements at region granularity for debugging.
- Errors name the primitive and the region, not a stack of coordinates.
