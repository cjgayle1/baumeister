# Studio and live mode

The two surfaces that turn the engine into the full vision. Both are new
consumers of the grid and the run directory, and live mode is a new
implementation of delivery. Neither changes generation.

## The studio

**What it is for the user.** A local web app, started with
`baumeister ui`, where every build lives. A gallery of renders. Open a
build to see the prompt, each iteration's renders, the blueprint, the lint
results, and the schematic to download. Rotate it in an interactive 3D
viewer, and eventually walk around it in first person. Tag, favorite,
compare two versions side by side. Remix: pick a build, type "make it older
and add a second floor," and the agent starts from that blueprint. This is
the Midjourney side of the project.

**How it works.**

- **Source of truth** is the run directories. The studio never needs
  anything that is not already on disk.
- **Index** is a SQLite file built from manifests: prompt, style, seed,
  drop, timestamps, tags, favorite, parent run, lint score. Rebuildable
  from scratch at any time.
- **Server** is a small Python process serving the index and the run
  files.
- **Frontend** is TypeScript. The 3D viewer is deepslate in the browser,
  the same engine as the critique renders, reading the finalized grid and
  the cached assets. Orbit camera first, first-person walk as a stretch.
- **Remix** provides an instruction to paste into Claude Code. The Baumeister
  skill reads the parent run's prompt and latest blueprint, then builds the
  changed blueprint as a child run.
- **Memory.** Favorited builds feed the data pipeline: their palettes,
  cards, and renders become exemplars. This is the Voyager pattern: the
  library grows from use, and the agent's taste converges on the owner's.

**Dependencies:** P4 (runs exist) and the manifest schema from P1.

### What Studio keeps on disk

Studio keeps its roots, index and picks in the data directory. Marks live
beside the build. The index is rebuilt from the roots list. A build lists
its root again if the list is deleted, and older roots can be added again
with `ui import`. Marks and picks are the saved record of the owner's
review.

- **The data directory** is `BAUMEISTER_DATA_DIR` when it is set, else
  `$XDG_DATA_HOME/baumeister`, else `~/.local/share/baumeister`: the rule
  the asset cache follows for `~/.cache`.
- **`roots.txt`** in the data directory lists every runs root Studio
  indexes, one absolute path per line. `baumeister build` appends its runs
  root the first time it builds there and leaves the file untouched after
  that; a list that cannot be written is one warning, and the build still
  succeeds. `baumeister ui import <dir>` adds a root that already holds
  runs. The file is only ever appended to, so two builds registering at
  once can at worst write one line twice, which the reader drops.
- **`index.sqlite`** in the data directory is the index, rebuilt whole from
  the listed roots and moved into place in one step, so a reader sees the
  old index or the new one and never half of one. Every rebuild takes an
  exclusive lock on `index.sqlite.lock` before reading the roots list and
  holds it through publication. The index is disposable. Delete it and
  rebuild, and it holds the same content.
- **`marks.json`** in a run directory holds the owner's marks on that run,
  independent of the index (D5 of the Studio decisions).
  A run without one has no marks. In a benchmark set it sits in
  the result's `run/` directory, beside that run's manifest. Its shape:

  ```json
  {"schema": 1, "favorite": true, "tags": ["roof", "moss"], "note": "steeper next time"}
  ```

  Studio opens the verified run directory and uses that open directory for
  `marks.json.lock` and the atomic sidecar replacement. It holds the lock
  while reading and merging changes. Tags are trimmed, empty ones dropped,
  and the first of a repeat kept. A reader refuses any
  schema but 1 and a known key of the wrong type, and ignores keys it does
  not know.
- **`picks.json`** in the data directory holds the recorded comparisons.
  It has schema 1 and a `picks` array in recording order. Each object
  stores the two runs as they were placed on screen, the verdict
  (`left`, `right` or `tie`), a note, the UTC time it was recorded, and
  the client's `idempotency_key`.
  Each run identity contains its absolute run `path`, its `fingerprint`,
  and the benchmark `set` name, `arm` and `prompt_id` where available.
  The review fingerprint is the SHA-256 of the raw `manifest.json` bytes,
  a zero byte, and a compact JSON array of PNG metadata from all iterations
  listed in the manifest. Each row holds the render's path relative to the
  run, its size in bytes, and its modification time in nanoseconds. Rows
  are sorted by relative path. Studio checks this metadata without reading
  the PNG contents, so rerendering in place changes the fingerprint when
  any of those values changes. Run IDs stay based on the run path.
  The benchmark fields are null for a plain run, and older benchmark runs
  can have a null arm. Each new UUID records a separate comparison.
  Writers take an exclusive lock on `picks.json.lock` while reading and
  atomically replacing `picks.json`. Here is one entry in the file.

  ```json
  {
    "schema": 1,
    "picks": [
      {
        "left": {
          "path": "/builds/results/test-set/stone-cottage/run",
          "fingerprint": "ee83e1d1006cbc2a04b8e7f7d639f3538f1f3f67d3b02975f8f84264323cb868",
          "set": "test-set",
          "arm": "p4-skill",
          "prompt_id": "stone-cottage"
        },
        "right": {
          "path": "/builds/runs/20261129-133000-cottage",
          "fingerprint": "e892836f1f59d89b2946e1cc22d91fa2ed6d07164caf79672ad13bb80bf25875",
          "set": null,
          "arm": null,
          "prompt_id": null
        },
        "verdict": "left",
        "idempotency_key": "07aaba09-245d-4c9f-b043-47260e634854",
        "note": "The roof suits the prompt.",
        "created_at": "2026-11-29T19:35:00+00:00"
      }
    ]
  }
  ```

Two commands keep the list and the index:

- **`baumeister ui import <dir>`** lists a folder made before builds listed
  themselves, and says what it found. The running server picks up the
  folder on its next refresh. A folder already listed is left alone, and
  a folder holding no run and no benchmark set is refused.
- **`baumeister ui rebuild`** rebuilds the index from every listed root and
  prints one count line. An unreadable run, sidecar or judgement, a run
  with text SQLite cannot store, and a missing or unresolvable root each
  get a line on stderr. The rest is indexed and the command still succeeds.
  A gone root stays on the list, so a disk that is briefly unmounted loses
  nothing.

A listed root is read by what it holds, never by a recorded kind:

- **a runs root**: its children with a `manifest.json` are runs, as
  `build` writes them;
- **a benchmark set**: its children hold result manifests (a JSON object
  with string `set` and `id`), and each result's `run/` is the delivered
  run. The set is a collection in the index, its runs carry the arm, the
  prompt id and the result's status, and the judge's line scores under
  `judge/<label>/<prompt-id>/judgement.json` are stored with them as
  written. A judgement of a different build than the one delivered is
  reported and left out;
- **a results tree**: its children are sets, as `benchmarks/results/` is.
  Its `compare/`, `pairwise/` and probe directories hold no result and are
  passed over.

Roots are indexed in path order, so a run reachable from two listed roots
is indexed once, under the outer one.

### The server and API

Run `baumeister ui` to start the server on `127.0.0.1:8765`.
`baumeister ui serve` takes the same options. Set `--host` to a tailnet
address to make Studio reachable there and `--port` to change the port.
Studio prints the address on startup. Anyone who can reach that address
can read runs and record marks and picks.

Studio accepts the `Host` header on any port for an IPv4 or IPv6 literal,
`localhost`, the machine's short hostname, its Tailscale MagicDNS name
(the short hostname followed by a domain ending in `.ts.net`), or the
`--host` value. Repeat `--allow-host NAME` to accept additional names.
When a PUT or POST has an `Origin` header, it must match the request's
HTTP origin, including the port. A rejected host or origin gets a
plain-text HTTP 403.

The server rebuilds the index on startup and refreshes it in the background
every 30 seconds while it runs. Requests keep using the published index
during a rebuild. Reload the gallery after publication to see new builds and
imports. Run `baumeister ui rebuild` to request a rebuild directly. Marks
are read from their sidecars and appear in the gallery as soon as they are
saved. The manual command waits for another rebuild to finish. Server
shutdown cancels that wait for a background refresh. If a refresh fails,
the server logs the error and tries again at the next interval.

Studio serves the Vite build from `src/baumeister/studio/web/`, the
`web/` directory beside the installed server module. The built entry
point is `index.html`. Extensionless page URLs open the entry point so
the browser can route them. If the build is absent, `/` returns a short
text message and the API remains available.

### The 3D viewer

Choose **3D** in the run's image controls to inspect its finalized build.
Drag to orbit, scroll or pinch to zoom, and right-drag or Shift-drag to pan.
The Floor slider keeps blocks strictly below the displayed Y, measured from
the schematic's bottom. Y 0 hides every layer, and Y 1 shows the bottom
layer, matching the critique cutaways. **Full build** restores the upper layers and **Reset
view** restores the camera.

The viewer reads the run's `final.schem` through Studio and uses the
vanilla asset cache for the run's drop on the machine serving Studio.
3D needs a completed cache for that drop. When the pinned drop's cache is
missing or incomplete, Studio offers `baumeister assets fetch`. The static
renders remain available for every drop.

### Building and testing the page

The checkout and wheel include the built page. Running `baumeister ui`
uses those files directly. To rebuild the page with Node 22, run
`npm ci && npm run build` in `studio/` and commit the updated files
under `src/baumeister/studio/web/`. Run `npm run check` there to
type-check the TypeScript.

The `studio` test lane starts the real server on an ephemeral port with
a temporary run index, then drives the compiled page in headless Chromium.
Install the browser once with `uv run playwright install chromium`.
Run `uv run pytest -m studio` to check the gallery and run page.
Missing prerequisites produce a skip with the reason. Set
`BAUMEISTER_REQUIRE_STUDIO=1` to require the browser lane to run.
The fast suite uses `uv run pytest -m "not paste and not assets and not render and not studio"`.

### API routes

| Method | Route | Response |
|---|---|---|
| GET | `/api/runs` | `{"runs": [...]}`, newest first. |
| GET | `/api/runs/{id}` | The run with iterations, schematic URL, judge scores and remix links. |
| GET, HEAD | `/api/runs/{id}/files/{path}` | A render PNG, blueprint, lint JSON or schematic download. |
| GET | `/api/collections` | `{"collections": [...]}` with each collection's `path`, `root`, `name` and `run_count`. |
| PUT | `/api/runs/{id}/marks` | Merge the supplied changes and return the saved marks and build fingerprint. |
| GET | `/api/picks` | Every saved pick in recording order, with each side's current status. |
| POST | `/api/picks` | Return the new pick with HTTP 201 or the existing pick for a repeated UUID with HTTP 200. |
| GET, HEAD | `/` and page routes | The entry page and built static files. |

The viewer also reads three routes.

| Method | Route | Response |
| --- | --- | --- |
| GET | `/api/runs/{id}/grid` | Finalized schematic in its own frame, with `size`, a block state `palette` and non-air `runs` as `[start, count, palette_index]` rows. The start is `x + width * (z + length * y)`. Zero dimensions or invalid block data return HTTP 422. |
| GET | `/api/assets/{drop}` | `available` indicates a completed cache matching its fetch record. `fetchable` is true for the pinned drop. |
| GET, HEAD | `/api/assets/{drop}/{path}` | An allowlisted blockstate, model or texture file from that drop's cache. |

Gallery filters are exact matches and combine with each other.
Supported query parameters are `collection` (the collection's absolute
path), `set` (its name), `arm`, `prompt_id`, `tag`, `favorite`
(`true` or `false`), `style`, `drop` and `harness`. Each run object
includes an opaque, rebuild-stable `id`, its indexed metadata, its
build `fingerprint`, its current `favorite`, `tags` and `note`, and a
`preview` URL for the latest iteration's `iso_045.png` when available.
`rotations` lists available URLs from that iteration in order
`iso_045`, `iso_135`, `iso_225`, `iso_315`. The `cover` URL picks the
first available rotation, then another ISO angle, top, cutaways, sections
or diagrams in that order. Artifact URLs carry `?v=<fingerprint>` so a
changed build has new image URLs even if its filenames stay the same. The
lint summary includes
`lint_clean`, the count of passing checks, and `lint_total`, the count
of all checks. An unknown count is null. Gallery and detail responses
compute the fingerprint from disk. The detail reads the current manifest
and lists `iterations` in numeric index order. Each contains an `index`, its
`directory`, `renders` as objects with `name` and `url`, and
`cover`, `blueprint` and `lint` URLs. An unavailable file's URL is null.
The detail's `seed_text` preserves the digits of the manifest's integer
seed for browsers.
`judge_scores` contains the judge's `label`, `line`, `score` and
`reason` in stored line order for each label.

### Remix links

`baumeister build <blueprint> --parent <run dir>` requires a readable, regular
`manifest.json` in the parent run directory and checks that the copied fields
are valid UTF-8 before it runs the blueprint. It refuses a build if the parent
manifest already names the new run's output path as its own parent.
The child manifest stores the resolved absolute run path as `parent`, the
SHA-256 of the parent's raw manifest bytes as `parent_fingerprint`, and the
parent's prompt as `parent_prompt`. A regular build still writes `parent`
as null and omits the two added fields.

The run detail includes `parent_run`, `children`, `remix_command` and `remix_unavailable`.

- `parent_run` is null for a run without a parent, a self-reference or a run
  that forms part of a parent cycle. Otherwise it has `id`,
  `prompt` and `exists`. Studio looks for a matching run at the saved path
  first, then for a unique matching fingerprint in indexed roots. An older
  reference with only a path uses that path. If Studio cannot find the
  parent, `exists` is false and `id` and `prompt` come from the saved path
  and prompt. An unsaved prompt is null.
- `children` lists objects with `id` and `prompt`, newest first. Each child
  resolves to this run by the same lookup, which drops the links in a cycle.
- `remix_command` is the text to copy verbatim. Studio substitutes a JSON
  string containing the run's absolute path for `"<absolute run path>"`.
  Replace `<your change>` with the requested change before pasting into
  Claude Code. When the latest iteration has no readable saved blueprint,
  `remix_command` is null and `remix_unavailable` gives the reason.
  `remix_unavailable` is null when the command is available.

  ```text
  Use the Baumeister skill to remix the run at "<absolute run path>". Apply this change: <your change>
  ```

### Review writes

The two mutation routes take `Content-Type: application/json` and require
a `Content-Length` of at most 64 KiB. A marks request supplies one or more
fields. Use a boolean for `favorite` and a string of up to 4,096 Unicode
characters for `note`. Use `tags` to replace the full tag list, or
`add_tags` and `remove_tags` to change individual tags on the saved list.
All three take arrays of strings. A request that combines them applies a
replacement first, then adds tags, then removes tags. The same trimming and
deduplication applies to all three. Use `[]` with `tags` to clear the list,
or `""` to clear the note. Omitted fields keep their saved values, so
`{"favorite": true}` changes only the favorite. The response includes the
saved sidecar fields and the current `fingerprint`, which is null when the
build can no longer be read.

For a pick, send an `id` and `fingerprint` in each of `left` and `right`,
using the identities of the renders the reviewer saw. Send a `verdict`
of `left`, `right` or `tie` and a string `note`. Use an empty string for
a blank note. Generate a new UUID as `idempotency_key` for each new pick
and reuse it when retrying that request.

```json
{
  "left": {"id": "<left run id>", "fingerprint": "<displayed left fingerprint>"},
  "right": {"id": "<right run id>", "fingerprint": "<displayed right fingerprint>"},
  "verdict": "left",
  "idempotency_key": "07aaba09-245d-4c9f-b043-47260e634854",
  "note": "The roof suits the prompt."
}
```

The server recomputes both fingerprints from the manifests and render
metadata before saving a new pick. A repeated key returns the original
saved pick even after either build has changed. A missing fingerprint
returns HTTP 400. A run without a readable manifest returns HTTP 404. A
changed fingerprint returns HTTP 409 and asks the client to reload the
comparison.

`GET /api/picks` returns the stored schema 1 object with a `status`
on each side. `ok` means the run at the saved path has the saved
fingerprint. `gone` means there is no readable run manifest at that path.
`replaced` means a run exists at that path with a different fingerprint.
Picks written before render metadata was included in the fingerprint are
kept. Their sides, including sides with no fingerprint, are reported as
`replaced` if a run is present and `gone` otherwise.

Run file routes accept only `final.schem` or files in an iteration named
by the manifest. Within an iteration they serve `blueprint.py`,
`lint.json` and `renders/*.png`. Unknown run IDs, unlisted files and
paths that traverse directories or symlinks return HTTP 404.

## Live mode

**What it is for the user.** You are in your world. From the terminal you
type "a stone cottage where I'm standing," and the building appears. Then
"make the roof steeper," and it changes in place. Then a few more
buildings. Then "a village around this well," and a planner lays it out
while builder agents fill the plots. The same loop runs the whole time;
only where the blocks go has changed.

**How it works.**

- **Transport** is the GDMC-HTTP Fabric mod, driven through the GDPC
  Python client. It places blocks instantly and reads the world back,
  which editing and terrain awareness need.
- **Delivery** is a second implementation of the delivery interface,
  consuming the same placement events the file writer consumes.
- **World read-back** gives the agent context: terrain heights under the
  footprint, neighboring structures, the player's position and facing.
  The live skill injects a small text summary and a flat projection of the
  surrounding area.
- **Editing in place** reads the existing structure back into a grid,
  reconstructs what it can into a blueprint or works on the grid directly,
  applies the change, and replaces the region. The run directory records
  the before and after.
- **Every live build is still a run.** Blueprint, renders, schematic, and
  manifest land in the run directory and appear in the studio.
- **Prompt channel** is the terminal first. An in-game chat bridge that
  relays chat lines to the harness is a later addition.

**Owner's Java setup, needed only from here on:** Fabric with WorldEdit,
Axiom, and the GDMC-HTTP mod on the current drop. Before live mode, nothing
requires a game client (see ADR-021).

**Dependencies:** P1 (delivery interface, placement events) and P4 (the
skill). The city on top of live mode also depends on P6.

## The show

A third delivery implementation: a Mineflayer bot that joins as a visible
player and replays placement events at watchable speed. It makes no
decisions, so it cannot degrade generation. It turns a generated
settlement into something people can watch get built. Depends on live mode
for the event plumbing and on the city for something worth watching.
