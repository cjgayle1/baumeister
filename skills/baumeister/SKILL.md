---
name: baumeister
description: Minecraft builds and Baumeister run remixes. Builds Minecraft Java Edition structures offline as WorldEdit .schem files. Use when the user asks for a Minecraft structure or schematic, or gives a Baumeister run path and a requested change. Existing builds require a Baumeister run directory with its blueprint.
compatibility: Needs the baumeister CLI on the path with Node, the renderer and the asset cache installed, and a model that can read PNG files.
---

# Baumeister

What comes out is `runs/<run>/final.schem`, a schematic WorldEdit pastes as it is. You get there
by one loop: write a blueprint, build it, look at the pictures, have them critiqued, edit small,
build again, and stop when the finish checklist at the end of this page holds.

## What good looks like

A human scores the delivered build on eight lines, one to five each. Every step below serves
one of them, and the critique after every build scores the same eight:

- **massing**: the building reads as intentional from a distance.
- **depth**: no flat wall, with trim and gradients where builders put them.
- **palette**: disciplined, in the style, at deliberate ratios.
- **roof**: the right family for the style, with an overhang and clean corners.
- **openings**: windows and doors placed with rhythm and framed.
- **interior**: floors, circulation, light, rooms that make sense.
- **fidelity**: the thing asked for is the thing built.
- **builder**: a builder would claim it.

Two rules come before any step, because the last build made without this skill lost its points
on exactly these two.

**The roof is a plane of its own.** It is built in a material the wall does not use, so that
from any view the eye separates roof from wall. Read `prose.roof` in the style file and do what
it says. The gate cottage before this skill scored three on palette because its roof and walls
were one grey family, and no amount of moss on top made them two things.

**The palette is the style's, with contrast in it.** A dark timber stands against the stone,
ageing sits where damp sits, and the blocks come from the style's tables at their weights. Read
`prose.reads_as` and `prose.palette` for what that means block by block. A palette without a
second, darker material reads as one material with noise on it.

Then proportion before detail. `prose.reads_as` ends on the sentence to hold onto: a box with
touches is still a box. Massing and proportion are decided in the plan, before any block is
dressed, because nothing dressed onto a wrong mass makes it right.

## Requirements

- A model that can read PNG files. The loop is reading pictures, so a model that cannot see the
  renders is editing blind and the critique step is a guess.
- `baumeister --version` answers on the shell. Builds go under `runs/`, one directory per build,
  and the blueprint lives under `blueprints/`. Both directories are created on first use.
- If `baumeister build` fails naming Node, the renderer or the assets, the message names the
  command that fixes it. Run that command and build again.
- The reference writes its commands as `uv run baumeister ...`, which is the same command in a
  checkout. Here the command is `baumeister ...`.

## The procedure

Ten steps. Each ends on the condition that says it is done, so check the condition before moving
on. Steps 6 to 10 are the loop, and the loop runs while the budget holds.

### Remix a run

Use this branch when the user gives a parent run path and a change. Read the reference and style
in steps 1 and 2. Follow this branch in place of steps 3 to 5.

1. Read the parent path. If it comes from Studio, decode the quoted JSON string to get the path.
   Resolve it to an absolute path. Read the parent's `manifest.json` for its prompt, seed, style
   and iterations.
   Copy the `blueprint.py` from the highest listed iteration index to a new `blueprints/<slug>.py`.
   Use a fresh slug so the parent stays intact. Done when the new file matches the saved blueprint.
2. Apply the requested change to the copy. Carry forward the parts of the parent prompt the
   change leaves in place. Record the child prompt, palette and plan in the new notes file, with
   the palette checks from step 3. Done when the copy implements the change and the notes
   describe the child build. Continue with the remix command in step 6.

### 1. Read the reference

Read `reference/api.md`, beside this file, whole and once. It is the entire vocabulary a blueprint
is written in: the values, the coordinate frames, the conventions, every primitive and every
technique with its parameters. Its own "Writing a blueprint" chapter explains the four commands,
the flat-walls rule and the `origin` row, so this page does not repeat them.

Done when you have read the values, the conventions and the technique list, and can say which
technique dresses a wall, which builds a roof and which lays the ground.

### 2. Read the style file

Read `styles/rustic-medieval.toml`, beside this file. It is the one style today: a prompt that
says rustic, medieval, cottage, farmhouse, chapel or anything of that family means this file,
and a prompt that names no style gets it too.

Read `prose.reads_as` first, because it says what the finished building is supposed to be. Then
read every table with its comments, because each comment says which call reads which role. Read
`prose.never` and the `never` list last, so the excluded blocks are fresh when you choose.

Done when you can say which roof table you will use and why: `parts.roof`, the timber roof that
is the cottage default, or `alternates.roof.stone` when the prompt asks for a mossy stone roof.

### 3. Choose the palette and write it down

Choose the palette part by part: for each role, the block or the table's weighted list, with
its weight, as `prose.palette` describes. The reference's chapter on the block vocabulary
says how a palette is counted, and why the material count `query stats` reports is a larger
number. Write the list into the notes file (`blueprints/<slug>.notes.md`, the shape is under
The notes file below) before you design anything, because a palette chosen after the
massing is chosen around whatever the massing already looks like.

In the blueprint, load the sets by part rather than typing them out:

```python
from baumeister.style import Part, default_style

STYLE = default_style()
WALL = STYLE.materials(Part.WALL)
ROOF = STYLE.materials(Part.ROOF)
```

For the mossy stone roof the roof line is `STYLE.materials(Part.ROOF, alternate="stone")`.

The worked example in the reference shows a hand-made `MaterialSet`. A hand-made set is fine
only when every block in it comes from the part's table in the style file, so that the weights
stay the style's and the never-list stays respected.

Two checks, each written into the notes as a sentence that is true:

1. The roof's blocks are not the wall's family. `prose.roof` names the one exception the style
   allows and what carrying it needs; write the check against what it says.
2. The frame is darker than the wall, and the whole palette holds at most two timbers.

Then check every block on the list against `never`. Nothing on that list goes into the building.

Done when the notes file holds the list and both checks are written as true.

### 4. Plan the massing

Write a few lines into the notes under Plan. Name every one of these:

- the footprint, in odd spans, per `prose.reads_as`, because a ridge and a door centre only on
  an odd span;
- the storeys, at `proportions.storey_courses` floor to floor, with a knee wall above any upper
  deck as the reference's conventions explain;
- the roof: which table, its pitch from `proportions.pitch`, its overhang, where the ridge runs;
- one asymmetry: an outshot, a stack on one gable, a lean-to, a porch;
- the side the door faces;
- the rooms on each storey and where the stair or ladder between them goes;
- the focal element, the one thing the eye lands on first.

Done when the plan names every item on that list.

### 5. Write the blueprint

Write `blueprints/<slug>.py`. Declare the regions at the top and share them, as the worked example
does, so one box feeds the floor, the walls and the roof. For each rubric line reach for the
techniques the style lists under `techniques.massing`, `techniques.depth`, `techniques.palette`,
`techniques.roof`, `techniques.openings`, `techniques.interior` and `techniques.ground`, in the
order listed. Take every number from the style's `proportions` table rather than inventing one.

Done when the file has `API_VERSION = 1` and a `build(b)`, and every region it will dress is
named once at the top.

### 6. Build

Use this command for a new build.

```
baumeister build blueprints/<slug>.py --seed 1 --prompt "<the prompt>" --style rustic-medieval
```

Use this command for a remix.

```
baumeister build blueprints/<slug>.py --parent "<absolute parent run path>" --seed <parent seed> --style "<style>" --prompt "<child prompt>"
```

Shell-quote the decoded parent path when passing it to `--parent`. Use the style requested by
the change, or keep the parent's recorded style. Use `rustic-medieval` when neither names a
style. Shell-quote the style and child prompt too.

Keep the chosen invocation for every build in this loop. A fixed seed keeps the same random
choices across edits. The prompt and style record what was asked for. The command prints a lint
summary, the run directory and every render path.

A refusal names the problem. Fix it and retry the same invocation with the same arguments.
A refused build wrote no run directory, so it does not count against the budget.

Done when `build` prints a run directory and its render paths. On the first remix build, also
check that the child's `manifest.json` records the absolute parent path in `parent`.

### 7. Look

First draw the two straight-on views into the run, because the four default isometrics are
diagonal and a facade is judged straight on:

```
baumeister render --views iso_090,iso_180
```

Then read every render of the iteration, in this order, and Reading the pictures below says
what each one answers:

1. `iso_090` and `iso_180` for the facades and the roof plane;
2. the four diagonals, `iso_045`, `iso_135`, `iso_225` and `iso_315`, for the massing and the roof;
3. `top` for the roof plane and the ground;
4. each `cut_yNN` for the rooms of that storey;
5. the section for storey heights and the roof's fill.

For fine detail crop the picture with whatever image tool the shell has and read the crop. A
larger render is the same pixels at the same scale, so it shows nothing more.

Done when every picture in the iteration has been opened.

### 8. Query and lint

```
baumeister query stats
baumeister query plan --level 1
baumeister lint
```

Run `query plan` once per level the stats reported. The `origin` row of `query stats` is the
offset between your coordinates and build space. Read it from there and never derive it by hand,
because every view name, plan and lint location is in build space and one wrong offset misplaces
every fix.

Done when the three outputs are in hand for the packet.

### 9. Critique

If a subagent named `baumeister-critic` is available, dispatch it with the packet described under
The critique packet below. It has never seen your blueprint, which is the point: it judges what
is on the wall, and you are the worst-placed reader of your own first look.

If no such subagent is available, run the same checklist yourself. Read the renders again before
you reopen the blueprint, score each of the eight lines, and write the findings ranked exactly as
the critic would, because a checklist run from memory of the code judges the intent and not the
picture.

Done when the eight scores and the ranked findings are written into the build table in the notes.

### 10. Edit small

Fix the top three findings and every lint finding, and nothing else in this iteration. The
blueprint is the durable state, and a rewrite throws away what the last build proved. A finding
that needs a structural change is still fixed by the smallest edit that makes it: a region
resized, a call added, a table swapped.

Done when the diff touches only what the three findings and lint name. While the budget holds,
repeat step 6 with the same invocation and arguments.

## The budget

The budget is eight builds, counted as run directories `build` printed. The eighth build is the
final build. After it there are no edits to the blueprint, because an edit made after the last
build is a change nobody looked at, and the last build without this skill shipped exactly that.

The critic runs after every build, the first included, because massing is cheapest to change
before anything is dressed. After the eighth build the critic's findings go into the notes as
known issues rather than into edits.

A shorter session ends the same way. When the budget cannot be spent, the finish checklist runs
on the builds that exist.

## Reading the pictures

Every name and every coordinate in a picture is build space: zero at the build's north-west floor
corner, the frame the `origin` row of `query stats` maps yours onto.

| View | What it answers |
|---|---|
| `iso_090`, `iso_180` | The east and north facades, straight on: window rhythm, the frame against the wall, whether the roof reads as a plane of its own. For a door that faces south or west, draw `iso_000` or `iso_270` the same way. |
| `iso_045`, `iso_135`, `iso_225`, `iso_315` | The massing and the roof from each corner. What looks flat here is judged again straight on. |
| `top` | The roof plane, the ridge, the chimney, the ground and the path. Sprinkled moss and scattered dirt show here first. |
| `cut_yNN` | The rooms of one storey with the storey above removed: partitions, furniture, light, the stairwell. |
| `sec_xNN_e` and the like | Storey heights, the knee wall, the fill behind the roof skin, a floor with nothing under it. |

Two things a picture flatters that text does not: a stair facing the wrong way is in the
`oriented` section of `query stats`, and a hole in a floor is the `*` on `query plan`. When a
render and a cutaway or lint disagree, the cutaway and lint are right.

## The critique packet and checklist

The packet is what the critic gets, and it is the whole world the critic judges from. It carries:

- the prompt, verbatim;
- the path of every render in the iteration: the default set and the two straight-on isos;
- the `query stats` output;
- the `query plan` output for every level;
- the `lint` output;
- the absolute path of the style file, the `styles/rustic-medieval.toml` beside this file. The
  critic runs from the project directory with no way to find the skill directory, so a relative
  path reads nothing.

It carries nothing you wrote: not the blueprint, not the notes, not your plan. The critic reads
the style file for the standard, then the pictures, then answers the checklist.

| Line | Question |
|---|---|
| massing | Does the building read as intentional from a distance, with one asymmetry (an outshot, a stack on a gable, a lean-to) and odd spans, or is it a symmetric box with a hat? Judge from the four diagonals and `top`. |
| depth | Does every face carry something standing proud (a plinth, quoins, sills, a frame, a relief band), with no long flat run? Judge from the straight-on isos, and trust lint's flat-walls finding over the picture. |
| palette | Are the blocks the style's tables at their weights, is `never` respected, does a second timber read dark against the stone, and does ageing sit low and at the eaves rather than sprinkled over everything? Judge from the `query stats` histogram against the style file, then the diagonals. |
| roof | Does the roof read as a plane of its own from `iso_090`, `iso_180` and `top`, in a material the wall does not use, with an overhang, a ridge, and gable ends in the wall's material? |
| openings | Are the windows small, framed, recessed and regular along each face with a margin at the corners, and is the door framed with something to stand on either side? Judge from the straight-on isos. |
| interior | Does every storey have a floor, a stair or ladder to the next, light in every room and furniture where a person would use it, and do the rooms make sense together? Judge from each `cut_yNN`, the section and every `query plan`. |
| fidelity | Is the thing asked for the thing built: every noun of the prompt present, nothing the prompt excluded? Read the prompt again before answering. |
| builder | Would a builder claim it? Name the one change that would most raise the answer. |

The critic returns one score per line, one to five, and then findings ranked by line: the
findings of the lowest-scored line first, ties in the table's order, at most three per line,
each naming the view it was seen in and a build-space cell where one applies. Fix the first three.

When a line scores low, the style's `techniques` table names what to reach for under that line.

## The notes file

`blueprints/<slug>.notes.md`, beside the blueprint, one per building. It is what a reader who was
not in the session learns from, so every heading is filled and none is renamed:

```markdown
# <slug>

## Prompt
<the prompt, verbatim>

## Palette
<one line per part and role: the block and its weight, or the table whose list it takes>
Roof and wall are different families: true, because <the reason>.
Frame darker than the wall, two timbers at most: true, because <the reason>.

## Plan
<footprint, storeys, roof, asymmetry, door side, rooms and stair, focal element>

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|

## Delivered
<runs/<run>, and why the rule chose it>

## Known issues
<one line per finding left standing, with the view it shows in>

## What the vocabulary lacked
<one line per thing you wanted to build and could not, and what you did instead>
```

The Lint findings and Raw share columns of the Builds table are read off the `lint` output; the
raw share is its last line.

The last heading is read by the people who extend the vocabulary, so a wish written there is
the most useful line in the file.

## Failure modes

- **Renders flatter a floating mass.** A block with nothing under it hides behind the angle, so
  the cutaways and lint are trusted over an iso.
- **A nice facade with nothing inside** fails `interior`. The cutaways are read as carefully as
  the isos.
- **Endless cosmetic edits** end on the budget, not on satisfaction.
- **A rewrite is not a small edit.** The run directory keeps every iteration, and the blueprint
  that produced the best one is the one to keep editing.

## The finish checklist

After the final build: no edits, only this list, and the session ends when every line holds.

1. The delivered run is chosen by this rule and named in the notes under Delivered: a lint-clean
   build beats one with findings, fewer findings beat more, then the highest sum of the critic's
   eight scores, then the latest build.
2. The delivered run's `lint` is clean, or every remaining finding is listed under Known issues.
3. Every render of the delivered run has been read after the final build, whichever build it was.
4. The two palette checks of step 3 are read again against the delivered run's `query stats`
   histogram, and still hold.
5. The notes file has every heading filled.
6. The last line printed to the user is the path to `runs/<run>/final.schem`.
