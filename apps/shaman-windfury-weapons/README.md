# Windfury: every melee weapon type

The installed enchant ranks accepted swords and polearms, but main-hand Windfury Attack (25504)
still excluded them. `Spell::CheckItems` enforces its equipment mask even for triggered spells,
so an enchanted sword could swing normally while both extra-attack casts failed.

The user requested every melee weapon type, with ranged attacks unchanged. This revision clears
`EquippedItemSubclass` on all eight enchant ranks (8232, 8235, 10486, 16362, 25505, 58801,
58803, 58804) and both triggered attacks (25504, 33750). The enchant ranks accept inventory
types weapon, two-hand, main-hand and off-hand (`EquippedItemInvTypes = 6430720`). The triggered
attacks retain their original hand-specific inventory requirements. Weapon item class remains
required, and the existing proc script still accepts only the enchanted hand's melee attacks.

Only eighteen fields across ten Spell.dbc rows change. All other bytes, including strings,
damage, proc chance, durations and visuals, remain exact. The native 20% proc chance and existing
three-second internal cooldown are unchanged. Windfury needs no database rows or SQL migrations.
Server code, WarcraftXL code, executables and weapon-proficiency grants remain unchanged.
No server rebuild is needed. The separate cleanup below removes earlier accidental SQL duplicates.

Preparation reads the current effective Patch-I.mpq in each maintained client and the Spell.dbc
in each server's Data/dbc folder. It refuses unexpected existing Windfury SQL overrides, checks
the original masks, and preserves each deployment's unrelated content. Publication requires
WoW, WarcraftXLHost and worldserver to be closed, and checks that no characters are online.
It replaces only DBFilesClient/Spell.dbc inside each MPQ and verifies unrelated compressed blocks.
No full MPQ backup is created. Findings and receipts live outside deployment folders.

Verification compiles a small standalone fixture using the actual production item eligibility
function, required-weapon branch and Windfury proc callback. It reproduces the original main-hand
sword failure and exercises all eight ranks, real database weapon examples, custom subclasses,
both hands, ranged exclusion, armor exclusion, missing/broken weapons and proc hand routing.
This fixture is not an in-game combat test. After deployment, restart WoW and test Windfury on a
one-hand sword, a two-hand sword/polearm, an ordinary axe/mace, and a dual-wielding Shaman.

Maintained clients: ChromieCraft_3.3.5a, From_The_Ashes_Client and From_The_Ashes_Client_Updates.
Maintained server/data/source folders: F:/Desktop/Dinklepack, G:/From_The_Ashes_Repack and
G:/From_The_Ashes_Repack_Updates. Runtime binaries remain unchanged.

Run `task.py` once to prepare, then `verify.py`. `deploy.py package` creates the share folder;
`deploy.py publish`, `deploy.py start`, `deploy.py validate`, and `deploy.py finish` publish,
restart and record verification after a graceful shutdown of the idle server.

## Cleanup of earlier redundant overrides

The user requested deletion of newly introduced duplicate overrides, while preserving required pre-existing
overrides and our latest modifications to those existing rows. Saved preimages establish that these rows
were absent before the Scourge Strike/Cobra Shot updates:

- `spell_dbc`: 19498, 19499, 19500, 55090, 55265, 55270, 55271, 601650.
- `spellrunecost_dbc`: 101, 791, 792, 793, 1145, 1174, 1176, 1177.

`cleanup.py` checks every maintained DBC against the live rows, runs the deletion twice on temporary
copies, then applies only those deletions with the server stopped. All unrelated database rows remain exact.
The forward migration is `rev_20261009235900_remove_redundant_spell_overrides_zz_custom.sql` in pending_db_world.
Historical migrations remain intact; a normal updater run applies this cleanup after their definitions.
Wraith Walk, Gravehook and other pre-existing overrides keep their current values.

Run `cleanup.py prepare`, commit the source, then `cleanup.py publish` before restarting the server.
Run `cleanup.py validate` after startup. The share folder includes both native DBC tables and the cleanup SQL.
`SQL_Override_Audit.json`, `Cleanup_Plan.json` and the deployment receipts retain the evidence.
The DBC/SQL ownership rule is recorded in AGENTS.md and .agents/docs/sql-guidelines.md.
