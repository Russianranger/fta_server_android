# Well of Eternity: terrain circles and finale presentation

The fourteen shared school/danger/soak circle models now have a native projected ground pass and a raised,
animated perimeter. The perimeter renders independently of projected textures. The ground pass follows the
native Frost Trap ground model (`Spells\frosttrap_aura.m2`, spell 13810): a single-sampler projected batch,
affine UVs and no wrapping. Existing texture files, alpha, animation tracks and the five-yard boundary are
preserved. The old incomplete sequence lookup is repaired to terminate missing-animation searches.
Native projection has a finite terrain sampling depth; steep terrain and WMO floors still need client review.

Launcher 1.8.31 enforces `projectedTextures=1` before starting WoW while retaining `specular=0`.
Both Windows variants are built and tested against the production config function. Linux source receives
the equivalent setting; no Linux binary is produced here. No other graphics preferences are changed.

Varo'then and two mounted Highguard Bat Riders stage before the ready encounter is pulled. Pulling an opening
enemy starts Mannoroth; the existing encounter reset cleans them up. Riders use the installed captain art
on the native bat mount, with health/damage in creature templates and their 1,500 Fire-damage spell in Spell.dbc.
Tyrande can shoot these riders as well as the periodic portal demons.

Malfurion is 25% larger and channels at a separate full-size portal at `3314, -5646, 22.06, 4.2`.
The three small portals used for demon waves remain separate. The large portal is removed on wipe/completion.

The validated sword impact directly applies player-attributed Pierced Armor (939149). Its existing DBC
remains +100% damage taken for 60 seconds, negative and non-passive. Attribution also supports UI filters
that only display the player's debuffs. The actual prior cause of the missing display was not reproduced.
The sword receives native loot sparkles (57718), `IconName=Interact` for the cog cursor, and native
hide-name/nameplate type flags. The validated click handler is retained. Sparkles stop when the sword flies.

SQL is `data/sql/updates/pending_db_world/rev_20261011030000_well_finale_presentation_zz_custom.sql`.
No spell_dbc rows are inserted. CreatureDisplayInfo and the other unrelated DBC records are preserved.
Launcher changes are retained as `launcher_projected.patch` because its canonical F: source has no Git repository.

Reproduction tools: `finale_assets.py`, `finale_data.py`, `finale_launcher.py`, then
`finale.py verify`, `stage`, `build`, `publish`, `start`, `installed`.
Builds need explicit authorization. Publishing requires WoW, WarcraftXLHost, both launchers and worldserver closed.
The six maintained F:/G: server/client roots receive the relevant artifacts, using narrow MPQ member merges.
Evidence and a loose share folder reside outside deployments under
`G:\WoW Stuff\Tools-master\Well_Of_Eternity_Finale_20261010`.

Verification covers native model/skin contracts; real EventMap timing and target fixtures; opening-spawn,
portal and sword-impact guards; launcher config preservation; SQL idempotence/rollback; source/build hashes;
and deployed startup. It does not substitute for an in-game run. Review the circles on sloped terrain with
projection on/off, staged enemies and flying mounts, Malfurion's portal, sword cursor/sparkles, the 60-second
debuff and doubled damage, then wipe/re-pull and completion cleanup. Queen ray/Arcane Bomb code is unchanged.
