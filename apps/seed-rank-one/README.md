# Seed of Corruption starts at level 20

Prepared release: requires a worldserver rebuild before installation. No live SQL or DBC files
are modified by the preparation tool. Keep the rebuilt server, both DBCs, and both SQL updates together.

Cast IDs now map to ranks 1-8: 601347, 601348, 601349, 601350, 601351, 27243, 47835, 47836.
Detonation IDs map to ranks 1-8: 601418, 601419, 601420, 601421, 601422, 27285, 47833, 47834.
Levels remain 20, 30, 40, 50, 60, 70, 75, 80. Damage, costs, and later prerequisites remain unchanged.
Retired cast IDs 601345/601346 and detonation IDs 601416/601417 are removed from Spell.dbc;
the two retired cast entries are also removed from SkillLineAbility.dbc.

The NPCBot cast and detonation constants use the new first ranks. Existing InitSpellMap level
checks exclude Seed below 20 and select higher ranks at their existing levels. The proc handler's
damage base ID is updated alongside spell_ranks, spell_script_names, spell_proc, and spell_bonus_data.
The live audit found no Seed spell_scripts or spell_dbc rows to migrate, and no retired-ID references
in the other scanned world spell, trainer, creation, item, quest, condition, or SmartAI tables.

## Install after rebuilding

1. Stop worldserver, Wow.exe, and WarcraftXLHost.exe. Back up the databases, worldserver.exe,
   server Spell.dbc and SkillLineAbility.dbc, and client Data/Patch-I.mpq.
2. Install worldserver.exe built from the accompanying source changes.
3. Install server/DBFilesClient/Spell.dbc and SkillLineAbility.dbc into F:/Desktop/Dinklepack/Data/dbc/.
4. Merge client/DBFilesClient/Spell.dbc and SkillLineAbility.dbc into the client's current
   Data/Patch-I.mpq under DBFilesClient/. Preserve all other archive members. A verified merged
   Patch-I.mpq is staged beside this package; use it only if the live archive still matches
   archive_before_sha256 in manifest.json. Do not replace a subsequently updated archive.
5. Apply rev_1790630000_seed_level_20_rank_one_zz_custom.sql to the world database, after the
   older lower_class_spell_ranks update. Apply rev_1790630001_seed_retired_ranks_cleanup_zz_custom.sql
   to the characters database. Both are repeatable. The character update removes retired spells,
   spell action buttons, auras, and cooldowns; it preserves item/macro buttons and all retained ranks.
6. Restart server and client. Verify startup has no Seed rank/script errors. Check a level-19
   warlock cannot train Seed; at 20, rank 1 (601347) costs 2000 copper without a prior rank.
   Test damage-threshold and target-death detonations, and NPCBots at levels 19, 20, 30, and 80.
   Confirm an existing character retains rank 3+ IDs with their new rank labels.

Rollback requires restoring the backed-up executable, DBCs/archive, and affected database data
as a coordinated set while worldserver is stopped. SQL cleanup does not teach a replacement spell.

Run preparation from the repository with:
`py -3.13 apps/seed-rank-one/prepare.py <new-output-directory>`.
Preparation checks both SQL updates twice against temporary copies, including populated character
fixtures, verifies unrelated rows, and hashes every unrelated staged MPQ member.
