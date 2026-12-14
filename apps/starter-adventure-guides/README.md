# Starting-area adventure guides

Eight local guides provide the existing starting-zone and leveling-challenge window. They retain the
**Embark on your Adventure** subtitle, wear complete eight-piece Tier 1 outfits through DressNPC, and
keep the eight existing spawn GUIDs and coordinates. `roster.json` lists the names, races and sets.

The later `apps/starter-npc-variation` migration adds High Elf, Eredar, Tuskarr and Broken adventure guides,
with Worgen, Void Elf, Goblin and Dark Iron Dwarf boost partners elsewhere. Each area's two NPCs have
opposite sexes; Tuskarr uses its supported male body. The current roster reflects that later migration.
The refreshed loose release records its appearance update in `Appearance_Update_Verification.json`.

Starting-zone selection now works at every level. A current NPC conversation, proximity, the player's
faction and the existing busy-state checks still apply. Challenge enrollment and NPCBot rules remain
owned by the existing challenge manager.

Install `Server/` over the server root and import the included pending world migration, or let the
configured pending-SQL updater apply it. Replace the existing pair of `zone_selector` Lua files;
do not install duplicate handlers in another Lua directory. Restart worldserver to load the new
templates, DressNPC outfits and AIO UI together. The existing clients already include these Tier 1
appearances; AIO delivers the updated UI from the server. No client archive or executable update is needed.

`maintain.py prepare` records the current rows and deployment files outside deployment roots, validates
the native appearance IDs, and generates the pending migration. `maintain.py verify` replays that actual
migration twice on temporary MySQL tables. `verify_lua.py` exercises the real Lua 5.1 handlers at every
player level for both factions, plus denied requests. `maintain.py publish` requires an empty, stopped
worldserver and publishes only the reviewed files. `maintain.py installed` checks the restart and hashes.

Deployment evidence and the complete loose package live in
`G:\WoW Stuff\Tools-master\Starter_Adventure_Guides_20261011`. Rollback rows and original Lua files remain
under `Before/` there. Visual rendering and clicking through AIO still require an in-game check.
