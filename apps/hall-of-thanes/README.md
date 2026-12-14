# Hall of Thanes dungeon framework

Normal five-player instance, recommended level 13, minimum level 10, map **903**, directory `FtaHallOfThanes`.
The Old Ironforge entrances are on map 0 at `-4822.64, -932.07, 399.04` and
`-4772.54, -965.09, 399.04`. Both share the same instance landing.
Its destination is `-100, 0, 11.045`, facing into the Hall. The exit returns players five yards
back along the verified walkway to avoid immediately entering again.

## Placeable objects

| Entry | Object | Spawn command |
| --- | --- | --- |
| 903000 | Hall of Thanes Portal | `.gobject add 903000` |
| 903010 | Hall of Thanes Brazier | `.gobject add 903010` |
| 903011 | Hall of Thanes Portcullis | `.gobject add 903011` |
| 903012 | Hall of Thanes Iron Door | `.gobject add 903012` |

The two doors use native displays 401 and 2752. Each has its own template size, no key requirement
or selection restrictions, and closes 30 seconds after opening. Door Data2 is milliseconds in this core.
They are supplied for placement with the WXL object editor; no doorway positions or encounter locks
are guessed. Template size changes affect all placements of that entry. New templates load at startup;
the narrow gate migration requires a data restart, without a core rebuild or client archive edit.

The framework contains six native ADTs, the converted 20-group WMO and its dependencies,
MAP/VMAP/MMAP data, normal difficulty with a five-player cap, area/WMO registration, two
entrance triggers plus an exit trigger and portal decorations, level-10 access, dungeon-finder entry/landing,
a corpse-return graveyard, and a dungeon-map overview. The specific LFG entry uses group 0
so it does not join the Classic random pool while encounter content is empty. Its suggested
queue range is 10-18; manual entry has a minimum of 10 and no upper-level restriction.

The core `instance_hall_of_thanes` script supplies an empty instance attachment point.
It has no encounter or completion state yet. A private Hall loading screen uses the existing
From the Ashes World of Warcraft logo, with both normal and widescreen assets.
The stock NPCBot instance-cap and movement rules apply; no combat rotations are changed.
Easy Respawn receives an explicit map-903 landing override in each maintained configuration,
using the safe interior entrance and retaining the configured resurrection health percentage.

## Authoring and evidence

Run with the bundled Python runtime, NumPy and Pillow. Assets are read from the user's
`D:\wowexport` selection. Missing WMO groups are recovered from wow.export's local cache
only after SHA-1/MD5 checks and an exact match of the exported root model.
The installed Retroport Workbench supplies the native asset converters.
Converted model names and paths are private to this dungeon, including server VMAP model names.

The scripts run in order: `recover_export.py`, `convert_assets.py`, `terrain.py`,
`registration.py`, `map_art.py`, `native_pipeline.py`, `validate.py`, then `publish.py`.
Native fixtures and deployment receipts live outside deployments under
`G:\Codex_Workspace\DeploymentArtifacts\Hall_Of_Thanes_20261019`.
Same-volume archive candidates and rollback preimages live under
`G:\Codex_AtomicDeployment\HallOfThanes_20261019`.

Registration updates eleven DBC tables per maintained profile, preserving unrelated rows and strings.
`AreaTrigger.dbc` must be physically ordered by map ID: native `AreaTriggersInitialize`
(`0x006D2F70`) stops scanning at the first higher map. `registration.encode` performs a stable
map sort for this table, retaining every record's bytes and existing order within each map.
Appending a map-0 trigger after the later maps makes it invisible to normal client movement.
Initial DBC registrations are merged into `Patch-I.mpq`; geometry is merged into the existing
`patch-X.MPQ`, retaining Cindervein and every unrelated member. Final presentation overrides use
`patch-ZC.mpq`, as described below. A transactional SQL validation
applies and reapplies the pending migration, then rolls back without changing the live world.
`game_graveyard` must also be populated because this core loads server graveyards from that
table instead of the client WorldSafeLocs DBC.
The core likewise loads trigger geometry from `areatrigger`; client AreaTrigger.dbc entries
alone do not enable the server teleports. The forward entrance migration supplies both entrances
and uses a private portal template with the verified native blue portal display 672.

The export's liquid 1290 is mapped to the existing native Water record 1. Its tile flags identify
water; retaining 1290 crashes build 12340 in `SI2::HandleWaterSounds` at `0x004D2494` because
that client does not null-check the missing LiquidType record. No client executable patch is needed.
The modern MOBA batches store material IDs in bounding-box word 5 with flag 0x2;
the native converter restores those IDs into Wrath's material byte before using native bounds.
This preserves the original stone, carpet, trim and crystal assignments across 249 batches.

Native extraction proves binary/collision/navigation construction. Restarted-client rendering,
portal use, five-player access, corpse recovery and live NPCBot traversal require runtime checks.
Two corner ADTs cover empty/chasm space and correctly produce no walkable MMAP tile.

Deployment targets are ChromieCraft, both From the Ashes client folders, the active isolated
Waystone NativeVulkan client's data, Dinklepack, and both From the Ashes repack folders.
Source mirrors and installation-relative SQL updates
are included. Full original archives and changed-file preimages are retained externally.
Rebuilds require explicit authorization under the repository's AGENTS.md.
MCR registers map 903 as `HallOfThanes`, with fifteen neutral HP/damage/spell rates.
Existing positive creature overrides retain priority and NPCBot/helper exclusions remain intact.
`QuestieBridge.Enable = 1` makes the already-enabled server bridge setting explicit.
`HallOfThanes.VoidDeath.Enable = 1` and `HallOfThanes.VoidDeath.Z = -80.0` add a death
plane below the playable floors. Each new instance reads these settings; GM mode and ghosts
are exempt. Releasing after death uses Easy Respawn's safe entrance return.
The final portal-placement migration preserves the user's in-game positions and quaternions;
the area-trigger geometry and shared interior destination retain their registered coordinates.

`lighting.py` retains the export's dark global ambient, restores 157 native local lights at
the authored positions/colors, and bakes a modest matching contribution into native vertex colors.
Native point falloff approximates modern spot/deferred lights. The dungeon-private lantern
emitter is contained inside its cage. No shared lantern or global client lighting is changed.
`materials_delivery.py stage --lighting` and `install --lighting` publish only this pass's
members with unrelated archive blocks verified. Its `server-flags --lighting` action synchronizes
the seventeen native VMAP light-presence flag bytes; collision and navigation are identical.

For the already-installed first revision, `repair_delivery.py` performs per-profile additive
corrections with unrelated MPQ blocks verified. Its `servers` action installs the forward SQL
and regenerated native data and gracefully restarts the idle server. `runtime_check.py` uses
disposable native sessions to exercise both entrances, exit, access level, Easy Respawn,
navigation, and the five-player cap. It does not claim rendered-client verification.
After the live checks and source synchronization, `verify_installed.py` reads back all four
client payloads, all three server payloads/configs/source copies, applied SQL hashes and the
coordinated build receipts. Its result is separate from the user's rendered-client feedback.
`trigger_order_delivery.py` repairs an already-installed table in four clients and three
server data roots. It proves that the native client scan selects each doorway trigger at the
registered coordinates, verifies unrelated archive blocks, and preserves complete preimages.
The original packet tests sent the trigger request directly and did not cover its client discovery.

## Minimap, floor map and loading artwork

`minimap.py` samples the measured WMO overview into native indoor quads for all twenty groups,
the complete-WMO fallback and six outdoor tiles. Its 81 aliases match the client's
`CMapObj::GetMinimapQuads` grid and WMO group indices. These tiles are independent of the full map.
`map_delivery.py` retains the entire effective global minimap index and appends the private aliases
to `Textures/Minimap/md5translate.trs` in existing `patch-ZC.mpq`. The index must load after
`patch-ZB.mpq`, which supplies other custom dungeons' mappings. Writing it only to patch-X loses
that archive-precedence contest. No other mappings or glyph members are replaced.

DungeonMap 9030 registers floor 1; DungeonMapChunk 61200-61219 binds each WMO group to that floor.
The latter table must be physically grouped by map and WMO group, with ascending minimum Z,
matching native `GetDungeonMapFromChunk` (0x005439E0). Floor textures use
`HallOfThanes1_1.blp` through `HallOfThanes1_12.blp`; the twelve base textures remain available
for the exterior/floor-zero fallback. WorldMapArea and DungeonMap share calibrated bounds.

`art/HallOfThanesMap.png` is the parchment supplied by the user. Its stylized geography is
approximately fitted to the measured entrance, main hall, tombs, ingress and reliquary; position
markers cannot follow every artistic distortion exactly. `map_art.py` packages it without
removing the supplied credits. The measured export still supplies the LFG icon and circular minimap.
LoadingScreens 9030 points to `FtaHallOfThanes.blp`, with `HasWideScreen=1` selecting the `Wide`
sibling. The widescreen crop preserves the logo at the top. No executable patch is required.

`render_delivery.py` publishes the final seven presentation/level tables and 108 textures in
existing `patch-ZC.mpq`. The texture encoder writes native DXT5: color encoding 2, alpha depth 8,
preferred format 7, complete mip levels and correct block sizes. The original raw-pixel writer
incorrectly set preferred format 0, which the native asynchronous texture loader treats as DXT1;
that produced noise despite a generic image decoder displaying the source correctly. Native
header checks and installed-asset resolution are now part of validation. The map bounds have an
exact 3:2 ratio so native `GetMapInfo` returns a texture height of 668. This correction only changes
client presentation and the two matching server map-bound tables; it needs no additional restart.

The original loading illustration and branded variant were made through the built-in imagegen
tool; their prompts are retained in `art/`. The supporting logo was extracted from the maintained
client's existing `Interface/Glues/common/glues-wow-wotlklogo.blp` and retained as a PNG source.
`art/Provenance.json` records inputs and hashes. No audio playlist or operable door is installed
by this presentation pass. Associated door-model and audio findings are recorded in the external reports.

For an installed dungeon, run `map_art.py`, `minimap.py`, then `map_delivery.py prepare`.
Its `clients` action publishes one profile at a time with complete external backups and verified
unrelated compressed blocks. Its `servers` action synchronizes seven DBCs, including the area
and LFG levels. No DBC override rows or worldserver rebuild are needed. Finish with source
mirror synchronization and `verify_installed.py`. `level_delivery.py` validates the narrow forward
access migration in a rolled-back transaction, then restarts the idle server to load the changed
LFG/area levels. The recommended level is 13 and the manual entry minimum is 10.
Rendering and marker movement still require
a fully restarted game client.
