---
type: plan
title: Studio makeover, the second visual and interaction pass
date: 2026-12-04
status: ready
work-order: docs/work/studio.md (ledger, 2026-12-04)
phase: Studio
upstream:
  - docs/decisions/2026-11-29-studio.md (D12, D13)
  - docs/plans/2026-11-30-studio-s03-design.md (superseded for look only)
tags: [plan, studio, design]
---

# Studio makeover

The owner asked for a complete UI and UX makeover of Studio after seeing it
work. This pass replaces the step 3 look (the tokens, layout and component
styling in `2026-11-30-studio-s03-design.md`) across every page. It stays
inside D13: dark, image-first, large renders, minimal chrome, the run page
leads with the picture and keeps iterations, blueprint and lint beneath it.
Behavior, routes, query parameters, API calls and every feature stay. Only
the frontend changes.

References were pulled from Mobbin: Midjourney Organize and Create, Higgsfield
generations and detail, Leonardo, Grok, Artlist, Magnific, Air's version
compare, Gemini's pick prompt, Krea and Copilot's 3D views. What each one
lends is named under each surface below.

## The constraint the renders set

Every render PNG has the renderer's opaque `#DDE4EA` matte baked in. Builds
cannot float on the dark page without keying the matte, which leaves light
fringes on anti-aliased edges. So renders are shown as light plates on a dark
stage, and the chrome is built around that: plates edge to edge with tight
gutters, a dark stage with a soft vignette behind the large plate, nothing
light competing with the plates.

## Tokens

| Token | Value | Use |
|---|---|---|
| `--bg` | `#0D0E10` | Page |
| `--sidebar` | `#111214` | Sidebar, top bars |
| `--stage` | `#08090A` | Behind the large plate and the 3D canvas |
| `--surface` | `#16181B` | Panels, fields, code |
| `--raised` | `#1E2125` | Hover, popovers, menus |
| `--line` | `rgb(255 255 255 / 7%)` | Dividers, quiet outlines |
| `--line-strong` | `rgb(255 255 255 / 13%)` | Control outlines |
| `--text` | `#ECEDEF` | Primary |
| `--text-2` | `#A4A9B1` | Secondary, values |
| `--text-3` | `#6F7580` | Labels, counts |
| `--plate` | `#DDE4EA` | The render matte, for empty plates and loading |
| `--accent` | `#86D97B` | Moss green: primary action, selection, active nav |
| `--accent-ink` | `#0B1A09` | Text on accent fill |
| `--accent-soft` | `rgb(134 217 123 / 14%)` | Selected backgrounds |
| `--favorite` | `#F5C76C` | Star |
| `--left` | `#7AB8FF` | Left better |
| `--right` | `#F2A86B` | Right better |
| `--tie` | `#C6B6FF` | Tie |
| `--warning` | `#F2B488` | Lint findings |
| `--danger` | `#FF8A80` | Errors |
| `--focus` | `#A9DBFF` | 2 px focus ring, 2 px offset |

Type: Inter Variable, bundled with the page through `@fontsource-variable/inter`
(SIL OFL, noted in NOTICE.md) so Studio stays offline, falling back to the
system stack. Mono: `ui-monospace, "SF Mono", Menlo, Consolas, monospace`.
Tabular figures everywhere numbers line up. Sizes: 12/16 labels, 13/20 body
and controls, 14/20 card captions, 22/28 run prompt (18/24 on phones), 15/20
section heads at 600.

Radii: 12 px plates, 8 px controls and panels, 999 px pills. Floating bars use
`rgb(22 24 27 / 78%)` with a 16 px backdrop blur, a `--line-strong` border
and `0 12px 32px rgb(0 0 0 / 45%)`. Motion 140 ms ease-out, none under
`prefers-reduced-motion`. Spacing on a 4 px grid.

## The shell (Midjourney, Higgsfield)

A left sidebar, 232 px, replaces the top header on wide screens:

- The mark (a small isometric cube in SVG, moss top face) and "Baumeister
  Studio".
- Nav: Gallery, Favorites (count), Compare, Picks. Active item is
  `--accent-soft` with `--text`.
- Collections: each benchmark set with its run count; choosing one applies the
  gallery's set filter.
- Tags: the most used tags with counts; choosing one applies the tag filter.
- Footer: run count and folder count, quiet.

The sidebar collapses to a 64 px icon rail (a toggle, remembered in
localStorage behind try/catch). Under 900 px it becomes a top bar with the
mark, the current page name and a menu button opening the sidebar as a sheet.
Route changes must not leave a visible focus ring on the main region (focus
it with `tabindex="-1"` and no outline for programmatic focus).

## Gallery (Midjourney Organize, Higgsfield, Leonardo)

- A sticky toolbar at the top of the content: the page title (All runs, the
  collection name, or Favorites) with the count, then filter pills: Set, Arm,
  Prompt, Tag as pill-shaped native selects (keep them selects, so they stay
  comboboxes with the same accessible names), Favorites as a toggle pill, and
  Clear when anything is set. On the right, a density switch (S, M, L)
  that sets the column width, remembered locally.
- Runs grouped under date headers (Today, Yesterday, then "Dec 2, 2026"),
  newest first, as the gallery orders them now.
- Cards: the plate fills the card, 12 px radius, 8 px gutters at S and M, 16
  at L. The four-rotation cycle on hover stays. On the plate: favorite star
  top right when favorited (and a hover star button to toggle it if the page
  already supports favoriting from the card; otherwise only the indicator),
  a lint badge top left when the run has findings, and a remix-children
  badge when it has children. Hover lifts the plate 2 px with a soft shadow.
- Caption below the plate: the prompt on one line, then a meta line of quiet
  text (style, arm or harness, date). At S density the caption hides and
  shows as a gradient overlay at the bottom of the plate on hover and focus.
- Empty and loading states: skeleton plates in `--surface` with a slow
  shimmer; an empty filter result says what to clear.

## Run page (Midjourney Create, Higgsfield, Artlist, Magnific)

Two panes under a slim top bar.

- Top bar: back to the gallery, a breadcrumb (Gallery / collection / the
  run's short id in mono), and on the right Previous, "3 of 137" and Next.
  Keyboard: left and right arrows page, Escape goes back to the gallery, F
  toggles favorite. Ignore keys while a field has focus.
- The stage (left, fills the height of the viewport under the bar, `--stage`
  with a soft radial vignette): the large plate centered with 12 px radius.
  A floating view bar centered at the bottom of the stage (Krea): the angle
  buttons, Top, More views, and 3D, as a segmented pill. The iteration strip
  runs down the stage's right edge as small plates (Midjourney), current one
  outlined in accent; with one iteration it hides.
- The inspector (right, 380 px, scrolls on its own): the prompt as the h1,
  with a quiet Copy prompt button; the action row (Download .schem filled in
  accent, Favorite, Compare); Details as label and value rows (style, seed,
  drop, harness, built, iterations); Lint as a status line with a colored dot
  that opens the Lint tab; Tags as chips with an inline add; the Note; Remix
  as a collapsible section with the command in a code block and its copy
  button; Lineage with Parent and Children as small plate thumbnails.
- Below the two panes, full width: the Iterations, Blueprint and Lint tabs,
  restyled (underline tabs in accent, code in `--surface` with line numbers
  muted).
- Under 1100 px the inspector moves below the stage; the stage keeps a square
  plate.

## 3D (Krea, Copilot, Higgsfield angles)

When 3D is on, the stage holds the canvas on `--stage`. The floor slider
becomes a floating vertical panel at the stage's left edge showing the cut
height, with Full build beneath it. The view bar stays at the bottom. Loading
shows a centered spinner over the last plate.

## Compare (Air, Gemini)

- Header: "Compare" with a segmented control, Runs or Collections, in place
  of the separate button.
- Two panes side by side, each with its own picker bar on top (the existing
  selects, restyled as pills) and the plate filling the pane. A thin divider
  between them. The angle buttons stay shared.
- A floating verdict bar centered at the bottom: the question "Which build is
  better?", then Left better, Tie and Right better in their colors, and Add
  note. Keyboard 1, 2 and 3 when no field has focus. The saved pick shows as
  the pressed button and a colored outline on the winning pane.
- Empty pane: a dashed `--line-strong` plate with a cube glyph and "Choose a
  run".

## Picks

A list grouped by day: each row has the two small plates, the verdict as a
colored pill, the note, and the time; gone or replaced builds show their
state as a quiet pill. Reload and Retry stay.

## What does not change

Routes and query parameters, every API call, idempotent picks, marks merging,
the scroll and card restore on going back, the background refresh, the
accessible names the browser lane uses (change one only when the new layout
makes the old name wrong, and update the test in the same commit), and the
Python package. The built page in `src/baumeister/studio/web/` is rebuilt and
committed.

## Proof

`npm run check` and `npm run build` in `studio/`; the fast suite; the browser
lane with `BAUMEISTER_REQUIRE_STUDIO=1`; screenshots of every page at
1600 × 1000 and 390 × 844, read by the driving session before landing.
