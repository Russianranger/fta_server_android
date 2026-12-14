# Class spell learning levels

This correction restores Bear Swipe ranks 1-3 to levels 16, 24 and 34. It changes only
BaseLevel/SpellLevel in those three native Spell.dbc records, plus their trainer levels.
Cat Swipe, later Bear ranks, cost, damage, cooldown and the current Thrash bleed are retained.

Ordinary class ability trainers use the lower existing spell level, retaining the user's
spaced custom progression. Molten Armor rank 1 is 45 in both spell data and the trainer;
Invisibility, Bloodlust and Heroism are 60. Ghost Wolf, Travel Form and Aspect of the Cheetah
train at 16. Appropriate book ranks train at their existing level-60 or level-70 spell gates.
Prices, legitimate form/rank prerequisites and custom rank spacing remain intact.

The audit covers 2,475 class trainer rows, 2,068 unique spells, 279 trained rank chains and
all ten classes. It compares the current server and effective client DBC, stock build-12340
DBC, stock trainer data, existing overrides and explicit Individual Progression policies.
Passive/skill and level-zero wrapper fields are not ordinary ability unlock levels. Their
trainer requirements, riding, profession filters and teleport/portal policies remain intact.
Death Knights had no analogous level mismatches. No spell_dbc overrides are added.

`audit.py` freezes the actual baseline. `release.py prepare` checks SQL install/reinstall/rollback,
prepares per-destination native DBC patches and external rollback preimages. `native_check.py before`
reproduces the reported trainer bug using a disposable player through the normal multitrainer route.
After the initial scoped source commit, `release.py stop` schedules a graceful shutdown, `install` merges
the selected Spell.dbc member in each client and publishes server/editor data and source mirrors.
Restart the same installed worldserver, then run `native_check.py after` and `release.py verify`.

The initial native after-check tests below-level rejection, at-level purchase and learning for all seven
corrected spells, plus the Bear rank prerequisite. Fixtures remove their temporary characters,
accounts and trainer spawns. They exercise the game server without rendering WoW.

The expanded `lower_alignment.json` changes 56 additional trainer rows covering 51 distinct spells.
It removes exactly 44 obsolete class-spell exclusions from the multitrainer's expansion lists, so
the corrected abilities appear at their normal trainer level. Remaining expansion caps and
profession/riding exclusions are preserved. This C++ portion requires the explicitly authorized
incremental worldserver build; no CMake reconfiguration is needed.

`lower_release.py sql-check` validates temporary-table install/reinstall/rollback. `build` snapshots
all C++ inputs and saves exact binaries/symbols. `prepare` stages three server packs with external
rollback; after the source commit, `release.py stop`, `lower_release.py install` and `release.py start`
publish and restart safely. `lower_native_check.py` tests all 51 additional spells with GM mode off,
including level-70 spells on disposable characters with the TBC progression marker. The final
`lower_release.py verify` checks both stages, totaling 63 trainer rows and 58 distinct spells.

`server_host.py` owns the console input pipe after deployment exits. Worldserver intentionally
stops on stdin EOF, so a short-lived deployment shell must not own that pipe. Startup and exit
records are saved alongside the delivery evidence.

Evidence and rollback: `G:\Codex_Workspace\DeploymentArtifacts\Class_Spell_Levels_20261016`.
Restore only recorded trainer levels and selected archive members, with the owning server/client
closed. Never restore a whole old MPQ or replace current Spell.dbc with a historic snapshot.

The High Elf arcane-white eye-surround study was rejected by the user and is excluded from this release.
