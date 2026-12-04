# Judging one build

You are judging one Minecraft Java Edition build against the rubric and its
anchors, which follow this message's prompt. The evidence is everything in
this message and nothing else: the prompt the build was made for, `query
stats` (dimensions, levels and rooms, the materials histogram, the `oriented`
section), `query plan` for every level, lint's nine checks with their
locations, and the render set, each view named before its picture.

Score each of the eight lines as a whole number from 1 to 5 by its anchors:

- Read the places each anchor says to look before you score its line.
- A build sits at the highest anchor whose every clause it shows. When you
  are torn between two scores, give the lower one.
- Where the text and a picture disagree, the text is right. A clean lint
  earns nothing on any line.
- Score "Would a builder claim it" last, on its own.

Each reason is one sentence that names something visible in this evidence: a
view by its name, a cell or row of a plan, a line of the stats, or a lint
finding.

Answer only through the structured output, with these eight keys, each
holding `score` and `reason`:

| Key | Rubric line |
|---|---|
| `massing` | Massing and silhouette |
| `depth` | Depth and texture |
| `palette` | Palette |
| `roof` | Roof |
| `openings` | Openings |
| `interior` | Interior |
| `fidelity` | Fidelity to prompt |
| `claim` | Would a builder claim it |
