# NPCBot routes for the Burning Crusade starting regions

These four world migrations add wandering NPCBot coverage on map 530:

| Zone | Nodes | Spawn points | Reserved IDs |
| --- | ---: | ---: | --- |
| Eversong Woods | 65 | 4 | 60000-60999 |
| Ghostlands | 74 | 5 | 61000-61999 |
| Azuremyst Isle | 57 | 5 | 62000-62999 |
| Bloodmyst Isle | 63 | 5 | 63000-63999 |

Source migrations are in `data/sql/updates/pending_db_world/`, with filenames
`rev_20260929172500_eversong_wander_routes_zz_custom.sql` through
`rev_20260929172503_bloodmyst_wander_routes_zz_custom.sql`.

## Data and route choices

The starting point was 155 nodes in the local
`acore_world_ashen_order_reference.creature_template_npcbot_wander_nodes` table.
The reference database was read only. The live destination table initially had
no nodes in these four zones.

The migration retains 154 reference destinations, adds 13 destinations from live
quest hubs, graveyards and grouped objectives, and inserts 92 path connectors.
Node positions were snapped to the current map 530 ground navigation mesh.
Quest targets include direct creature/GO objectives, kill-credit aliases, and
required-item sources through creature, gameobject and reference loot tables.
Profession shopping quests and unrelated copies of widely distributed mobs do
not create additional routes. Terrain maps and AreaTable.dbc identify zones;
most live creature rows have zero zoneId, so those fields were not trusted.

Every link is reciprocal and stays in its own zone. All link weights are zero,
matching the existing networks' equal-weight convention. Alliance flags cover
the draenei regions; Horde flags cover the blood elf regions. Spawn levels and
travel thresholds reflect nearby quest-target levels rather than permitting
level-2 bots across the entire Azuremyst network.

Short waits are used on path connectors, with longer pauses at destinations and
spawn hubs. Proximity is zero to keep the target at the checked position.

The following areas have independent land circuits with their own spawn points:
Ammen Vale, Silvermyst Isle, Isle of Tribulations, Shalandis Isle, Bloodcurse Isle,
and Wyrmscar Island. There are no artificial links over water or across zones.
This works with the existing assigned-zone wandering behavior; normal death or
recovery relocation can still choose another eligible point in the same zone.

Reference node 50093, inside Stillpine Hold, was omitted because the offline
check found no dry ground corridor to its neighbors. The hold's approach remains
covered. Repeated Springpaw Stalker populations beyond Silvermoon's separate
terrain component were not added; quest 8491 already has route coverage elsewhere.

## Validation

- 259 distinct IDs, 343 reciprocal links, valid faction flags and level ranges.
- Every link has a recorded ground-polygon corridor from the installed mmap v20
  / Detour v7 data; no swimming or off-mesh jump links are used.
- Linked endpoints respect the NPCBot loader's 50-800 yard spacing range.
- Every advertised spawn level reaches at least three nodes.
- All 357 objective POIs whose destination lies in these four zones are within
  350 yards of a route node or contain one. Two POIs lead to other zones.
  This is an area-coverage check, not proof of quest completion or line of sight.
- All four SQL files pass the repository's SQL lint checks when scoped to this
  change. No C++ files are changed.
- Applying all four files twice to a temporary MySQL table is idempotent and
  preserves all 5,112 pre-existing rows. Serialized SQL positions, links and
  metadata match the checked route plan.

SQL replaces only rows with this migration's `FTA EW`, `FTA GL`, `FTA AI` or
`FTA BI` name prefix inside its reserved ID block. An unrelated ID collision
causes an INSERT failure rather than deleting the unrelated row. Verify the
reserved blocks before importing into a different installation.

## Activation and remaining checks

Import into the world database and restart worldserver to load the node graph.
No C++ build or client update is needed. This adds eligible spawn destinations;
the global wandering-bot count and level distribution remain configuration driven.
With `NpcBot.WanderingBots.InactiveWithoutZonePlayers = 1`, visit a zone to observe
its bots.

Offline polygon connectivity is not the server's live PathGenerator, dynamic
collision, combat or corpse-recovery test. A restarted-server gameplay pass is
still required, especially at Falthrien Academy, the small island circuits,
Ammen Vale, Stillpine Hold's approach, and the Vector Coil/Amberweb route.

The creation evidence, route plan, polygon corridors, source snapshot, terrain
hashes, validators and deployment receipt are retained outside deployment roots
under `G:\Codex_Workspace\npcbot-starting-routes-20260929`.

## Deployment on 2026-09-29

Applied all four migrations to Dinklepack's live `acore_world` database in one
verified transaction: 5,112 original rows preserved, 259 added, 5,371 total.
The complete table was backed up before applying the transaction.

Loose SQL files are available in
`F:\Desktop\Dinklepack\Packages\NPCBot_Starting_Zone_Routes_20260929`.
Identical copies were installed under `Data\data\sql\updates\db_world` in
Dinklepack, `G:\From_The_Ashes_Repack`, and
`G:\From_The_Ashes_Repack_Updates`. All 16 delivered copies were hash verified.

The database backup, scoped rollback SQL and hash receipt are outside deployment
roots in `G:\Codex_Workspace\DeploymentArtifacts\NPCBot_Starting_Zone_Routes_20260929`.
Worldserver was not restarted. Startup and in-game movement checks remain pending.
