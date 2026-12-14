# Isolated WotLK dungeon registration and validation

Cindervein Foundry uses a global WMO map: `World/Maps/CinderveinFoundry/CinderveinFoundry.wdt` references
`World/wmo/Custom/CinderveinFoundry/CinderveinFoundry.wmo`. Its indoor geometry does not require ADT terrain.
Original archives, client DBCs, server data and the database are unchanged. All working artifacts live beneath
`G:\WoW Stuff\Tools-master\World Authoring\dungeon-lab`.

## Registration snapshot

The audit independently inspected all 33 MPQs beneath the selected client `Data` directory and its `enUS`
directory. It included older 65/126-field Map tables for ID/directory conflicts; only the exact WotLK
66-field Map layout is accepted for staging. Patch-I's Map and MapDifficulty bytes match the server copies
under `F:\Desktop\Dinklepack\Data\dbc`. Their hashes, archive inventory, explicit audit order and bounded
fresh database query are saved in the registration stage's `audit` directory. The audit order is not proof
of the running client's archive precedence. Loose overrides and other deployments remain outside scope.

Map ID **900**, directory **CinderveinFoundry** and normal difficulty record **940** were clear in these
sources. The database transaction was read only and rolled back; no credentials are retained. Existing
custom registrations 901 and 939 were preserved. Recheck these namespaces before any deployment.

The complete stage is `registration/cindervein-foundry-map-900-v1`. Its definitive receipt is
`registration-receipt-final.json`, ID `dungeon-registration-stage-1ebf84dfb2f2157f989a`.

- `client-payload/DBFilesClient/Map.dbc` and `MapDifficulty.dbc` contain the appended client registration.
- `server-payload/dbc/Map.dbc` and `MapDifficulty.dbc` contain the appended server registration.
- Every original row and string offset is preserved byte for byte; `rollback/client` and `rollback/server`
  retain the exact input DBCs. The new record uses the normal Deadmines layout, five players, a new directory
  and title, and no fabricated donor AreaTable or outdoor entrance/corpse association.
- The SQL source is
  `data/sql/updates/pending_db_world/rev_20261002080000_cindervein_foundry_registration_zz_custom.sql`.
  The delivery copy and its hash are recorded by `registration-sql-source-receipt.json`.
  It only inserts a missing `instance_template` row with an empty script and preserves every existing row.
  It has not been applied. An empty script does not implement encounters, spawns or persistent boss state.

The original receipt is immutable history; the final receipt distinguishes client/server contextual proof IDs
even when their bytes match. Its binder rechecks the staged and rollback bytes before saving metadata.

`patch-X.MPQ` is an unused single-letter delivery candidate following Patch-I's intended alphabetical priority.
Actual client/Noggit resolution must be tested on an isolated client profile. New WMO/WDT paths are unique,
but DBC replacement priority determines whether map900 is visible. A numeric patch9 is insufficient evidence
of priority over an existing lettered patch. No archive is written to the active client.

## Native format evidence

The stock `StormwindJail.wdt` was read from the explicit stock archive profile and independently validated by
the installed warcraft-rs executable. It has MVER18, 32-byte MPHD with global flag1, zero 64x64 MAIN,
one MWMO and one 64-byte MODF. Its global placement has zero position/rotation, scaleRaw0 and uniqueIDFFFFFFFF.
The measured file and its hash are saved under `audit/StormwindJail.wdt`.

The local core's `vmap4_extractor/wdtfile.cpp` extracts global MWMO/MODF entries as tile65/65.
`wmo.h::fixMapObjectPosition` handles the global zero-position origin, and `TileAssembler.cpp` adjusts
WORLDSPAWN bounds. This differs from ordinary ADT placement and must not be guessed from an editor screenshot.
The native export and spawn readbacks verify the actual generated map's root origin and doodad positions.

`GridTerrainLoader::LoadTerrain` loads VMAP/MMAP after attempting terrain, including a missing .map file.
`MapBuilder::getGridBounds` derives navigation tile bounds from a global WMO when no ADT tiles exist.
Therefore zero generated .map terrain files is expected for this map. The native mmap generator's preflight
still requires a nonempty maps directory; the isolated test uses one unchanged stock map0 file for that guard,
selects only map900, and records that dependency. It is not generated map900 terrain.

`MapMgr::PlayerCannotEnter` requires both an instance template and normal MapDifficulty data before the GM
bypass. The server also loads `map_dbc` and `mapdifficulty_dbc` database overrides, so a physical DBC-only
free-ID check is incomplete. These source files, schemas and installed tools have hashed audit receipts.

The native mmap header serializes maxPolys as signed -2147483648/raw0x80000000 for this checkout's fixed
31-bit polygon references. The adapter preserves both forms and verifies the 64-bit Detour interpretation;
it does not label that observed bit pattern corrupt or reinterpret arbitrary negative capacities.

## Geometry and navigation interpretation

The stock Goldmine1Room study supplies measured cave proportions and material/palette evidence. Its five WMO
groups span one principal 357-triangle floor island plus 33 smaller islands; they are not five rooms.
Four visibility portals do not establish movement links. New rooms/corridors must have measured floor seams,
headroom and wall clearance, correctly wound collision faces and a valid WMO collision BSP. Merely overlapping
or duplicating stock caves does not prove a traversable join. A derived global WMO keeps these joins and
collision in one inspectable native asset; a future ADT route adds outdoor terrain/liquid/grid requirements.

The isolated extractor/assembler test produced map900's native collision tree and WMO/M2 models. MMAP generation
produced a `900.mmap` header and four `.mmtile` files. Each validation revision has its own source hashes,
commands, logs and output receipts under its native-validation directory or the historical proof-01 directory.
The generated WMO can render a doodad that has no native bounding triangles; the collision readback records
that difference rather than inventing a collider.

`dungeon_navigation.assess_mmaps` reuses the World Inspector's strict mmap20/Detour7/64-bit reader. It indexes
actual tile headers and dry ground polygons, measures exact XY detail-triangle support at supplied reference Z,
and records compatible opposite external edge spans. Those spans are geometric seam candidates; the adapter
does not reconstruct native Detour links. Route/camera floor samples retain their source IDs and source document
hashes. Sample counts are not whole-floor navigation coverage, collision geometry or actor reachability proof.
The report and tile/source hashes are persistent drilldown artifacts; runtime queries must remain fresh.

The final revision03 assessment is `dungeon-offline-navigation-102e317fe7cfeec183c9`, persisted as
`revision-03/native-validation/offline-navigation-assessment.json`. Its concise companion is
`dungeon-offline-navigation-summary-0f13d11b95a4f83e7015` in `offline-navigation-summary.json` beside it.
The exact native pipeline is `native-pipeline-ab901ca6f545604da9f9`; all four tile hashes and the plan,
critique and pipeline hashes are recorded in both assessment artifacts.

All 223 requested route entries, representing 214 distinct source sample IDs, have MMAP support within
0.75 yards of their measured floor height. All five interior camera eye-floor samples are also supported.
Three camera target-floor entries at two positions, the ore-cart target at server XY (52, 29) and the forge
target at (99, 34), lack support at the supplied floor layer. These are target positions rather than route
or eye-position gaps; the assessment does not identify an obstructing collider. The combined deduplicated
set has 221 supported samples and two unsupported samples, with none unknown.

The four actual tiles contain 230 ground polygons, 12 serialized external edges and six height-compatible
geometric seam candidates. These measurements establish sampled MMAP support. Native cross-tile links,
runtime reachability, actor routes and live dynamic collision remain unknown. The top-down diagnostic camera
does not claim an actor floor position. Historical revision02 artifacts remain preserved separately.

## Remaining gates

1. Recheck registration conflicts and deployed client/server source hashes; preserve the rollback files.
2. Independently read back the final patch members and native WMO/WDT/DBC formats.
3. Generate and inspect VMAP/MMAP from that exact final payload; retain source, tool, config and output hashes.
4. Load an isolated matching client/Noggit profile and compare the native map against the fixed render views.
5. On a separately authorized test server, verify map entry, VMAP floor/collision, MMAP loading, cross-tile
   Detour/PathGenerator routes, and actor movement through all corridors and stairs.
6. Verify exits, death/corpse/graveyard behavior, area/zone naming, client culling and lighting. AreaTable,
   WMOAreaTable, minimap and an outdoor entrance are not authored by the registration helper.

The native server has not been built or restarted for this work. No active DBC replacement, SQL application,
MPQ deployment or live actor traversal is claimed. The repository SQL checker flags the deliberate guarded
INSERT without DELETE; preservation of existing rows takes precedence over its default DELETE-before-INSERT rule.

## Reusable staging helper

Run `stage_dungeon_registration.py --output-dir <fresh directory beneath dungeon-lab>` with the selected client,
server DBC and configuration paths. It audits first and refuses conflicting or unknown registration status,
changed input hashes and an occupied output directory. It saves concise terminal output and full indexed evidence.
The MySQL adapter removes its temporary defaults file after success, error or timeout and never returns raw
credential-bearing connector errors. The helper cannot deploy or apply anything.
