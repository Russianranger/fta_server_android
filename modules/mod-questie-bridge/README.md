# Questie server bridge

Questie keeps its existing map, tracker, tooltips and user settings. The server supplies the quest data that those
features consume. No SQL migration, spell override, DBC file replacement or WarcraftXL change is required.

## Data supplied

- Loaded quest templates: names, race/class/level requirements, objectives, source items, chains, reputation/skill
  requirements, quest givers and finishers. Availability comes from `Player::CanTakeQuest`, including the core's
  conditions, custom race masks and daily/weekly checks.
- Loaded creature and gameobject templates and permanent spawns. Creature kill-credit aliases point to the actual
  creatures that award credit. Coordinates are filtered by character phase and converted using loaded native map bounds.
- Item sources from creature, pickpocket, skinning, gameobject, item-container and reference loot, plus vendors and quest
  rewards. These are possible sources, not a promise of an available drop: loot conditions, chance, profession, event,
  difficulty and despawn state still govern gameplay.
- Loaded quest POIs provide locations for scripted/exploration objectives. A POI polygon is represented by its center.
- WorldMapArea identifiers and bounds register new outdoor maps in Questie's compatibility layer and HereBeDragons.

Available quests are requested for the character's current zone and the zone being viewed on the map. Active quest
records and their dependencies can come from anywhere. Other database records are requested when Questie accesses them.
The bridge does not download every quest and spawn at login. Questie's user-selected level and visibility filters remain.

## Deployment and normal content updates

Build the module with the supplied core changes to the read-only loot inspector and WorldMapArea accessor. The new
WorldMapArea struct retains the native client row ID; the DBC binary format on disk and its SQL override schema are unchanged.

`apps/questie-server-bridge/package.py` stages narrow integration edits against the maintained Questie installation.
The bridge Lua file is loaded at the end of `Questie-335.toc`, so `/reload` activates it in an already running client.
The optional standalone TOC in `client/Questie_ServerBridge` is for development; do not install a second copy on clients.
The Lua file refuses duplicate initialization.

After editing world data, use the usual server reload commands, then `.questiebridge reload` (or restart worldserver).
The bridge rebuilds its spawn, quest relation and item-source indexes from **loaded** server data. It never treats an
unloaded SQL edit as live content. `.reload config` also refreshes its index. Clients detect the new revision automatically.

- Server console / GM: `questiebridge status`, `questiebridge reload` (prepend `.` in chat).
- Client: `/qbridge` shows connection, revision, records and queue state; `/qbridge refresh` clears the session overlay
  and fetches the current server data again.
- `QuestieBridge.Enable = 0` in worldserver configuration disables the server endpoint; default is enabled.

The client cache is per login/UI session, with no cross-character SavedVariables database. Revisions, phase changes and
map changes invalidate it. Requested records refresh after two minutes; character quest/progression events refresh availability.
If no bridge responds at login, Questie continues using its bundled database, including the separate missing-reference crash fix.

## Boundaries

The bridge cannot create terrain, map art or other client assets. New maps still require matching client/server map data.
Missing terrain or absent map bounds do not become guessed coordinates. Dungeon floor transformations remain with Questie's
existing dungeon data; this version does not synthesize DungeonMap floors. Static spawn positions do not describe a moving
NPC's live position. Temporary summoned objects without permanent spawns or quest POIs have no invented map marker.

Arbitrary C++/Lua/SmartAI instructions cannot be inferred from quest templates alone. Supply normal `quest_poi`/
`quest_poi_points` data for a new scripted objective that needs a location. Existing Questie authored extra instructions
remain a fallback where no server POI is available. The portal for quest 12757 is such a case: object template 191155
exists, but the database has no permanent spawn. Missing reference data now safely produces an empty spawn list.

## Protocol and verification

`FTAQuest` self-whispers carry read-only protocol 1 requests. No query can execute SQL or mutate character/world data.
Other-player whispers in this namespace are swallowed by the server. The addon accepts only correlated self-whisper
responses for its session nonce. The server limits request queues and transmission; records and spawns are paged,
fragments have bounded count/bytes, retries expire, and stale generations are rejected. AceSerializer carries plain data,
never executable Lua. Questie redraws after asynchronous records arrive, outside combat and after initialization.

`apps/questie-server-bridge/test_bridge.py` compiles the actual native wire writer and runs it through the bundled
AceSerializer under Lua 5.1. It also executes the actual client bridge, map registration, and Questie's `GetQuest` adapter.
Coverage includes the reported missing portal, unknown quests, authoritative field removal, spawn pagination/removal,
phase/revision invalidation, forged senders, duplicate/out-of-order chunks, UTF-8, negative values and bounded queues.
`test_hotfix.py` separately reproduces the original `pairs(nil)` error and exercises its repair.

Gameplay checks after activation: reload Questie, run `/qbridge`, track 12757 and a custom quest, browse another zone,
accept/complete a quest, change phase, and reload one changed quest/spawn followed by `.questiebridge reload`.
Unit tests and startup checks do not substitute for these in-game checks.
