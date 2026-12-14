# Trainable vanilla glyphs — corrected release

This release replaces the v1 alternate-recipe approach. Each of the 348 distinct usable glyphs has
one directly trainable crafting spell on Inscription trainer lists 119, 120 and 121 (19 NPCs).

- Reuse 348 existing crafting spells so learned recipes and optional discovery paths share one ID.
- Preserve 155 existing vanilla recipes, including their materials, skill thresholds and existing trainer rows.
- Convert 193 existing expansion-dependent recipes to vanilla materials and skill requirements at or below 300.
- Remove all 349 v1 spell copies and their extra skill-line records and trainer entries; no new spell is needed.
- Exclude item 44432: despite its Raise Dead name, it applies glyph property 527, the same glyph as
  Glyph of the Ghoul item 43549. The real Glyph of Raise Dead item 43673 remains included.
- Make 204 previously discovery-only glyphs directly trainable. Discoveries can still teach the same spell;
  research and recipe-scroll items are no longer required to acquire any included glyph.
- Preserve the six custom glyph exclusions agreed with the user and all NPC/test/deprecated-item exclusions.

The resulting glyph progression spans Inscription 75–300. The existing ink/scroll progression before
75 remains available. No glyph effects, item definitions, core code, or server configuration are changed.

## The skill-300 bridge

These eight original skill-300 recipes require Ethereal Ink and therefore need material conversion:
Flash of Light, Earthliving Weapon, Death's Embrace, Plague Strike, Corpse Explosion, Pestilence,
Raise Dead (existing item 43673), and Envenom. Eternal Water requires Ethereal Ink at skill 250
and also needs conversion. All nine retain their existing spell IDs and skill requirements.

For converted recipes above skill 300, the old 300–425 progression is mapped into 225–300 in
five-point steps. Existing recipes at or below 300 keep their skill requirements. Converted recipes
use Celestial or Shimmering Ink plus Heavy Parchment, with Fiery Ink or Ink of the Sky added to
eligible major glyphs. Preserved vanilla recipes retain their original reagents and skill-up thresholds.

## Current workflow

Use the bundled Python runtime and run `correct.py prepare`, `correct.py verify`,
`correct.py stage`, then `correct.py deploy` with WoW, WarcraftXLHost and worldserver stopped.
Preparation reads the original task snapshots and current live data; all outputs and provenance are
under `.codex_work/vanilla-glyph-recipes-20260923/correction`. The original v1 build and deployment
entry points are disabled to prevent reinstalling the duplicate design.

The correction uses two additive SQL migrations:
`rev_1790181000_vanilla_glyph_trainers_deduplicate_zz_custom.sql` and
`rev_1790181100_glyph_misnamed_alias_cleanup_zz_custom.sql`.
The original migration remains unchanged in updater history. On a fresh database, both migrations
must run in order; the alias cleanup supplies the final 1,044 trainer rows. Distribute the corrected
DBCs and both correction SQL files together. `recipes.json` is the current ID/material/skill mapping.
The deploy operation includes the final alias cleanup. Final release artifacts are in the work
directory's `correction/final` folder; the intermediate correction snapshot is retained for provenance.

No character had learned or action-bound the extra v1 spells at deployment preflight. Deployment
refuses to remove them if that changes. Existing original learned spell IDs remain valid, and this
release does not write character data.

## Validation

- Exactly one trainable crafting spell for each included glyph on each of the three trainer lists.
- Every preserved vanilla recipe has identical spell and existing skill-line data.
- All eight skill-300 bridges and the skill-250 Eternal Water bridge use vanilla materials.
- No removed duplicate spell remains in either DBC or any trainer list.
- Actual SQL installation, repeat installation and rollback are tested against temporary table copies.
- All unrelated DBC records, trainer rows and client archive members are preserved.
- A craftable, non-gray glyph exists at every skill from 75 through 299.
- All glyph properties are distinct: 348 trainer spells map to 348 distinct glyphs.
- No new spell IDs remain. The two missing skill-line links reuse their reserved v1 row IDs.
- The unused stock test spell 57231 also creates Aimed Shot but has no trainer, discovery or technique
  acquisition path; it remains untouched and is excluded from the player recipe count.

Static checks and successful server startup do not prove the profession UI or gameplay. In-game,
visit Alliance and Horde Inscription trainers with a level-60 scribe. Check skill requirements,
learn a formerly discovery-only glyph, craft a skill-300 bridge glyph, verify a single profession
entry for each glyph, and log out/in to confirm learned spells persist.

## Rollback

The deployment report identifies full server DBC and patch-ZC backups plus narrowly scoped rollback SQL.
Stop the server and client before restoring them. The rollback returns the pre-correction v1 state,
including its duplicates. Preserve any later changes before restoring whole files. Restore the original
pre-v1 backup instead only if removing the entire feature, with the corresponding original rollback SQL.

The first release package is superseded. Use the corrected R2 package and catalog.
