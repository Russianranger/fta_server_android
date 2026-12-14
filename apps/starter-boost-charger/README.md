# Starting-area boost NPCs and Charger footsteps

The Thalassian Charger's display (19085) now inherits its model's CreatureSoundData 1869,
just like the Alliance Charger (14584). Both already use model 1952 and the same M2.
The old display override, 2316, selected humanoid footstep family 7 instead of horse family 10.
Only CreatureDisplayInfo row 19085, SoundID, changes from 2316 to 0. All other DBC records,
strings, models, textures, sound files and alpha values remain byte-exact.

Each of the eight level-one starting areas gets a local boost NPC in a complete eight-piece
Tier 3 outfit through mod-dress-npc. Custom races share the host area's NPC. Nicki retains
entry 732714 and moves to Shadowglen; the five existing spawn GUIDs retain their locations
and use the corresponding new template. Three missing starting-area spawns are added.
The unrelated fake-player Nicki (832714) remains unchanged.

| Area | NPC | Race | Tier 3 |
| --- | --- | --- | --- |
| Northshire | Mickey | Human | Redemption |
| Coldridge Valley | Mickie | Worgen female | Dreadnaught |
| Shadowglen | Nicki | Void Elf female | Cryptstalker |
| Valley of Trials | Mik'ki | Orc | Earthshatter |
| Deathknell | Nikki | Goblin female | Plagueheart |
| Camp Narache | Mikki | Tauren female | Dreamwalker |
| Sunstrider Isle | Nicky | Dark Iron Dwarf male | Frostfire |
| Ammen Vale | Nikkai | Draenei | Faith |

The later `apps/starter-npc-variation` migration adds custom-race representation across both NPC groups
and gives every starting area an opposite-sex boost/adventure pair. The roster above reflects that update;
the original Charger and starter-spawn migration remains unchanged. Apply the later migration after it.
The refreshed loose release records its appearance update in `Appearance_Update_Verification.json`.

All entries use npc_boost60_outland. Boost options, per-character claims, class gear,
eligibility and leveling-challenge restrictions remain controlled by that existing module.
No C++ changes or rebuild are needed. No spell_dbc or other DBC SQL overrides are introduced.

Run maintain.py prepare to capture external rollback data and author the forward migration.
Review and add Staged.sql to the pending_db_world path named by the tool, then run
maintain.py verify, both repository codestyle linters, and commit the source before deployment.
With WoW, WarcraftXLHost and worldserver closed, run maintain.py publish. It takes shared
deployment locks, merges the one DBC member separately for each client, preserves every
unrelated compressed MPQ block, replays the SQL transaction and mirrors the sources and
runtime migration to all three server roots. Start the existing worldserver and run
maintain.py installed to verify its new startup, live data, updater hash and delivery copies.

External evidence and loose delivery:
G:/WoW Stuff/Tools-master/Starter_Boost_Charger_20261011

The Share folder contains Client/MPQ_Source/Patch-I/DBFilesClient/CreatureDisplayInfo.dbc
for merging into an existing Data/Patch-I.mpq, and Server/Data/dbc plus the pending world
SQL migration. Preserve the recipient's existing archive; do not replace it with a DBC file.
Use the included source tool to apply just the Charger SoundID field if their DBC has newer
unrelated edits. The server needs the already-present boost and DressNPC modules.

Rollback consists of the captured database rows and the individual pre-change DBC for each
destination. Restore only the affected rows/field after checking for later changes; never
replace a whole client MPQ or a newer DBC with an old snapshot.

The SQL safety linter flags the idempotent deletion of seven new creature_template entries.
All seven were absent at capture, and their exact replacement is intentional. Existing entry
732714 is preserved. Other repository-wide lint failures are in untouched existing files.

In-game verification still requires riding each Charger over the same terrain and opening
each NPC's gossip on a suitable character. Inspect all eight dressed appearances and the
three new spawn heights after a server restart. Package/static checks cannot prove audio,
client rendering or gossip interaction.
