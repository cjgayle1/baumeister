---
type: plan
title: Studio step 3, the gallery and run page design
date: 2026-11-30
status: ready
work-order: docs/work/studio.md, step 3
phase: Studio
upstream:
  - docs/work/studio.md, step 3
  - docs/decisions/2026-11-29-studio.md (D6, D12, D13)
tags: [plan, studio, gallery, design]
---

# Baumeister Studio | Gallery and run page

The gallery is a contact sheet of builds. Use a near-black frame around the
renderer’s pale blue-gray squares, with one quiet caption per image. Open a
run to inspect it at a larger scale, then move through nearby runs without
returning to the grid. The static mock uses real P4 and P3 renders and sample owner marks. Open
the P4 chapel tile to try its views, files and download. Gallery filters,
run paging and blueprint copy are shown for layout.

The chapel, farmhouse and mill renders are 512 × 512, with opaque
`#DDE4EA` backgrounds. The chapel is tall and narrow. The farmhouse and mill
reach close to the sides and bottom. Retain the full frame and its original
material colors. The blue-gray matte makes the render edges disappear in
the larger image well and keeps the same visual reference throughout Studio.

## Tokens

| Token | Value | Use |
|---|---|---|
| Background | `#111317` | Page and sticky filter backdrop |
| Surface | `#191C22` | Fields, action panels, code |
| Raised surface | `#22262E` | Hovered controls, popovers, missing image well |
| Border | `#313641` | Dividers, quiet outlines |
| Control border | `#646C79` | Selects, outlined actions and input boundaries |
| Text | `#F0F2F6` | Prompt, primary labels, code body |
| Secondary text | `#B9C0CB` | Captions, values, inactive tabs |
| Muted text | `#929CAA` | Counts, field labels and helper text |
| Render matte | `#DDE4EA` | Padding around intact renders |
| Accent | `#C7C8FF` | Primary action, links, selected outline and tab underline |
| Accent ink | `#1A1C39` | Text on accent-filled actions |
| Focus | `#A9DBFF` | 2 px outline, 3 px offset |
| Favorite | `#F5C76C` | Filled star on dark surface |
| Left better | `#9CC9FC` | Compare action and saved pick |
| Right better | `#82D9C1` | Compare action and saved pick |
| Tie | `#D1BCFC` | Compare action and saved pick |
| Warning | `#F2B488` | Findings counts and file warnings |

Use `-apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif`.
Use `ui-monospace, "SF Mono", Menlo, Consolas, monospace` for code, filenames,
view IDs and explicit coordinates. Product name 16/22 px at 650. Gallery
caption 14/20 px at 600, provenance 12/16 px at 400. Controls and panel body
13/20 px at 500 and 400 respectively. Run prompt 28/34 px at 650, 22/28 px
below 900 px. Metadata labels and counts 12/16 px at 500. Code 13/20 px at
400. Use tabular figures for counts, scores and angles.

Use spacing values of 4, 8, 12, 16, 24, 32 and 48 px. Use an 8 px radius
for render frames and 6 px for controls and panels. Use 1 px borders and flat surfaces.
Hover and selected-state transitions take 120 ms ease-out. Focus indicators
appear immediately. Gallery image swaps are discrete. Under reduced motion,
disable the automatic rotation and state transitions.

## Gallery

Use a single 52 px masthead with “Baumeister / Studio” as the gallery link.
The filter row sits beneath it, with 8 px vertical padding around 34 px
controls and a bottom border. The masthead scrolls away. Keep the filter row
sticky at the top starting at 720 px. Below 720 px, let it scroll away and
use a two-column layout for four selects, then Favorites and the count on
the third row. Controls are 40 px high below 720 px.

| Viewport width | Columns | Side padding | Gutter | Approximate render width |
|---|---|---|---|---|
| 1680 px and up | 5 | 32 px | 16 px | 358 px at 1920 |
| 1280 to 1679 px | 4 | 32 px | 16 px | 332 px at 1440 |
| 900 to 1279 px | 3 | 24 px | 12 px | 317 px at 1024 |
| 600 to 899 px | 2 | 24 px | 12 px | 362 px at 784 |
| Under 600 px | 2 | 12 px | 8 px | 179 px at 390 |

Center the content and cap the total width, including padding, at 1920 px.
Start the first row 16 px below the filters. Row gap is 16 px, or 12 px
below 600 px. Keep each render frame square with centered `object-fit: contain`
and the render matte behind it. Fill the square edge to edge for square
sources. Round the image frame only. Use the page background for captions.
Keep 8 px between the image and caption and reserve two single-line caption
rows. Ellipsize visually and keep the full text in the link’s accessible name
and on the run page.

Caption line one is the indexed prompt, or the run name when it is blank.
Line two is `set · arm · prompt ID` for a benchmark run. Drop the set from the
caption when that exact set is selected, so arm and prompt stay visible in a
narrow column. Use the run’s style and short local creation date on plain
runs, dropping the style when absent. These two lines are always visible.
Keep judge scores, lint and notes on the run page. Show an existing favorite
as a 16 px filled star on a dark 28 px square at the top right, inset 8 px.
In step 3 it is an indicator with an accessible name.

Use the latest iteration’s `iso_045` as the cover, then the first available
view in the run-page ordering if that file is absent. A pointer with hover
capability over the card starts at the cover. After 650 ms, advance through
`iso_045`, `iso_135`, `iso_225`, `iso_315` circularly, holding each subsequent
frame for 900 ms. Skip missing or failed frames. Decode each image before
showing it and hold the current image while waiting. Start fetching other
angles on hover. Reset to the cover on pointer exit. Touch and keyboard
leave the cover still. In step 3, make the image and caption one link.

Show Set, Arm, Prompt and Tag as compact native selects with visible labels.
Favorites is a star plus text toggle. Keep all five visible, including when a
facet has only its “All” choice. Each default option reads “All.” The Set choices are the collection names.
Arm and Prompt use benchmark arm and prompt IDs, scoped by Set when
selected. Tag uses distinct owner tags. Sort choices by label, with
collections newest first where the names carry dates. Filters combine with
AND and apply immediately. When Set changes, keep compatible Arm and Prompt
choices and clear incompatible ones. Keep Tag and Favorites. Show “42 runs”
at the far right, or “12 of 42 runs” and a “Clear” action when filtered.
Use a polite live region for the count. Order the gallery newest first by
run creation time with stable run ID as the tie-breaker.

First load shows one row of static placeholders using the same square
frames and caption heights. Show “Loading runs…” where the count goes.
Lazy-load below-the-fold images and hold their spaces. Failed or absent
images use “Render unavailable” centered on the raised surface and the
run stays openable. Filtered empty shows “No runs match these filters” and
“Clear filters.” An empty index shows “No runs indexed” and the local command
`baumeister ui import <dir>`. A list request failure shows “Couldn’t load
runs” and “Retry,” keeping the selected filters.

## Run page

Use a 56 px top nav with “← Gallery” at the left and Previous/Next links at
the right. Show position between those two links when browsing a known list.
Center the body at a maximum of 1440 px including the same side padding as
the gallery. Start the image 8 px below the nav. From 900 px, use a
`minmax(0, 1fr)` image column and a right column of `clamp(280px, 26vw, 352px)`,
with a 24 px gutter. Under 900 px stack the image with its controls, the
prompt and metadata, then the tabs. Keep the upper image and lower panels in
the same document scroll.

The image well is `clamp(400px, 66svh, 640px)` tall on desktop and square in
the stacked layout. Both use full-frame contain, centered against the matte.
The well uses the raised surface while resolving the first image or if none
exists. Keep the previous picture in place while switching views and put the
loading or failure message beside the view controls. If switching fails,
restore the active selection to the visible frame and show “Couldn’t load
<view>” with Retry.

Put the view controls in one left-aligned row 8 px below the well, wrapping
on narrow widths. Four 34 px buttons for available diagonal rotations,
labeled 45°, 135°, 225°, 315°, then Top. Keep active state with accent border
and `aria-pressed`. “More views” is a grouped selector for additional stored
iso angles, cutaways, sections and diagrams. Label by meaning and coordinate,
such as “Cut at Y 13” and “Section Z 12 · south”; expose the exact filename
stem in the group option or its help text. Sort iso angles numerically and
sections, cuts and diagrams by axis/level/direction within their groups.
Show the selected extra view label in the selector. Omit empty groups and
controls. Use server-returned actual view IDs and paths. Default to iso_045
then another diagonal angle, other ISO, Top, cutaways, sections, diagrams.
Touch users can choose any view with these controls.

At the top of the right column, show the collection, arm and prompt ID on a
muted wrapping line for benchmarks and the full prompt directly beneath it
as the heading. Show the run name for a blank prompt. Allow normal wrapping
and preserve meaningful prompt line breaks. Put “Download .schem” 16 px
below the prompt as a solid accent link to the delivered schematic, with
the filename in its accessible description. If absent, show “No schematic”
in the same action row.

Below a 16 px gap, use a metadata strip of short label/value pairs laid out
as a two-column definition list, with 8 px row gaps and 12 px column gaps.
Order it Style, Seed, Drop, Harness, Built, Iterations. Show creation time
in browser-local time with its zone and retain the source ISO timestamp on
the time element. Use “Unspecified” for null style. Below the grid, put
“Lint · 7 checks clean · 26 findings” linking to the Lint tab. Use the active
iteration’s values and “Lint unavailable” for a missing report. Clean and
findings are separate counts.

For a benchmark run put a collapsed “Judge scores” disclosure under lint
with a thin divider. Inside, group stored scores by judge label, ordered
by label with the recorded order of lines intact. Show each rubric label,
its recorded value out of 5 and its rationale in plain text. Keep the
rationales visible within the open disclosure. State “No judge scores” in
the disclosure row when none exist. Keep scores tied to the delivered run
as recorded, including while looking at an older iteration.

Tabs span the full content width 24 px below the upper layout. Use 40 px
high, left-aligned labels over a 1 px divider, with a 2 px accent underline
for the active tab. Order Iterations, Blueprint, Lint. All panels start 16 px
under the divider and refer to the same selected iteration.

- **Iterations** shows a horizontal, swipeable strip. Each 104 px wide
  item is the square cover render with “Iteration 01” below and an accent
  outline for the selection. List iterations in numeric order. Select the
  latest on entry. When selecting another, keep the current view if it
  exists there, else use the frame fallback order. Bring the active item
  into view within the strip when opening a deep link.
- **Blueprint** shows the current iteration’s `blueprint.py`, with a
  filename header and “Copy” button that briefly reads “Copied.” Use
  selectable Python text with line numbers outside the selection. Use
  accent for keywords, `#A7D6B1` strings, `#F2B488` numbers and muted
  comments. Preserve indentation and scroll long lines inside the panel.
  If absent, show “Blueprint unavailable.”
- **Lint** shows the check list with readable names and count with unit
  (“Off-palette blocks” and “20 cells”). Put checks with findings first.
  Expand a finding row to read its recorded sample coordinates and detail,
  labeling blueprint and finalized coordinates when both exist. Use
  “Sample locations” for the bounded sample and keep the full check total
  visible. Put zero-count checks in a “Clean checks (7)” disclosure.
  Below checks, show raw placement and carve share where present, along
  with the raw ceiling and any recorded over-limit state. Preserve states
  for both lint schemas. With no report, show “Lint unavailable.”

## Review desk, 3D and remix placement

In step 4, put Favorite and Compare beside the download in the right-column
action row, wrapping below as needed. Keep the gallery star in its existing
corner and make it a separate button over the link area with a 32 px target.
Show the empty star on hover or focus and always on touch. Keep tags and
the free note after the metadata and score disclosure. Show tags as small
text tokens, with an “Add tag” control. A note starts as displayed text or
“Add note” and expands to an inline textarea with Save and Cancel. Use the
same row for saved, saving or could-not-save feedback.

Compare uses its own route. Put two equally sized image wells side by
side at 720 px and up, stacked with Left/Right labels on narrow phones.
Place “Left better,” “Tie” and “Right better” below the pictures in that
order and center the group. Use the left, tie and right tokens for outlines
and text, filling the chosen action with its token and dark accent ink.
Keep the words and selected state visible for color-independent reading.
Put the optional note beneath as one expandable field with inline save
status. Put a picker above each image, with a run choice or Set and Prompt
choices. Offer Arm if the set has multiple matches for the chosen prompt.

In step 5, put “3D” against the end of the image controls and mount the
canvas inside the existing well. When active, add a second control row
below it with a labeled Floor slider, the current Y and a “Full build”
reset. Keep the render controls available to return to the stills. If
assets are missing, keep the still in the well and show
`baumeister assets fetch` beside the viewer controls.

In step 6, use the right column after the scores and marks for a Remix
disclosure. Show the command in selectable mono text and put “Copy remix
command” beside it. Below, show a Parent link and a Children list, each
using the destination prompt or run name. Omit absent relationships.

## Keyboard, navigation and URLs

Use native links, buttons and fields, with a persistent visible focus ring.
Use manual-activation tab semantics. Arrow Left/Right and Home/End move
focus within the tablist. Enter/Space activates a focused tab. In the
iteration strip, Tab reaches iteration buttons and Enter/Space selects.
Keep the gallery link and Previous/Next links available when shortcuts
are undiscoverable.

On the run page, unmodified Left/Right outside an interactive control
moves to the previous/next run in the originating filtered order. A
direct link uses the unfiltered order. Disable missing neighbors and stop
at the ends. Esc closes an open control before it acts as “Back to gallery.”
Skip global shortcuts in editable fields, interactive widgets and the 3D
canvas while operating it. On opening a run, start at the top with focus
on the main region. On returning, restore the gallery’s filters, scroll
position and focus to the card when it still exists. Keep the focus
indicator high-contrast on either the dark chrome or render matte, using
a dark inner edge on the matte.

Use `/?set=…&arm=…&prompt=…&tag=…&favorite=1` for the gallery and
`/runs/<opaque-run-id>?iteration=1&view=iso_045&tab=iterations` for a run
view. Use a server-provided stable identifier for the run path segment.
Keep the originating filter parameters in run links so a reload or shared
link can reproduce the sequence. A view, iteration or tab change updates
the URL with replace history. Run hops push history. An invalid view or
iteration falls back to a valid one and replaces the invalid query.
Step 5 can use `view=3d`; step 4 can use `/compare?left=…&right=…`.

## Exclusions

- Skip masthead slogans, dashboards, oversized headings and card badges.
- Keep hover off the layout. Avoid image crops, tints, zooms and crossfades.
- Keep gallery thumbnails free of form fields and scores.
- Keep judge scores read-only and compare to three picks plus one note.
- Keep the 3D viewer and remix in their assigned places when they arrive.
  Step 3 renders the controls it can use.
