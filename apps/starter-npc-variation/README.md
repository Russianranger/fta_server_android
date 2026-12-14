# Starter NPC race and sex variation

All eight custom races are represented across the eight boost/adventure pairs. Each pair belongs to
the area's faction and uses opposite sexes. Tuskarr uses its supported male body. Tier 3 boost outfits,
Tier 1 adventure outfits, equipment, spawn positions, scripts and starting-zone access stay intact.

| Area | Boost NPC | Adventure guide |
| --- | --- | --- |
| Northshire | Mickey, Human male | Dawnguard Aelira, High Elf female |
| Coldridge | Mickie, Worgen female | Thane Brannoc, Dwarf male |
| Shadowglen | Nicki, Void Elf female | Elyndor, Night Elf male |
| Ammen Vale | Nikkai, Draenei female | Elder Toruun, Broken male |
| Valley of Trials | Mik'ki, Orc male | Seer Zarethi, Eredar female |
| Deathknell | Nikki, Goblin female | Darkcaller Maeron, Undead male |
| Camp Narache | Mikki, Tauren female | Huntmaster Kalu, Tuskarr male |
| Sunstrider Isle | Nicky, Dark Iron Dwarf male | Magister Valessa, Blood Elf female |

The pending migration updates only names and racial/sex appearance data on the existing sixteen entries.
It applies after the earlier starter boost and adventure migrations. No client archive or build is needed;
the installed clients already contain the custom-race assets and DressNPC support.

The complete loose package includes the earlier server payloads, their migrations and this forward update.
Copy `Server/` over the server root, apply its pending migrations in filename order, and restart worldserver.
The source copies are included separately for review. Do not install duplicate zone-selector Lua handlers.

`maintain.py prepare` captures external rollback rows and validates races against native DBCs.
`maintain.py verify` replays the real migration twice on temporary MySQL tables and checks unchanged
armor, equipment, scripts, flags and spawn rows. `publish` requires an empty, stopped server and guards
the captured deployment hashes; `installed` checks live rows, updater and the restarted server.

Evidence, original rows/files and the loose package are kept outside deployment roots at
`G:\WoW Stuff\Tools-master\Starter_NPC_Variation_20261011`. In-game outfit rendering remains a manual check.
