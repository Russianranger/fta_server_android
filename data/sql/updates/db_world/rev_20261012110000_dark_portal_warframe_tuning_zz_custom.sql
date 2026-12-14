-- Restore level-70 enemy damage to its original value, keeping the existing health increase.
-- Spell damage is supplied by isolated, per-raid Spell.dbc records, without new SQL overrides.

UPDATE `creature_template` SET `DamageModifier` = 28.000000000
WHERE `entry` = 68001;

UPDATE `creature_template` SET `DamageModifier` = 33.000000000
WHERE `entry` = 68002;

UPDATE `creature_template` SET `DamageModifier` = 36.000000000
WHERE `entry` = 68003;

UPDATE `creature_template` SET `DamageModifier` = 4.500000000
WHERE `entry` = 68004;

UPDATE `creature_template` SET `DamageModifier` = 2.000000000
WHERE `entry` = 68005;

UPDATE `creature_template` SET `DamageModifier` = 4.500000000
WHERE `entry` = 68031;

UPDATE `creature_template` SET `DamageModifier` = 2.000000000
WHERE `entry` = 68032;

UPDATE `creature_template` SET `DamageModifier` = 4.500000000
WHERE `entry` = 68033;

UPDATE `creature_template` SET `DamageModifier` = 2.000000000
WHERE `entry` = 68034;

UPDATE `creature_template` SET `DamageModifier` = 4.500000000
WHERE `entry` = 68035;

UPDATE `creature_template` SET `DamageModifier` = 2.000000000
WHERE `entry` = 68036;
