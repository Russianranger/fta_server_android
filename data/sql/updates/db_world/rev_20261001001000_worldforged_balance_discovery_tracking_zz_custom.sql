-- Worldforged balance pass and non-trackable World Discoveries.
-- Data0=1689 is the native Open-only lock; Data0=57 also has Treasure.
-- Existing chest type, loot ID, saved-GUID claims, and XP rules remain unchanged.

UPDATE `gameobject_template` AS `go`
JOIN `world_discovery_template` AS `discovery` ON `discovery`.`entry` = `go`.`entry`
SET `go`.`Data0` = 1689 WHERE `go`.`type` = 3 AND `go`.`Data0` = 57;

UPDATE `item_template` SET `spellcooldown_1` = 45000 WHERE `entry` = 990207;
UPDATE `item_template` SET `spellppmRate_1` = 1.5, `spellcooldown_1` = 16000 WHERE `entry` = 990209;
UPDATE `item_template` SET `spellppmRate_1` = 2.5, `spellcooldown_1` = 8000 WHERE `entry` = 990211;
UPDATE `spell_proc` SET `Chance` = 50, `Cooldown` = 16000 WHERE `SpellId` = 901212;
UPDATE `item_template` SET `spellppmRate_1` = 2, `spellcooldown_1` = 12000 WHERE `entry` = 990215;
UPDATE `item_template` SET `spellcooldown_1` = 12000 WHERE `entry` = 990216;
UPDATE `item_template` SET `spellppmRate_1` = 2, `spellcooldown_1` = 12000 WHERE `entry` = 990221;
UPDATE `item_template` SET `spellcooldown_1` = 12000 WHERE `entry` = 990222;
UPDATE `spell_proc` SET `Chance` = 25, `Cooldown` = 10000 WHERE `SpellId` = 901229;
UPDATE `spell_proc` SET `Cooldown` = 16000 WHERE `SpellId` = 901234;
UPDATE `spell_proc` SET `Chance` = 30, `Cooldown` = 16000 WHERE `SpellId` = 901240;
UPDATE `spell_proc` SET `Cooldown` = 12000 WHERE `SpellId` = 901241;
UPDATE `item_template` SET `spellcooldown_1` = 90000 WHERE `entry` = 990249;
UPDATE `spell_proc` SET `Chance` = 25, `Cooldown` = 20000 WHERE `SpellId` = 901261;
UPDATE `spell_proc` SET `Chance` = 35, `Cooldown` = 10000 WHERE `SpellId` = 901262;
UPDATE `item_template` SET `spellcooldown_1` = 55000 WHERE `entry` = 990267;
UPDATE `spell_proc` SET `Cooldown` = 20000 WHERE `SpellId` = 901270;
UPDATE `spell_proc` SET `Cooldown` = 8000 WHERE `SpellId` = 901273;
UPDATE `item_template` SET `spellcooldown_1` = 35000 WHERE `entry` = 990277;
UPDATE `spell_proc` SET `Chance` = 50, `Cooldown` = 12000 WHERE `SpellId` = 901278;
UPDATE `item_template` SET `spellppmRate_1` = 2.5, `spellcooldown_1` = 12000 WHERE `entry` = 990280;
UPDATE `item_template` SET `spellcooldown_1` = 60000 WHERE `entry` = 990286;
