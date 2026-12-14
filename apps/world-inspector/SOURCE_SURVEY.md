# Physical world sources and staged capability plan

Inspected on 2026-10-01. The initial system reads existing extracted server data
and world content. It has no world-editing command. File availability, format
support, spatial evidence, and runtime validation are separate facts.

## Which source answers which question

| Source | Physical evidence | Principal limit |
| --- | --- | --- |
| MAP | Terrain height/holes, area cells, liquid | No bridge, building or cave geometry |
| Static VMAP | Model collision, WMO groups/liquid/flags | No loaded dynamic or phased object state |
| MMAP | Navigable polygons, detail height, links | Support does not prove actor reachability |
| Runtime APIs | Combined geometry, phase and movement | Need loaded map/instance/actor context |
| WDT/WDL | Tile layout/global WMO; distant terrain | Layout/coarse geography, not exact floors |
| ADT | Terrain, textures, water, M2/WMO placements | Raw parsing unnecessary for MAP queries |
| WMO | Groups, portals, collision, liquid, doodads | Model needs world transform/doodad set |
| M2/SKIN | Mesh, animation, materials, bounds | Model needs display/scale/placement |
| DBC | Geography/liquid/display/taxi metadata | Metadata is not a composed 3D scene |
| World DB | Spawns, templates, patrols, quest context | Stored content is not current runtime state |
| Scripts/runtime | Events, summons, encounter footprints | Static indexing cannot prove all behavior |

MAP terrain is a height field. Its area cells alone do not resolve WMO interiors,
and a missing tile means unknown, not flat ground or dry land. VMAP collision can
differ from visible geometry; decorative/noncolliding objects may be absent.
Runtime doors, temporary GameObjects, phases and moving transports require dynamic
state. A collision hit is not automatically a usable walking surface.

MMAP geometry is simplified and can be stale. Creature filters, swimming and actor
size affect navigation; a navmesh wall is not necessarily a physical wall. WDT
can identify WMO-only maps; WDL is useful for coarse scouting, not placement.
ADT textures can suggest roads but do not establish gameplay road semantics.
WMO bounds do not establish usable interior space. Animation can change M2 visible
extent, and visual mesh differs from server collision.

Relevant DBC include `Map`, `AreaTable`, `WMOAreaTable`, `LiquidType`, `WorldSafeLocs`,
`TaxiNodes`, `TaxiPath`, `TaxiPathNode`, `AreaTrigger` and display/model tables.
Verify custom layouts against active server/client files. World DB inspection
must include phase/spawn masks, spawn groups, waypoints, vendors, trainers, quest
associations/objectives, graveyard links and teleport/entrance data. Random movement,
events, scripts and patrols can occupy apparently empty ground. SQL success is not
placement validation; unknown script influence must remain visible in reasoning.

The data roles and extraction pipeline match
[AzerothCore's FAQ](https://www.azerothcore.org/wiki/faq) and
[official extraction instructions](https://www.azerothcore.org/wiki/macos-server-setup).
The latter documents the sequence `map_extractor`, `vmap4_extractor`,
`vmap4_assembler`, and `mmaps_generator`, with `DataDir` selecting the result.
These tools prepare data; they are not point-query services.

The checked-out source is the format authority for this custom deployment:

- `src/server/game/Maps/Map.h` and `Map.cpp`: terrain/collision height, area/zone and liquid composition.
- `src/server/game/Grids/GridTerrainData.*` and `GridTerrainLoader.*`: extracted MAP terrain and loading.
- `src/common/Collision/Management/VMapMgr2.h` / `.cpp`: static VMAP query implementation.
- `src/common/Collision/Maps/MapTree.*`, `TileAssembler.*`, and `Models/WorldModel.*`: collision storage/transforms.
- `src/common/Collision/Maps/MapDefines.h`: MMAP wrapper v20, 56-byte header and navigation flags.
- `deps/recastnavigation/Detour/Include/DetourNavMesh.h`: Detour v7, six polygon vertices and 64-bit references.
- `src/common/Collision/Management/MMapMgr.cpp`: loading of `.mmap` parameters and `.mmtile` payloads.
- `src/server/game/Movement/MovementGenerators/PathGenerator.*`: actor movement and path result interpretation.
- `src/server/scripts/Commands/cs_mmaps.cpp`: existing in-game navigation debugging commands.

## Reuse decisions and installed tools

**Use extracted geometry first.** Runtime APIs already have the right concepts
for layered collision, liquids, area and pathfinding. The initial offline reader
is deliberately limited to this checkout's extracted formats and reports
unsupported/missing data as unknown. It avoids writing a new ADT/WMO/M2 extractor.
The next accuracy step is comparison against a read-only native query bridge
using the same checked-out collision and Detour code.

**warcraft-rs is installed and useful for asset inspection.**
`G:\WoW Stuff\Tools-master\warcraft-rs\bin\warcraft-rs.exe` reports version 0.7.0.
The full feature build exposes MPQ, DBC/DBD, ADT, WDT, WDL, WMO, M2 and BLP commands.
`adt extract` can export heightmaps, texture information and model placements;
`wmo export` advertises OBJ/glTF/JSON. It is a parser/asset CLI, not an existing
AzerothCore MAP/VMAP/MMAP point or actor-path query service. Its own
`QuickStart.txt` and `Verification.txt` record successful ADT/WMO/WDT/WDL reads,
but HumanMale and Rabbit M2 reads failed with `failed to fill whole buffer`.
Those are recorded installation tests, not newly repeated model tests.
Its `mpq create` path-loss limit also prevents using it as a general patch builder.
Reuse ADT/WMO metadata before selecting conversion or M2 rendering support.
[Official ADT CLI documentation](https://warcraft-rs.readthedocs.io/en/latest/guides/adt-cli-usage.html)
and [terrain rendering guide][adt-rendering]
describe the relevant terrain, textures, water and placements. The rendering guide
requires an external graphics framework; it is not a ready-made map viewer.

**Noggit Red is the strongest installed full-world visual candidate.**
The executable is `G:\WoW Stuff\Tools-master\Noggit-Red\app\noggit.exe`;
installation notes identify version 3.1446+ [40bc7ed9] and the project
`G:\Ashes_Noggit`. Those notes report startup success but a map session with
`GL_INVALID_OPERATION`, so correct map rendering has not been established.
The included `app\scripts\global.d.ts` and `scripts\docs` describe Lua brush
selection of terrain vertices, textures, chunks and M2/WMO models. Their vectors
use **Y as height**, unlike server XYZ; explicit coordinate conversion is mandatory.
The scripting interface is brush/UI-oriented, not a verified headless camera/query API.
[Noggit Red's project](https://gitlab.com/prophecy-rp/noggit-red) states 3.3.5 support;
[Noggit3's official README](https://github.com/wowdev/noggit3) documents Lua scripting.
Later: establish a working read-only project and repeatable camera/screenshot path,
then overlay server content using exact display/placement mappings. Do not assume
the installed build supports creature/GameObject database rendering merely because
a separate fork advertises it.

**Installed Map Tools provide extraction and conversion, not spatial answers.**
`Map Tools\Custom Map Extractor\extractor.bat` is menu orchestration for the core's
extractors. It also deletes the intermediate `Buildings` folder; do not launch it
for inspection. `ADTFIledataConvert` converts filename/FileDataID representations
for cross-expansion assets. `Map-Asset-Exporter\export_map_assets.py` recursively
resolves native Cataclysm asset dependencies with the installed StormLib wrapper,
and preserves a manifest. Reuse its asset dependency concepts for visual exports;
its build/patch assumptions are not a generic WotLK archive-precedence policy.

**WoW Model Viewer is an asset viewer.** Two legacy installations exist:
`G:\WoW Stuff\Tools-master\WoW Model Viewer LK` and
`G:\WoW Stuff\Tools-master\WOW MODEL VIEWER BEST`.
Their bundled changelogs mention M2/WMO visualization/export, WMO doodads and ADT
browsing/preparation. That does not prove a complete placed terrain scene, automated
camera API or server collision fidelity. Reuse for individual model inspection;
prove legacy 3.3.5 compatibility per binary before automation. Do not substitute the
[current upstream releases](https://github.com/wowmodelviewer/wowmodelviewer/releases)
for verification of these older installed executables.

**Installed Blender/WoW Blender Studio can render composed scenes later.**
`G:\WoW Stuff\Tools-master\blender-3.4.1-windows-x64\blender.exe` includes
`io_scene_wmo\pywowlib` M2/SKIN, WMO and ADT chunk readers and a StormLib binding.
The local upgrade record reports Rabbit M2/SKIN and GoldshireInn WMO round trips,
but also skipped WMO antiportal groups and unverified in-game fidelity. Use this
for controlled scene composition and camera renders after geometry validation.
[pywowlib's official support matrix](https://github.com/wowdev/pywowlib) explicitly
warns that its WotLK ADT support was not tested and may be broken; it is a practical
M2/WMO alternative, not an automatically trusted terrain backend.

**Existing route analysis is reusable evidence, not a general navigation engine.**
`G:\Codex_Workspace\npcbot-route-diversity-20261001\navmesh.py` and the earlier
`npcbot-starting-routes-20260929` contain mmap v20/Detour v7 offline triangle,
neighbor and corridor analysis. They restrict maps/zones, dry ground, component
size and absolute heights for their route task. Those filters are inappropriate
for a world inspector and were not copied into this milestone. The generic reader
preserves liquid polygons and negative elevations, queries exact XY detail
surfaces, and leaves stacked-floor selection explicit.

**Recast/Detour already supplies the long-term path primitives.**
The vendored Detour source is installed in this checkout. Its public query APIs
include nearest polygon, polygon-height query, polygon corridor search, wall
distance, local neighborhood and constrained movement.
[Official `dtNavMeshQuery` documentation](https://recastnav.com/classdtNavMeshQuery.html)
distinguishes the navigation raycast as a walkability query. Use VMAP/dynamic
collision for geometric obstruction and Detour for navigable corridors. Native
queries should inspect status bits, endpoint displacement, incomplete corridors
and actor filters; a successful API call alone does not prove a complete route.

## Format references and verification boundary

The community's [ADT v18 reference](https://wowdev.wiki/ADT/v18),
[WMO reference](https://wowdev.wiki/WMO) and [M2 reference](https://wowdev.wiki/M2)
remain useful lookup targets. Live fetches returned HTTP 403 during this survey,
so no fresh factual claim depends on unseen page contents. The installed source,
core extractors, and accessible primary library documentation provided the
verified format evidence instead. [wow-adt's MCRF documentation][mcrf]
documents pre-Cataclysm per-chunk references to doodad and WMO placements.

The MMAP reader supports only the checked-out little-endian **mmap20, Detour7,
64-bit polygon-reference, six-vertex polygon** layout. It verifies sizes, counts,
indices, finite geometry and detail triangles. Other revisions or layouts return
unknown. Local `walkable=true` means a dry ground navigation detail triangle
contains the exact XY at the chosen reference height. It is not runtime proof.
Multiple stacked levels require Z; equidistant levels remain ambiguous.

The initial `path` operation provides only a bounded **same-tile internal ground
polygon corridor**. It checks serialized internal neighbor references and shared
geometry. Cross-tile seams and off-mesh connections return unknown pending native
Detour integration. Failure to find an internal corridor does not establish
global unreachability. No code in this milestone applies world changes.

## Stages and acceptance gates

1. **Coordinate inspection:** map/zone/area, MAP terrain/liquid, VMAP surfaces and
   structure evidence, MMAP support, nearby world content, source versions/hashes
   and explicit unknowns. Exercise normal ground, bridges, WMO interiors, caves,
   negative elevation, water, stacked floors, tile edges and WMO-only maps.
   Compare reference results with runtime queries and a freshly started client.
2. **Reliable placement surface selection:** carry intended layer, actor/object
   footprint, reference Z, normal/slope and headroom. Resolve ambiguity explicitly;
   never turn a roof or first ray hit into an automatic usable floor. Confirm
   static/dynamic collision and exact liquid state at that layer.
3. **Region analysis and constrained search:** sample continuous geometry in
   bounded regions, compute slope/roughness, clearance and 20/30-meter footprints
   with explicit conversion to server yards,
   test connectivity to explicit access anchors, and rank traceable candidates.
   Identify roads, mountains, caves and settlements as evidence-backed inferred
   features, with confidence and provenance, not invented labels.
4. **Gameplay occupancy:** index patrol envelopes, spawn groups, movement/quest
   objectives, resource nodes, vendors/trainers, graveyards, taxi paths, transports,
   instance entrances, event spawns, scripts and phase/mask context. A low spawn
   count alone is insufficient to call a location unused.
5. **Navigation awareness:** reuse native Detour and `PathGenerator` semantics for
   walk/swim/actor filters, complete corridor checks, seam handling and headroom.
   Distinguish player nonflight access from NPC pathability; record runtime gates.
6. **Controlled editing and validation:** keep inspect, plan, proposal and apply
   distinct. Batch identity, expected-row preconditions, reversible SQL/receipts,
   template/display checks and bounded scope precede edits. Reinspect after apply
   for floating, burial, overlap, water, slope, quest interference and pathability.
7. **Visual inspection:** validate Noggit or a Blender scene pipeline using active
   client asset precedence, correct transforms and all model dependencies. Add
   overhead/directional camera tools and database content overlays. Rendered
   appearance corroborates physical evidence; it cannot replace collision checks.
8. **Exploration and world intelligence:** cache regional evidence with invalidation
   keyed to extracted-data/database/client changes. Systematic coverage, access
   anchors, candidate explanations and geography/gameplay labels support repeatable
   camp, cave, arena, treasure, ambush and settlement searches. Modification remains
   separate from exploration.

No native core configuration/build, extractor run, client archive edit, or world
database mutation was required for this survey and offline navigation reader.

[adt-rendering]: https://github.com/wowemulation-dev/warcraft-rs/blob/main/docs/src/guides/adt-rendering.md
[mcrf]: https://docs.rs/wow-adt/latest/wow_adt/chunks/mcnk/mcrf/struct.McrfChunk.html
