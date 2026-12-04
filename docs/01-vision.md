# Vision

Baumeister turns a sentence into a Minecraft building you can drop into your
world. Prompt in: `"a stone cottage with a mossy roof and a small attic"`.
Artifact out: a `.schem` file, ready for WorldEdit or Axiom, plus every
picture and every line of source that produced it.

The builder is a coding agent. You type the prompt into Claude Code or
OpenCode. The agent writes a short Python blueprint against Baumeister's
building API, runs it, looks at renders of what it built, checks the floor
plan, critiques its own work, edits the blueprint, and repeats until the
build holds up. The game is never running during any of this, and no model
is ever trained.

## The idea

Image generation made building generation feel inevitable: describe a thing,
get the thing. For Minecraft the equivalent of the image file is the
schematic, a portable 3D grid of block IDs that the game's building tools
already know how to import. Baumeister generates that grid.

Baumeister itself contains no AI code. It never calls a model. It is the
vocabulary the agent writes in, the eyes the agent sees with, and the memory
the agent draws on:

- **Vocabulary**: parameterized primitives (walls, roofs, openings) and named
  techniques (gradients, depth, texturing) that encode how builders build.
- **Eyes**: a renderer that draws true block shapes with real textures from
  several angles, plus text queries for the facts pictures hide.
- **Memory**: palettes, proportions, retrieval cards, and exemplar renders
  derived from real builds, and later from your own.

The loop that connects them is the coding agent's own turn-by-turn behavior,
steered by a skill file. That is the single most important design choice in
this project: the harness already exists, so Baumeister builds only what the
harness lacks.

## Three surfaces

**The engine.** A library, a CLI, and a skill. Prompt in, schematic out, in
a run directory you can inspect. This is v1 and the foundation for everything
else.

**The studio.** A local web app where every build you have made lives.
Browse renders, open a build to see its prompt, iterations, blueprint, and
schematic. Rotate it in an interactive 3D viewer, and eventually walk around
inside it. Tag, favorite, compare versions, and remix: pick a build, say
"make it older and add a second floor," and the agent starts from that
blueprint instead of from nothing. Your favorites become the agent's
exemplars, so its taste grows from your builds.

**Live mode.** You are in your world and the agent adds and edits buildings
while you watch. The same loop runs, but blocks go into the running world
instead of a file, and the agent can read the world back to see terrain and
what is already there. Place a building where you stand, edit one in place,
add several, then a whole settlement planned by an orchestrator with a
builder agent per plot. Every live placement still lands in the studio.

All three are local. Nothing is hosted, nothing is monetized, and the whole
thing runs on one machine.

## North stars, in order

1. **One great cottage, inside and out.** Exterior that reads as hand-built.
   Interior with floors, a stair between levels, light, and rooms you can
   walk between. Not LEGO-blobby, not diamond-block AI slop. This is the
   whole game until it isn't. Castles are on the same road and arrive when
   the technique library and the size bound grow.
2. **Taste from data.** Palettes, proportions, exemplars, and a technique
   library that make output look like it came from a builder. See
   `05-data-strategy.md`.
3. **The studio.** Every build browsable, viewable, and remixable.
4. **Live mode.** The agent in your world, one building at a time, then
   editing in place.
5. **The city.** A planner lays out a settlement, builder agents fill the
   plots, code stitches the result. "Move the market to the waterfront."
6. **The show.** A visible bot builds the settlement block by block while
   you and your friends watch.

## Non-goals

- **No trained generative model.** Voxel transformers and diffusion models
  over schematic datasets exist. The code-and-critique loop is more capable
  per unit of effort, more inspectable, and improves for free as the models
  behind the harness improve.
- **No model calls inside Baumeister.** The harness owns the model, the
  conversation, the cost, and the stopping decision. If a feature seems to
  need Baumeister to call a model, the feature belongs in a skill.
- **No hosted service.** Everything local, for one person and a few
  friends. Public launch is a moment, not a product.
- **No Bedrock support.** Java Edition only.
- **The game is never a dependency of generation.** Live mode is a delivery
  path, not a generation path.

## Principles

- **Quality is the moat.** Text-to-schematic tools already exist. The wedge
  is taste: builds that look hand-made. Judge every decision by what it does
  to output quality.
- **A build is a program.** Blueprints are Python source. That is what makes
  builds reviewable, diffable, remixable, and promotable into the library.
- **Every artifact is inspectable.** Schematics, renders, run logs, and
  blueprints are plain files. If a build is bad you can see exactly why.
- **The harness is the loop.** Capability growth comes from feeding the
  agent better vocabulary, better eyes, and better memory, not from building
  machinery the harness already has.
- **Open source from the docs up.** Decisions are written down with their
  reasons so the project can be picked up, forked, and argued with.
