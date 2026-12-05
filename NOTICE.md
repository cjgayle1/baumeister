# NOTICE

## Minecraft trademark

Baumeister is an independent, open source project. It is not an official
Minecraft product, is not approved by or associated with Mojang Studios or
Microsoft, and is not affiliated with or endorsed by them. Minecraft is a
trademark of Mojang Studios.

The name "Baumeister" deliberately contains no reference to Minecraft or
any Mojang or Microsoft product or mod loader. Please keep it that way.

## Vanilla game assets

Users download the vanilla client JAR directly from Mojang with
`baumeister assets fetch` or supply their own client JAR. Baumeister extracts
block models, blockstate definitions, and textures to the user's local cache.
The client JAR and extracted vanilla assets are never redistributed through
the repository or its releases.

## Studio bundle

The built Studio page includes React, React DOM, and scheduler. Vite generates
the full third-party notices beside the page as `licenses.md`, and Baumeister
includes them in the wheel. See the [Studio bundle notices](src/baumeister/studio/web/licenses.md).

## Community projects this design is informed by

Baumeister is an independent implementation. Its design leans on ideas and
libraries from earlier open source work:

- [deepslate](https://github.com/misode/deepslate) (MIT): the rendering
  library behind the textured views and the studio viewer.
- [deepslate-mcp](https://github.com/Philogag/deepslate-mcp) (MIT):
  demonstrated headless deepslate rendering with client-jar extraction.
- [mcbuild](https://github.com/harrynull/mcbuild) (MIT): an earlier
  render-critique-edit loop to a `.schem`, whose blueprint-as-code shape
  and cutaway culling logic informed this design.
- [GDPC](https://github.com/avdstaaij/gdpc) (MIT) and the GDMC-HTTP mod:
  the planned live-mode transport.
- [Voyager](https://github.com/MineDojo/Voyager) (MIT): the skill-library
  pattern behind technique promotion and the studio as memory.
- [Mineflayer](https://github.com/PrismarineJS/mineflayer) (MIT): the
  planned bot for the show.
- The GDMC competition: the judging rubric adapted in `docs/09-evaluation.md`.

## Data sourcing

Baumeister derives palettes, proportion statistics, retrieval cards, and
exemplar renders from community builds. Rules this project holds itself to:

- Source builds are never redistributed through this repository or its
  releases. Only derived artifacts ship.
- No automated extraction from sites whose terms prohibit it.
- Exemplar renders of real builds ship only with the builder's permission,
  credited in the data directory.
- Source communities and builders are acknowledged in documentation and in
  any content made about this project.

See `docs/05-data-strategy.md` for the full policy.

## Inter typeface

Studio bundles Inter Variable from Fontsource. Copyright 2020 The Inter
Project Authors (https://github.com/rsms/inter). Inter is licensed under
the SIL Open Font License 1.1. See the [Studio bundle notices](src/baumeister/studio/web/licenses.md).
