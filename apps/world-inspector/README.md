# World Inspector and Region Understanding

This tool turns a map coordinate into a spatial report using the server's extracted
MAP, VMAP, MMAP and DBC data, together with bounded SELECT-only world database queries.
It provides an executable first inspection layer. It does not authorize or implement world editing.

Installed copy: `G:\WoW Stuff\Tools-master\World Inspector`.
Maintained source: `apps/world-inspector` in the AzerothCore repository.
The source survey and staged implementation plan are in [SOURCE_SURVEY.md](SOURCE_SURVEY.md).

## Use it

Open PowerShell and run:

```powershell
$inspector = 'G:\WoW Stuff\Tools-master\World Inspector\Inspect-World.cmd'
& $inspector inspect --map 0 --x -6600 --y -3300 --z 243 --radius 150 --format text
```

This is a Badlands example. JSON defaults to a compact persisted summary. Use the global
`--output-detail full` before the command when the complete structured report is needed.
The default radius is 100 **yards**, matching server coordinate units.
Region dimensions can explicitly use meters; absolute server coordinates always remain yards.

```powershell
# Report all known maps and which extracted sources are present.
& $inspector maps

# Explore all collision layers at an XY point; an ambiguous surface remains unresolved.
& $inspector inspect --map 0 --x -8867 --y 673

# Inspect the upper layer around this reference height.
& $inspector inspect --map 0 --x -8867 --y 673 --z 99

# Use another extracted dataset and configuration. Global options precede the command.
& $inspector --data-dir 'X:\Server\Data' --config 'X:\Server\configs\worldserver.conf' `
  inspect --map 1 --x 1633 --y -4439 --z 17

# Geometry-only operation works without a database or DB connector.
& $inspector --no-db inspect --map 530 --x -1800 --y 5400

# Same-tile offline polygon corridor evidence; cross-tile paths remain unknown.
& $inspector path --map 0 --start -6600 -3300 242 --end -6610 -3310 242
```

Database defaults are read directly from `F:\Desktop\Dinklepack\configs\worldserver.conf`.
Credentials are neither copied into the tool nor included in results or connector errors.
Geometry defaults to `F:\Desktop\Dinklepack\Data`; a different server must pass explicit paths.
The report records its source paths and file hashes, not a claim that another server uses the same data.

## Tool interface

`jsonl` accepts one JSON request per line and emits one JSON response per line.
It keeps bounded geometry/navigation caches for repeated inspection. Examples:

```json
{"op":"inspect","map_id":0,"x":-6600,"y":-3300,"z":243,"radius":150}
{"op":"inspect","map_id":0,"x":-8867,"y":673,"surface_policy":"auto"}
{"op":"maps"}
{"op":"path","map_id":0,"start":[-6600,-3300,242],"end":[-6610,-3310,242],"max_tiles":16}
{"op":"region","map_id":0,"center_x":-6600,"center_y":-3300,"width":400,"height":400,"actor_height":1.5}
```

The response is `{"ok":true,"result":...}` or a sanitized error. Responses default to compact
summaries, with content-addressed `report_id`, stable evidence IDs, confidence and bounded unknowns.
Set `"output_detail":"full"` explicitly to receive a full inspection. Region and point evidence is
archived locally; archived runtime/gameplay evidence is always identified as historical.
It is a local CLI/JSON-lines interface, not an automatically registered Codex MCP connector.
An agent can repeatedly invoke the installed launcher through its normal command tool.
Python callers can use `WorldInspector(data_dir, config).inspect(map_id,x,y,z=...,radius=...)`.
For regions, wrap that same observer with `RegionInspector(inspector).inspect(...)` from
`world_inspector.region`. Point selection, geometry and content interpretation remain authoritative.

## Understand a bounded region

```powershell
& $inspector region --map 0 --center-x -6600 --center-y -3300 --width 400 --height 400 `
  --units yards --actor-height 1.5 --footprint 20 20 --format text `
  --evidence-dir 'G:\Codex_Workspace\Region Reports' --cache-dir 'G:\Codex_Workspace\Region Cache'

# Alternatively supply all four bounds; these are always server-coordinate yards.
& $inspector region --map 0 --min-x -6800 --max-x -6400 --min-y -3500 --max-y -3100 `
  --actor-height 1.5 --footprint 30 30 --detail fine --max-samples 1800

# 365.76 meters is exactly 400 yards. Actor/footprint dimensions also use the specified units.
& $inspector region --map 0 --center-x -6600 --center-y -3300 --width 365.76 --height 365.76 `
  --units meters --actor-height 1.3716 --actor-radius 0.4572 --footprint 18.288 18.288
```

Choose center/dimensions **or** min/max bounds. Optional reference `--z` remains yards and preserves
the point inspector's conservative stacked-floor selection. Region sides are limited to 1–1,000 yards;
whole-zone autonomous exploration remains disabled. Dimension units convert width, height, footprint,
actor radius/height, roughness and footprint spacing. They never convert absolute X/Y/Z or min/max bounds.

`--detail coarse|standard|fine` uses initial target spacings of 75/50/40 yards, refinement depths
1/2/3 and default budgets of 400/1,200/1,800 distinct observations. The initial grid can become coarser
to fit the budget. `--max-samples` accepts 64–3,000. Approximately 55% is reserved for the adaptive
survey and the rest for dense candidate checks. Leaf cells cover the full rectangle without overlap;
shared samples are reused. Elevation, holes, collision, water/navigation boundaries, structures,
recorded content concentrations and prospective sites drive refinement. A budget-limited cell is
still a coarse observation, never a claim that its interior was completely inspected.

Footprint defaults are 20 × 20 yards, actor radius 0.5 and height 2 yards, maximum slope 10 degrees,
maximum plane residual 1 yard, and lattice spacing 5 yards. Adjust with `--footprint`, `--actor-radius`,
`--actor-height`, `--max-slope`, `--max-roughness`, `--footprint-spacing`, and `--candidate-limit` (1–10).
A 20 × 20-yard footprint with a 0.5-yard actor margin uses 49 sample points. Corners, edges, surface
continuity, plane roughness, water, holes, upward/downward overhead faces, conservative model bounds,
local navigation and baked actor dimensions are checked. Unknown evidence rejects the site.

The live Badlands MMAP proving tile is baked for height **1.5789473**, radius **0.5263157** and climb
**1.0526315 yards**. Consequently the conservative 2-yard default cannot establish actor support there.
The example explicitly requests a 1.5-yard actor. This does not certify a larger actor or a live player.

The report contains measured terrain cells, shared-side terrain segments, inferred landforms and
steep bands, area-weighted water/navigation estimates, structure concentrations, recorded creature
and GameObject density, configured patrol crossings, available quest objective populations, service
cluster hints, access anchors and ranked provisional footprints. Rankings expose ordered terms;
distances to anchors do not prove access. Terrain elevations refer to MAP terrain; selected bridge,
cave or interior floors remain separate. Navigation patches are sampled spatial adjacency, not Detour
connectivity. A configured patrol corridor is not a road classification or proof of live movement.

Default output is a regional description plus structured analyses, rather than a dump of point reports.
Every analysis retains sample/cell/record IDs. `--include-evidence` adds the observations to JSON;
`--evidence-dir` creates a unique bundle containing `summary.json`, `summary.txt`, `samples.json`,
`sampling_cells.json`, `content_queries.json`, `broad_point.json`, `source_manifest.json` and checksums.
JSONL exposes the same arguments with underscore names and `include_evidence`, `evidence_dir`, `cache_dir`.
Layer records use coordinates/bounds suitable for future overlays.

`--cache-dir` caches static observations only. The normalized query, masks, dimensions and Python
implementation hashes define its identity. Source SHA-256 checks catch even same-size edits with preserved
timestamps; static directory inventories catch added/deleted files. DBC and low-level readers refresh
on each region operation. Database content is freshly queried and all derived analyses are recomputed
on every run. DB transactions are read-only per content circle, not one atomic region-wide snapshot.
Restart a persistent JSONL process after updating the tool's Python code. Cache/evidence directories
must be outside DataDir; use the external workspace examples to keep server data clean.

Finite samples can miss narrow cliffs, walls, water and obstacles. Dynamic GameObject collision,
scripted use, full collection/escort objectives, visual road textures, continuous clearance and native
reachability remain unresolved. Few database rows never establish unused space. Candidates remain
`provisional_sampled_footprint` and `safe_to_apply_automatically=false`; this operation cannot edit the world.

Before expanding the search, compare the exact rectangle in game. Visit its low ground and steep bands,
check reported structures and patrols, and walk each candidate's center, boundary, corners and interior.
Record actor size, phase/difficulty, collision and water behavior, access route, discrepancies and screenshots.
The tool reports `in_game_compared=false` until that separate verification occurs.

Additional inspection arguments: `surface_policy`, `phase_mask`, `spawn_mask`, `limit`, `collision_height`.
The radius is bounded to 1,000 yards and each nearby content kind to 500 returned rows.
Defaults are phase mask 1, spawn mask 1, result limit 100, and actor collision height 2 yards.
Masks select recorded phase/difficulty memberships; they cannot determine live event visibility.

## What the first version returns

- Map name/ID, terrain area, parent zone, and WMO area context where resolved.
- Terrain height, exact MAP triangle slope/normal, and terrain-hole indication.
- All static vertical collision intersections with model, placement, group and normal metadata.
- A selected floor or explicit vertical-layer ambiguity.
- Terrain/WMO liquid level, type/DBC overrides, water depth and reference-height status.
- Exact XY containment in stored MMAP detail triangles and matching ground support.
- Nearby recorded creature and GameObject origins with horizontal distance and vertical separation.
- NPC role flags, quest relations/objective references, waypoint bounds, group/event/pool/script hints.
- Nearby stored patrol points when the optional content query is available.
- Nearby collision-bearing WMO/M2 model instances, flight nodes, safe locations and trigger volumes.
- Missing/unsupported source status, provenance and limitations.

The output deliberately keeps all height layers in nearby database content queries.
A patrol can cross the region from a distant spawn origin; optional patrol-point results help,
but script-driven movement, wandering envelopes and triggered encounters still need deeper analysis.
Questgiver records are hub hints, not a complete spatial model of a settlement or quest footprint.
DBC safe locations require graveyard links and faction checks before being treated as active graveyards.
Flight nodes include client records that may not be available as ordinary travel destinations.

## Height and confidence rules

With a reference Z, `auto` chooses the highest usable floor at or below `Z + 0.5` yards.
With XY alone, multiple distinct usable layers remain ambiguous. `--surface highest` and
`--surface terrain` are explicit policies, not recommendations that the selected layer is appropriate.
Collision ceilings are reported separately and excluded from floor selection.
The current collision-face slope screen is 50 degrees; it is not an actor-specific movement simulation.

Raw terrain, collision surfaces and simplified MMAP heights are reported separately.
They need not have identical Z: the navigation mesh approximates the physical geometry.
Water state is evaluated at the reference Z, or 0.5 yards above an unambiguous selected surface.
`collision_height` controls the submerged-actor threshold; it is not an object's placement offset.

WMO indoor/outdoor metadata is gated by transformed local bounds and DBC flags.
The native overlapping-group resolver is not executed, so ambiguous rooms remain uncertain.
No sample is declared automatically safe to modify. `safe_to_apply_automatically` is always false.

## Native runtime validation and diagnostics

The optional `modules/mod-world-inspector-runtime` adapter uses the existing world thread and
native terrain, liquid, dynamic collision, Detour and real-actor PathGenerator APIs. Its bounded
file queue adds no network listener. It never loads grids, creates maps, moves actors or writes
world database rows. See the module README for configuration and the exact protocol.

```powershell
& $inspector region --map 0 --center-x -6600 --center-y -3300 --width 400 --height 400 `
  --actor-height 1.5 --runtime-dir 'G:\Codex_Workspace\runtime-region-20261001\queue' `
  --visual 'G:\Codex_Workspace\Badlands\diagnostic.html'
```

With runtime validation requested, geometric plausibility and MMAP support are assessed separately.
Each candidate retains tri-state `geometrically_plausible`, `mmap_supported`, `runtime_reachable`,
`actor_reachable` and `blocked_by_dynamic_collision` measurements. Actor reachability requires a
loaded existing actor and compatible native/baked collision dimensions. Specify
`--runtime-actor-kind player --runtime-actor-guid <character-low-GUID>` or an existing creature
spawn GUID. Without a specified actor, the tool selects a recorded nearby creature and verifies
whether that actor actually exists in the loaded map. An unloaded actor remains unknown.

Native routes begin at the requested `--runtime-anchor X Y Z` or a recorded internal access anchor.
PathGenerator uses the selected live actor's profile and movement/filter state; this does not prove
access from that actor's current position. Shortcuts, incomplete paths, unavailable grids, fallback
flags, oversized corridors, changed actors and stale/mixed boot contexts remain unknown. Dynamic
blockage describes tested points and routes; alternate routes are untested. Finite collision rays
and sampled footprints do not certify continuous capsule clearance.

HTML diagnostics provide all fourteen requested layers, offline layer controls, equal world scale,
and feature-to-evidence lookup. Unknown runtime coverage is hatched. Coordinates are server X/Y,
not assumed compass bearings. Optional direct PNG previews include a hashed evidence sidecar.
Visuals are diagnostic representations of sampled measurements, never authoritative geometry.

Semantic interpretations combine measured landforms, recorded content and collision structures.
Each possible valley, ridge, plateau, pass, basin, road, settlement/camp, quest hub, wilderness or
encounter-space label retains confidence, bounds, supporting evidence and remaining unknowns.
Unsupported labels are omitted. Full-zone exploration and automatic world editing remain disabled.

## Persisted summaries and explicit evidence drill-down

Default local storage is `G:\WoW Stuff\Tools-master\World Inspector\local-store`; static samples
use the adjacent `local-cache`. Override with global `--store-dir`, region `--cache-dir`, or
`WORLD_INSPECTOR_STORE` / `WORLD_INSPECTOR_CACHE`. All outputs must remain outside DataDir.

```powershell
& $inspector saved --limit 3
& $inspector evidence --report report-<64-hex-digest>
& $inspector evidence --report report-<64-hex-digest> --id footprint-1
& $inspector --output-detail full region --map 0 --center-x -6600 --center-y -3300 --width 400 --height 400
```

JSONL accepts `{"op":"evidence","report_id":"report-...","evidence_id":"..."}` and
`{"op":"saved","limit":3}`. Drill-down seeks directly to the indexed record instead of rereading
the complete report. Candidate/cell/semantic IDs are scoped by report ID; source and runtime IDs
retain their measured provenance. Point/path sections receive stable content-derived section IDs.

Reusable sample and derived terrain models require exact normalized parameters, implementation
fingerprints, matching source inventories and file hashes. Occupancy derivations additionally
require exact freshly queried gameplay inputs; gameplay database queries still run every survey.
Runtime results are never reused as current validation. Historical summaries require neither a
new survey nor a runtime query and explicitly say that current validation is still required.

Before expanding the search, compare several exact Badlands rectangles in game. Observe low ground,
steep bands, structures, water, patrols and service clusters; walk each candidate's center, corners,
edges and interior using the recorded actor profile/phase. Save discrepancies and observations
against the report and evidence IDs. Native acceptance alone cannot set `in_game_compared=true`.

## Dependencies and maintenance

The supplied Windows launcher uses the bundled Codex Python runtime, which already includes NumPy.
PyMySQL 1.1.2 is installed only in the tool's `lib` directory. It is optional for geometry-only use.
On another machine, install [requirements.txt](requirements.txt) into that machine's chosen environment
and set `WORLD_INSPECTOR_PYTHON` to its Python 3.10+ executable.

Do not copy a worldserver configuration into a distributable package; it may contain credentials.
The installed code can be removed without changing server/client files or database records.

Run tests from `apps/world-inspector`:

```powershell
$python = 'C:\Users\Randall\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
& $python -m unittest discover -s tests -v
```

Tests cover extracted-format validation, independent analytical terrain/geometry transforms,
stacked floors/ceilings, holes/water, exact navigation support, missing-source uncertainty,
read-only transactions and sanitized credential failures. Real-file validation is recorded separately
in the installed tool's `reports` directory. Static checks do not replace in-game verification.

Repeat the full real-data probe set with `validate_readonly.py --output 'G:\Codex_Workspace\InspectorReports'`.
Output must be outside the server DataDir. The script writes report artifacts and performs no world writes.
