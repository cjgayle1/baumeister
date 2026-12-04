# Data strategy

Baumeister's quality bet is that taste can be derived from real builds and
from what builders have written about building. This document covers what
is derived, from where, and the rules that keep it clean.

## The constraint that shapes everything

**Raw builds do not fit in context.** A good castle is hundreds of
thousands of blocks. No agent sees one whole. So "give the agent data"
means deriving forms that fit in context, and the corpus is used for those
forms only.

## What is derived

### Palettes

Per style, a histogram of which blocks appear and in what ratios, stored as
one small TOML file per style under `src/baumeister/data/` (P1 D8, P3 D10). Used as the default material sets and as the
tables the agent picks each part's materials from before designing. Needs a
few dozen builds per style.

### Proportion statistics

Measured across builds: wall height per floor, window spacing and size,
roof pitch, overhang depth, footprint-to-height ratio, room sizes. Stored
as a table. Used as primitive defaults and as lint thresholds. Needs
hundreds of builds.

### Retrieval cards

One markdown file per build: footprint, height, floor count, roof type,
materials, an ASCII floor plan per level, a silhouette sketch, and a short
description. The agent greps the cards directory for "pagoda" and reads
three before designing one. Better with thousands, works with hundreds.
No embeddings, no index: files the agent can grep are simpler and
inspectable, and the harness already has grep.

### Exemplar renders

A small curated set, about five per style, of Baumeister's own renders of
real builds. During critique the agent sees one beside its own render, so it
judges against a concrete target instead of vibes. These are the one
derived artifact that is close to a picture of someone's work, so exemplars
that ship in the repo carry explicit permission from the builder.

### Techniques: from text, validated on the corpus

Techniques are **not** mined from geometry. Prior attempts at that reached
55 percent style classification on 391 builds and shape grammars from nine
buildings, and neither produced a named technique. Meanwhile the community
has already named and defined the vocabulary in writing. So techniques are
taken from those guides, implemented as code in the building API, and the
corpus is used afterward to confirm that top builds exhibit them. See
`04-building-api.md`.

### Your own builds

Once the studio exists, favorited builds feed the same pipeline: palettes,
cards, and exemplars derived from your own work, so the agent's taste
converges on yours.

## Sources

The corpus is **curated, not scraped**. The pipeline takes a local folder
of schematic files from anywhere, with a provenance line per file recording
where it came from and what permission applies. Realistic size: a few
hundred to a few thousand builds, which is enough for everything above.

Where builds come from, honestly:

- **minecraft-schematics.com**: direct downloads, no scraping restriction,
  files remain the authors' copyright. Fine for private analysis.
- **Planet Minecraft** and **Abfielder**: the volume sources, and both
  prohibit systematic extraction in their terms. Never scraped. A person
  downloading individual builds they like for private analysis on their
  own machine is a different act and is fine.
- **Builders directly**: for exemplars, ask. The most recent academic work
  in this space did exactly that.
- **3D-Craft**: 2,500 annotator-built houses under a research license.
- **Public "schematic datasets"** on Kaggle and HuggingFace: none document
  provenance. Not used.

## Rules

Hard rules, not preferences:

1. **Never redistribute source builds.** Downloaded files do not enter
   this repository, its releases, or any hosted corpus. Only derived
   artifacts ship.
2. **Derived artifacts must be transformative.** A palette or a card is
   not a substitute for the build. If a derived artifact could stand in
   for downloading the original, it is too close.
3. **Exemplar renders ship only with permission.** Everything else derived
   is small enough not to need it.
4. **Respect the sources.** No automated extraction from sites that
   prohibit it. Rate limits and attribution where downloads are allowed.
5. **Provenance on every file.** The corpus manifest records source, date,
   and permission for each build.

## Pipeline sketch

```
corpus/                        local, gitignored, with provenance.csv
  ─▶ parse (.schem v2/v3, .schematic, .litematic, .nbt via our own readers)
  ─▶ curate (spot-check, tag by style, drop the weak ones)
  ─▶ derive palettes           (group-by, cheap)
  ─▶ derive proportions        (measure, aggregate)
  ─▶ derive cards              (flat projections + a short description)
  ─▶ render exemplars          (curated, permissioned)
  ─▶ validate techniques       (detector per technique, prevalence in top builds)
  ─▶ data/ directory, versioned with the code
```

## Success measure

Builds produced with the data context must visibly beat builds produced
without it, on the fixed benchmark prompts, judged by the lint and by the
human rubric in `09-evaluation.md`. If the data does not move the needle,
the strategy is revisited before it is expanded.
