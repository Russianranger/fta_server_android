-- Battle for the Dark Portal (map 901): entry TBC raid tuning for 25 combatants, including NPCBots.
-- Requires the prototype creature templates and map 901 MCR support/configuration.
-- Keep these native values independent of MCR; map multipliers apply exactly once at runtime.
-- With the repack's Gruul/SSC profile (HP 1.20, Damage 1.10, SpellDamage 1.10), boss health is:
-- Drazkul 2,504,040; Infernus 2,959,320; Vorath 3,642,000. Global creature rates are 1.0.
-- These are a starting balance target, not a claim of in-game difficulty equivalence.
-- Per-entry MCR overrides, if administrators add them, continue to take precedence.
UPDATE `creature_template` SET `HealthModifier` = 275, `DamageModifier` = 28
WHERE `entry` = 68001 AND `ScriptName` = 'boss_dark_portal_siege';

UPDATE `creature_template` SET `HealthModifier` = 325, `DamageModifier` = 30
WHERE `entry` = 68002 AND `ScriptName` = 'boss_dark_portal_siege';

UPDATE `creature_template` SET `HealthModifier` = 500, `DamageModifier` = 36
WHERE `entry` = 68003 AND `ScriptName` = 'boss_dark_portal_siege';
