Dark Portal balance and Warframe challenge rules
==============================================

The two raids use separate enemy templates: 68001-68005/68031-68036 for level 70,
and 68101-68105/68131-68136 for level 60. The pending SQL migration uses absolute
modifiers captured from the live database, so replaying it cannot compound the buffs.

Level 60 gains 32% health and 20% damage, except Infernus gains 45% health.
Level 70 gains 10% health; its melee and spell damage retain the original values.
Enemy spell records and Rain of Fire's
secondary damage effect are isolated from friendly soldiers, player spells, and other raids.
Weapon-percentage spells inherit the melee increase once; their percentages are unchanged.

Successfully boarding any player-controlled Lightforged Warframe in either raid
permanently disqualifies that saved expedition from both hard-mode achievements,
the bonus corpse necklace, and the no-casualty title. Empty chassis do not count.
The V8 save persists this state across restarts and wipes. V4-V7 saves remain readable;
historical Warframe use was not recorded and cannot be inferred retroactively.

All Warframes scale to the pilot's level from 1 through 80. Each ability uses a power
curve `value60 * (level / 60) ^ (log(value70 / value60) / log(70 / 60))`, rounded once
to the nearest integer with a minimum of one. The level 60 damage anchors are 1250
Judgment Blast, 325 Purifying Flame per tick, and 1400 Crusader Leap landing damage;
the level 70 anchors are 1800, 700, and 2300. Damage is set before normal defenses
and other spell modifiers. Native chassis melee follows its own level 60/70 base-stat
anchors. Pilot gear does not directly add spell power or attack power to the vehicle.

Base health uses the same curve: 14000 at 60 and 24500 at 70. Pilot Stamina is then
added at the configurable 2 health per point (20 health per 10 Stamina). `LightforgedWarframe.Health`
remains the level 70 health anchor; `LightforgedWarframe.HealthAt60` sets the lower anchor.
Swapping pilots preserves a raid chassis's current health percentage.
Vindication restores 6% of maximum health per tick, retaining its shield and cooldown.

Run `release.py audit` once to capture the baseline, `release.py data` to prepare
the SQL and DBC payloads, and `verify.py` for isolated database replay, DBC
preservation, compiled production callback/save/curve tests, and scoped style checks.
The authorized build uses `build.py`. `deploy.py prepare`, `stop`, `install`, `start`,
and `verify` manage rollback evidence and all maintained destinations. `sync_sources`
publishes final verification helpers and configuration defaults after native checks.
Stop the rendered clients before archive writes. Native game-packet checks are separate from
rendered visual checks and a complete raid-clear acceptance test.

Evidence and rollback remain outside deployment roots in
`G:\Codex_Workspace\DeploymentArtifacts\Dark_Portal_Final_Tuning_20261012`.
