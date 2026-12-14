# Class progression, including previous Warlock and Seed work

Prepared release. Requires a rebuilt worldserver before installation; no live game data is changed by preparation.

| Class | Ability | New first rank | Unlock |
| --- | --- | ---: | ---: |
| Warrior | Commanding Shout | 601302 | 20 |
| Priest | Prayer of Mending | 601386 | 20 |
| Priest | Shadow Word: Death | 601394 | 30 |
| Priest | Mind Sear | 601311 | 40 |
| Priest | Divine Hymn | 601320 | 50 |
| Shaman | Lava Burst | 601326 | 20 |
| Mage | Arcane Blast | 601334 | 30 |
| Druid | Lacerate | 601368 | 20 |
| Druid | Lifebloom | 601363 | 30 |
| Druid | Nourish | 601376 | 40 |
| Hunter | Volley | 601383 | 30 |

The existing rank at each listed level becomes rank one. Later ranks retain their IDs, damage/healing,
costs, level requirements, prerequisites, and coefficients. The toolkit remains available by 60;
higher ranks still progress beyond 60. Starter grants, mobility, talents, and teleport/portal spells are unchanged.

This package also includes the previously prepared Warlock changes: Corruption 4, Curse of Weakness 6,
Seed 20 (601347), Incinerate 30 (601342), and Shadowflame 40 (601356).
Use this combined DBC release rather than installing the older Seed-only or Warlock-only DBCs afterward.

Twenty cast/helper rank chains are verified. This release retires 62 total spell IDs (15 from the prior
Warlock work and 47 from this pass). The four new helper roots are Mind Sear 601404, Divine Hymn 601413,
Prayer of Mending 601437, and Volley 601434. Their retained DBC trigger links match every cast rank.
Seed and Shadowflame cast/helper ranks, script bindings, coefficients, and glyph cleanup are rechecked.

The migration moves whole-chain script bindings and Prayer of Mending proc definitions. It preserves
per-rank Lacerate threat and Divine Hymn helper attributes, removes their retired rows, and moves
Commanding Shout's spell-group entry. Surviving DBC rows retain their non-rank fields byte-for-byte,
except the earlier Curse of Weakness level adjustment. NPCBot and Priest script constants use the new roots.

## Installation after rebuilding

1. Stop worldserver, Wow.exe, and WarcraftXLHost.exe. Back up the databases, executable,
   F:/Desktop/Dinklepack/Data/dbc/Spell.dbc and SkillLineAbility.dbc, and client Data/Patch-I.mpq.
2. Install worldserver.exe rebuilt from this checkout including all three progression changesets.
3. Copy server/DBFilesClient/*.dbc into F:/Desktop/Dinklepack/Data/dbc/.
4. Merge client/DBFilesClient/*.dbc into the current client Data/Patch-I.mpq at DBFilesClient/.
   A verified full archive is staged beside the ZIP. Use it only if the current archive matches
   archive_before_sha256 in manifest.json; preserve subsequent archive edits.
5. Apply these world SQL files to acore_world, in order, after the original lower_class_spell_ranks update:
   rev_1790630000_seed_level_20_rank_one_zz_custom.sql,
   rev_1790631000_warlock_progression_zz_custom.sql,
   rev_1790632000_class_progression_zz_custom.sql.
6. Apply these character SQL files to acore_characters, in order:
   rev_1790630001_seed_retired_ranks_cleanup_zz_custom.sql,
   rev_1790631001_warlock_retired_ranks_zz_custom.sql,
   rev_1790632001_class_retired_ranks_zz_custom.sql.
   They remove obsolete learned spells, spell action buttons, auras, and cooldowns across all specs.
   Retained spells, items, and macros are preserved. No replacement spells are automatically granted.
7. Restart server and client. Check startup for rank, missing-spell, script, and proc errors.
   Test players and NPCBots just below/at the new unlock levels and at 60. Test Prayer of Mending
   bounces, Mind Sear/Volley ticks, Divine Hymn targeting, Lifebloom expiration/dispel healing,
   Lacerate threat, Commanding Shout stacking, Shadow Word: Death backlash, and the previous Warlock effects.
   Confirm existing-character cleanup and retained rank labels after relog.

SQL is tested twice against temporary database copies with populated character fixtures. Data checks do
not constitute a build, server startup, or gameplay test. Restore the backed-up executable, DBCs/archive,
and affected database data together for rollback while worldserver is stopped.

Prepare with `py -3.13 apps/class-progression/prepare.py <fresh-output-directory>`.
