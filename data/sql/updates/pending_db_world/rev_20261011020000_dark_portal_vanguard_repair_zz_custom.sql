-- Level-60 NPC health rises exactly once by 20%, including defenders and camp NPCs.
-- Absolute values make retries idempotent. The separate Vanguard MCR profile stays neutral.
UPDATE `creature_template` SET `HealthModifier` = 5.89777200 WHERE `entry` = 68100;
UPDATE `creature_template` SET `HealthModifier` = 162.11400000 WHERE `entry` = 68101;
UPDATE `creature_template` SET `HealthModifier` = 216.15120000 WHERE `entry` = 68102;
UPDATE `creature_template` SET `HealthModifier` = 337.71120000 WHERE `entry` = 68103;
UPDATE `creature_template` SET `HealthModifier` = 5.50459200 WHERE `entry` = 68104;
UPDATE `creature_template` SET `HealthModifier` = 5.40541200 WHERE `entry` = 68105;
UPDATE `creature_template` SET `HealthModifier` = 3.93184800 WHERE `entry` = 68106;
UPDATE `creature_template` SET `HealthModifier` = 3.93184800 WHERE `entry` = 68107;
UPDATE `creature_template` SET `HealthModifier` = 5.61798000 WHERE `entry` = 68108;
UPDATE `creature_template` SET `HealthModifier` = 5.61798000 WHERE `entry` = 68109;
UPDATE `creature_template` SET `HealthModifier` = 2.35910400 WHERE `entry` = 68110;
UPDATE `creature_template` SET `HealthModifier` = 2.35910400 WHERE `entry` = 68111;
UPDATE `creature_template` SET `HealthModifier` = 3.37078800 WHERE `entry` = 68112;
UPDATE `creature_template` SET `HealthModifier` = 3.37078800 WHERE `entry` = 68113;
UPDATE `creature_template` SET `HealthModifier` = 2.35910400 WHERE `entry` = 68114;
UPDATE `creature_template` SET `HealthModifier` = 2.35910400 WHERE `entry` = 68115;
UPDATE `creature_template` SET `HealthModifier` = 2.94840000 WHERE `entry` = 68116;
UPDATE `creature_template` SET `HealthModifier` = 2.94840000 WHERE `entry` = 68117;
UPDATE `creature_template` SET `HealthModifier` = 2.94840000 WHERE `entry` = 68118;
UPDATE `creature_template` SET `HealthModifier` = 2.94840000 WHERE `entry` = 68119;
UPDATE `creature_template` SET `HealthModifier` = 2.35910400 WHERE `entry` = 68120;
UPDATE `creature_template` SET `HealthModifier` = 2.35910400 WHERE `entry` = 68121;
UPDATE `creature_template` SET `HealthModifier` = 2.35910400 WHERE `entry` = 68122;
UPDATE `creature_template` SET `HealthModifier` = 3.37078800 WHERE `entry` = 68123;
UPDATE `creature_template` SET `HealthModifier` = 2.35910400 WHERE `entry` = 68124;
UPDATE `creature_template` SET `HealthModifier` = 2.35910400 WHERE `entry` = 68125;
UPDATE `creature_template` SET `HealthModifier` = 2.35910400 WHERE `entry` = 68126;
UPDATE `creature_template` SET `HealthModifier` = 2.35910400 WHERE `entry` = 68127;
UPDATE `creature_template` SET `HealthModifier` = 7.37101200 WHERE `entry` = 68129;
UPDATE `creature_template` SET `HealthModifier` = 5.89777200 WHERE `entry` = 68130;
UPDATE `creature_template` SET `HealthModifier` = 5.11140000 WHERE `entry` = 68131;
UPDATE `creature_template` SET `HealthModifier` = 4.91400000 WHERE `entry` = 68132;
UPDATE `creature_template` SET `HealthModifier` = 7.07732400 WHERE `entry` = 68133;
UPDATE `creature_template` SET `HealthModifier` = 6.87961200 WHERE `entry` = 68134;
UPDATE `creature_template` SET `HealthModifier` = 6.68414400 WHERE `entry` = 68135;
UPDATE `creature_template` SET `HealthModifier` = 6.87961200 WHERE `entry` = 68136;
UPDATE `creature_template` SET `HealthModifier` = 0.00039360 WHERE `entry` = 68137;
UPDATE `creature_template` SET `HealthModifier` = 0.00039360 WHERE `entry` = 68138;

-- Living combat soldiers must not inherit client corpse/feign-death flags.
UPDATE `creature_template` SET `dynamicflags` = `dynamicflags` & ~0x20,
`unit_flags2` = `unit_flags2` & ~0x1
WHERE `entry` BETWEEN 68106 AND 68117 OR `entry` IN (68129,68130);

-- Four additional garrison posts plus the two restored stair slots yield eighteen defenders.
DELETE FROM `creature` WHERE `guid` = 9200101;
INSERT INTO `creature` (
    `guid`, `id`, `map`, `zoneId`, `areaId`, `spawnMask`, `phaseMask`, `equipment_id`, `position_x`, `position_y`,
    `position_z`, `orientation`, `spawntimesecs`, `wander_distance`, `currentwaypoint`, `curhealth`, `curmana`,
    `MovementType`, `npcflag`, `unit_flags`, `dynamicflags`, `ScriptName`, `VerifiedBuild`, `CreateObject`, `Comment`
) VALUES (
    9200101, 68110, 902, 5100, 5103, 1, 1, 1, -265.322, 1083.37, 48.3161, 1.5708, 604800, 0.0, 0, 0, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal Vanguard - additional coalition defender'
);
DELETE FROM `creature` WHERE `guid` = 9200104;
INSERT INTO `creature` (
    `guid`, `id`, `map`, `zoneId`, `areaId`, `spawnMask`, `phaseMask`, `equipment_id`, `position_x`, `position_y`,
    `position_z`, `orientation`, `spawntimesecs`, `wander_distance`, `currentwaypoint`, `curhealth`, `curmana`,
    `MovementType`, `npcflag`, `unit_flags`, `dynamicflags`, `ScriptName`, `VerifiedBuild`, `CreateObject`, `Comment`
) VALUES (
    9200104, 68111, 902, 5100, 5103, 1, 1, 1, -235.748, 1085.1, 47.3696, 1.5708, 604800, 0.0, 0, 0, 0, 0, 0, 0, 0, '',
    0, 0, 'Dark Portal Vanguard - additional coalition defender'
);
DELETE FROM `creature` WHERE `guid` = 9200111;
INSERT INTO `creature` (
    `guid`, `id`, `map`, `zoneId`, `areaId`, `spawnMask`, `phaseMask`, `equipment_id`, `position_x`, `position_y`,
    `position_z`, `orientation`, `spawntimesecs`, `wander_distance`, `currentwaypoint`, `curhealth`, `curmana`,
    `MovementType`, `npcflag`, `unit_flags`, `dynamicflags`, `ScriptName`, `VerifiedBuild`, `CreateObject`, `Comment`
) VALUES (
    9200111, 68114, 902, 5100, 5103, 1, 1, 1, -267.365, 1098.02, 41.8145, 1.5708, 604800, 0.0, 0, 0, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal Vanguard - additional coalition defender'
);
DELETE FROM `creature` WHERE `guid` = 9200113;
INSERT INTO `creature` (
    `guid`, `id`, `map`, `zoneId`, `areaId`, `spawnMask`, `phaseMask`, `equipment_id`, `position_x`, `position_y`,
    `position_z`, `orientation`, `spawntimesecs`, `wander_distance`, `currentwaypoint`, `curhealth`, `curmana`,
    `MovementType`, `npcflag`, `unit_flags`, `dynamicflags`, `ScriptName`, `VerifiedBuild`, `CreateObject`, `Comment`
) VALUES (
    9200113, 68115, 902, 5100, 5103, 1, 1, 1, -229.442, 1098.11, 41.7682, 1.5708, 604800, 0.0, 0, 0, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal Vanguard - additional coalition defender'
);

-- Keep the established gossip handler; Interact supplies the native cog cursor.
UPDATE `creature_template` SET `IconName` = 'Interact' WHERE `entry` IN (68038,68138);
DELETE FROM `spell_script_names` WHERE `spell_id` = 901402;
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`)
VALUES (901402, 'spell_dark_portal_tear_down_banner');

-- Named weapon choices: two new Illidan swords and reskinned Dark Portal healing hammers.
DELETE FROM `item_template` WHERE `entry` = 564200;
INSERT INTO `item_template` (
    `entry`, `class`, `subclass`, `SoundOverrideSubclass`, `name`, `displayid`, `Quality`, `Flags`, `FlagsExtra`,
    `BuyCount`, `BuyPrice`, `SellPrice`, `InventoryType`, `AllowableClass`, `AllowableRace`, `ItemLevel`,
    `RequiredLevel`, `RequiredSkill`, `RequiredSkillRank`, `requiredspell`, `requiredhonorrank`, `RequiredCityRank`,
    `RequiredReputationFaction`, `RequiredReputationRank`, `maxcount`, `stackable`, `ContainerSlots`, `stat_type1`,
    `stat_value1`, `stat_type2`, `stat_value2`, `stat_type3`, `stat_value3`, `stat_type4`, `stat_value4`,
    `stat_type5`, `stat_value5`, `stat_type6`, `stat_value6`, `stat_type7`, `stat_value7`, `stat_type8`,
    `stat_value8`, `stat_type9`, `stat_value9`, `stat_type10`, `stat_value10`, `ScalingStatDistribution`,
    `ScalingStatValue`, `dmg_min1`, `dmg_max1`, `dmg_type1`, `dmg_min2`, `dmg_max2`, `dmg_type2`, `armor`, `holy_res`,
    `fire_res`, `nature_res`, `frost_res`, `shadow_res`, `arcane_res`, `delay`, `ammo_type`, `RangedModRange`,
    `spellid_1`, `spelltrigger_1`, `spellcharges_1`, `spellppmRate_1`, `spellcooldown_1`, `spellcategory_1`,
    `spellcategorycooldown_1`, `spellid_2`, `spelltrigger_2`, `spellcharges_2`, `spellppmRate_2`, `spellcooldown_2`,
    `spellcategory_2`, `spellcategorycooldown_2`, `spellid_3`, `spelltrigger_3`, `spellcharges_3`, `spellppmRate_3`,
    `spellcooldown_3`, `spellcategory_3`, `spellcategorycooldown_3`, `spellid_4`, `spelltrigger_4`, `spellcharges_4`,
    `spellppmRate_4`, `spellcooldown_4`, `spellcategory_4`, `spellcategorycooldown_4`, `spellid_5`, `spelltrigger_5`,
    `spellcharges_5`, `spellppmRate_5`, `spellcooldown_5`, `spellcategory_5`, `spellcategorycooldown_5`, `bonding`,
    `description`, `PageText`, `LanguageID`, `PageMaterial`, `startquest`, `lockid`, `Material`, `sheath`,
    `RandomProperty`, `RandomSuffix`, `block`, `itemset`, `MaxDurability`, `area`, `Map`, `BagFamily`,
    `TotemCategory`, `socketColor_1`, `socketContent_1`, `socketColor_2`, `socketContent_2`, `socketColor_3`,
    `socketContent_3`, `socketBonus`, `GemProperties`, `RequiredDisenchantSkill`, `ArmorDamageModifier`, `duration`,
    `ItemLimitCategory`, `HolidayId`, `ScriptName`, `DisenchantID`, `FoodType`, `minMoneyLoot`, `maxMoneyLoot`,
    `flagsCustom`, `VerifiedBuild`
) VALUES (
    564200, 2, 8, -1, 'Edge of the Betrayer', 564200, 4, 0, 0, 1, 0, 195738, 17, -1, -1, 151, 70, 0, 0, 0, 0, 0, 0, 0,
    0, 1, 0, 4, 45, 7, 80, 12, 32, 13, 35, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 386.0, 580.0, 0, 0.0, 0.0, 0, 0,
    0, 0, 0, 0, 0, 0, 3500, 0, 0.0, 0, 0, 0, 0.0, 0, 0, 0, 0, 0, 0, 0.0, -1, 0, -1, 0, 0, 0, 0.0, -1, 0, -1, 0, 0, 0,
    0.0, -1, 0, -1, 0, 0, 0, 0.0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 120, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 300, 0.0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340
);
DELETE FROM `item_template` WHERE `entry` = 564201;
INSERT INTO `item_template` (
    `entry`, `class`, `subclass`, `SoundOverrideSubclass`, `name`, `displayid`, `Quality`, `Flags`, `FlagsExtra`,
    `BuyCount`, `BuyPrice`, `SellPrice`, `InventoryType`, `AllowableClass`, `AllowableRace`, `ItemLevel`,
    `RequiredLevel`, `RequiredSkill`, `RequiredSkillRank`, `requiredspell`, `requiredhonorrank`, `RequiredCityRank`,
    `RequiredReputationFaction`, `RequiredReputationRank`, `maxcount`, `stackable`, `ContainerSlots`, `stat_type1`,
    `stat_value1`, `stat_type2`, `stat_value2`, `stat_type3`, `stat_value3`, `stat_type4`, `stat_value4`,
    `stat_type5`, `stat_value5`, `stat_type6`, `stat_value6`, `stat_type7`, `stat_value7`, `stat_type8`,
    `stat_value8`, `stat_type9`, `stat_value9`, `stat_type10`, `stat_value10`, `ScalingStatDistribution`,
    `ScalingStatValue`, `dmg_min1`, `dmg_max1`, `dmg_type1`, `dmg_min2`, `dmg_max2`, `dmg_type2`, `armor`, `holy_res`,
    `fire_res`, `nature_res`, `frost_res`, `shadow_res`, `arcane_res`, `delay`, `ammo_type`, `RangedModRange`,
    `spellid_1`, `spelltrigger_1`, `spellcharges_1`, `spellppmRate_1`, `spellcooldown_1`, `spellcategory_1`,
    `spellcategorycooldown_1`, `spellid_2`, `spelltrigger_2`, `spellcharges_2`, `spellppmRate_2`, `spellcooldown_2`,
    `spellcategory_2`, `spellcategorycooldown_2`, `spellid_3`, `spelltrigger_3`, `spellcharges_3`, `spellppmRate_3`,
    `spellcooldown_3`, `spellcategory_3`, `spellcategorycooldown_3`, `spellid_4`, `spelltrigger_4`, `spellcharges_4`,
    `spellppmRate_4`, `spellcooldown_4`, `spellcategory_4`, `spellcategorycooldown_4`, `spellid_5`, `spelltrigger_5`,
    `spellcharges_5`, `spellppmRate_5`, `spellcooldown_5`, `spellcategory_5`, `spellcategorycooldown_5`, `bonding`,
    `description`, `PageText`, `LanguageID`, `PageMaterial`, `startquest`, `lockid`, `Material`, `sheath`,
    `RandomProperty`, `RandomSuffix`, `block`, `itemset`, `MaxDurability`, `area`, `Map`, `BagFamily`,
    `TotemCategory`, `socketColor_1`, `socketContent_1`, `socketColor_2`, `socketContent_2`, `socketColor_3`,
    `socketContent_3`, `socketBonus`, `GemProperties`, `RequiredDisenchantSkill`, `ArmorDamageModifier`, `duration`,
    `ItemLimitCategory`, `HolidayId`, `ScriptName`, `DisenchantID`, `FoodType`, `minMoneyLoot`, `maxMoneyLoot`,
    `flagsCustom`, `VerifiedBuild`
) VALUES (
    564201, 2, 8, -1, 'Felwake Greatblade', 564201, 4, 0, 0, 1, 0, 195738, 17, -1, -1, 151, 70, 0, 0, 0, 0, 0, 0, 0,
    0, 1, 0, 4, 82, 7, 49, 44, 52, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 386.0, 580.0, 0, 0.0, 0.0, 0, 0, 0,
    0, 0, 0, 0, 0, 3500, 0, 0.0, 0, 0, 0, 0.0, 0, 0, 0, 0, 0, 0, 0.0, -1, 0, -1, 0, 0, 0, 0.0, -1, 0, -1, 0, 0, 0,
    0.0, -1, 0, -1, 0, 0, 0, 0.0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 120, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 300, 0.0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340
);
UPDATE `item_template` SET `name` = 'Siegebreaker''s Forgehammer', `displayid` = 901107 WHERE `entry` = 901107;
UPDATE `item_template` SET `name` = 'Vanguard''s Forgehammer', `displayid` = 902143 WHERE `entry` = 902143;
DELETE FROM `reference_loot_template` WHERE `Entry` = 36137 AND `Item` = 564200;
INSERT INTO `reference_loot_template` (`Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`, `MinCount`, `MaxCount`, `Comment`)
VALUES (36137, 564200, 0, 0, 0, 1, 1, 1, 1, 'Edge of the Betrayer');
DELETE FROM `reference_loot_template` WHERE `Entry` = 36138 AND `Item` = 564201;
INSERT INTO `reference_loot_template` (`Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`, `MinCount`, `MaxCount`, `Comment`)
VALUES (36138, 564201, 0, 0, 0, 1, 1, 1, 1, 'Felwake Greatblade');
