# Warlock progression and Seed correction

Prepared release; not installed. Requires a worldserver rebuild. Includes the earlier Seed update.

| First ability | Level | First spell ID |
| --- | ---: | ---: |
| Corruption | 4 | 172 |
| Curse of Weakness | 6 | 702 |
| Seed of Corruption | 20 | 601347 |
| Incinerate | 30 | 601342 |
| Shadowflame | 40 | 601356 |

Every first-rank/unranked ability in the full Warlock trainer catalog remains available by 60.
Later ranks continue beyond 60. Corruption's ranks and coefficients are unchanged. Curse of Weakness
keeps its original rank chain and cost; only rank one's DBC and trainer level move from 4 to 6.

Incinerate retires 601339-601341 and uses seven ranks starting with the former level-30 rank.
Shadowflame retires 601352-601355, plus DOT helpers 601423-601426. Its six ranks start at 40;
601427 is now DOT rank one. Seed retires 601345/601346 and helpers 601416/601417; its cast and
explosion chains both have eight ranks, starting with 601347 and 601418 at level 20.
All retained damage values, levels, costs, and later-rank prerequisites are preserved.

SQL rebuilds the three affected spell families' rank chains, moves whole-chain script bindings,
moves Seed's proc entry, and preserves the existing spell-power coefficients on the new roots:
Incinerate 0.714 direct; Shadowflame 0.1064 direct and 0.0667 periodic; Seed 0.25 periodic and
0.2129 explosion. The verifier checks every retained rank's effective coefficient using the core's
explicit-row-then-first-rank fallback. No coefficient is invented or globally rescaled.
The NPCBot roots and Shadowflame/Seed script helper roots match these chains.
Glyph of Shadowflame's linked slow-removal spells are retained for all six DOT ranks, with retired links removed.

Both Spell.dbc and SkillLineAbility.dbc are included for server and client. Spell rank labels
are renumbered, obsolete spell/skill rows are removed, and surviving tooltip references are checked.
Only the two DBC members change in the staged Patch-I.mpq; unrelated members are hash-verified.

## Installation after rebuilding

1. Stop worldserver, Wow.exe, and WarcraftXLHost.exe. Back up the databases, executable,
   F:/Desktop/Dinklepack/Data/dbc/Spell.dbc and SkillLineAbility.dbc, and client Data/Patch-I.mpq.
2. Install worldserver.exe rebuilt from this checkout including the Seed and Warlock changes.
3. Copy server/DBFilesClient/*.dbc into F:/Desktop/Dinklepack/Data/dbc/.
4. Merge client/DBFilesClient/*.dbc into the client's current Data/Patch-I.mpq at DBFilesClient/.
   Alternatively use the verified full Patch-I.mpq beside the ZIP only if the current archive
   still matches archive_before_sha256 in manifest.json. Preserve any intervening client edits.
5. Apply the world SQL files to acore_world in this order:
   rev_1790630000_seed_level_20_rank_one_zz_custom.sql, then rev_1790631000_warlock_progression_zz_custom.sql.
   They must follow the older lower_class_spell_ranks migration.
6. Apply the character SQL files to acore_characters in this order:
   rev_1790630001_seed_retired_ranks_cleanup_zz_custom.sql, then rev_1790631001_warlock_retired_ranks_zz_custom.sql.
   These remove retired learned spells, spell action buttons, auras, and cooldowns. They preserve
   macros/items and all retained rank IDs. They do not automatically teach replacement spells.
7. Restart server and client. Check startup for missing spell/rank/script errors. Test trainer gates
   just below/at 6, 20, 30, and 40; check the level-60 trainer toolkit. Test Seed threshold/death
   explosions, Shadowflame direct plus DOT damage, and NPCBot spell availability across those levels.
   Verify retained ranks after relog and removal of retired spells from existing characters.

No build or gameplay test is claimed. SQL runs twice on temporary copies, including populated
character fixtures; unrelated rows, rank-chain parity, prerequisite removal, and coefficients are checked.
Repository-wide linters may report pre-existing failures; the new SQL gets its own scoped check.
Rollback is restoration of the backed-up executable, DBCs/archive, and affected database data together.

Prepare with `py -3.13 apps/warlock-progression/prepare.py <fresh-output-directory>`.
Use this combined release rather than installing the earlier Seed-only DBC package afterward.
