-- DK Tier 6: eight pieces per spec, native non-mythic Dreadwake artwork, shared Vanquisher tokens.
-- Existing T4/T5 data and unrelated vendor stock are preserved.
START TRANSACTION;
DROP TEMPORARY TABLE IF EXISTS `_dk6_guard`;
CREATE TEMPORARY TABLE `_dk6_guard` (`id` INT PRIMARY KEY) ENGINE=InnoDB;
DELETE FROM `_dk6_guard`;
INSERT INTO `_dk6_guard` VALUES (1);
DROP TEMPORARY TABLE IF EXISTS `_dk6_item_template`;
CREATE TEMPORARY TABLE `_dk6_item_template` LIKE `item_template`;
DELETE FROM `_dk6_item_template`;
INSERT INTO `_dk6_item_template` (`entry`, `class`, `subclass`, `SoundOverrideSubclass`, `name`, `displayid`,
    `Quality`, `Flags`, `FlagsExtra`, `BuyCount`, `BuyPrice`, `SellPrice`, `InventoryType`, `AllowableClass`,
    `AllowableRace`, `ItemLevel`, `RequiredLevel`, `RequiredSkill`, `RequiredSkillRank`, `requiredspell`,
    `requiredhonorrank`, `RequiredCityRank`, `RequiredReputationFaction`, `RequiredReputationRank`, `maxcount`,
    `stackable`, `ContainerSlots`, `stat_type1`, `stat_value1`, `stat_type2`, `stat_value2`, `stat_type3`,
    `stat_value3`, `stat_type4`, `stat_value4`, `stat_type5`, `stat_value5`, `stat_type6`, `stat_value6`,
    `stat_type7`, `stat_value7`, `stat_type8`, `stat_value8`, `stat_type9`, `stat_value9`, `stat_type10`,
    `stat_value10`, `ScalingStatDistribution`, `ScalingStatValue`, `dmg_min1`, `dmg_max1`, `dmg_type1`, `dmg_min2`,
    `dmg_max2`, `dmg_type2`, `armor`, `holy_res`, `fire_res`, `nature_res`, `frost_res`, `shadow_res`, `arcane_res`,
    `delay`, `ammo_type`, `RangedModRange`, `spellid_1`, `spelltrigger_1`, `spellcharges_1`, `spellppmRate_1`,
    `spellcooldown_1`, `spellcategory_1`, `spellcategorycooldown_1`, `spellid_2`, `spelltrigger_2`, `spellcharges_2`,
    `spellppmRate_2`, `spellcooldown_2`, `spellcategory_2`, `spellcategorycooldown_2`, `spellid_3`, `spelltrigger_3`,
    `spellcharges_3`, `spellppmRate_3`, `spellcooldown_3`, `spellcategory_3`, `spellcategorycooldown_3`, `spellid_4`,
    `spelltrigger_4`, `spellcharges_4`, `spellppmRate_4`, `spellcooldown_4`, `spellcategory_4`,
    `spellcategorycooldown_4`, `spellid_5`, `spelltrigger_5`, `spellcharges_5`, `spellppmRate_5`, `spellcooldown_5`,
    `spellcategory_5`, `spellcategorycooldown_5`, `bonding`, `description`, `PageText`, `LanguageID`, `PageMaterial`,
    `startquest`, `lockid`, `Material`, `sheath`, `RandomProperty`, `RandomSuffix`, `block`, `itemset`,
    `MaxDurability`, `area`, `Map`, `BagFamily`, `TotemCategory`, `socketColor_1`, `socketContent_1`,
    `socketColor_2`, `socketContent_2`, `socketColor_3`, `socketContent_3`, `socketBonus`, `GemProperties`,
    `RequiredDisenchantSkill`, `ArmorDamageModifier`, `duration`, `ItemLimitCategory`, `HolidayId`, `ScriptName`,
    `DisenchantID`, `FoodType`, `minMoneyLoot`, `maxMoneyLoot`, `flagsCustom`, `VerifiedBuild`) VALUES
(931400, 4, 4, -1, 'Crimson Revenant Helm', 931400, 4, 4096, 0, 1, 0, 0, 1, 32, -1, 146, 70, 0, 0, 0, 0, 0, 0, 0, 0,
    1, 0, 4, 62, 7, 49, 12, 36, 37, 30, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1483, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0,
    0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9330, 100, 0, 0, 0, 0, 1, 0, 2, 0, 0, 0, 2868, 0, 300, 0,
    0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931401, 4, 4, -1, 'Crimson Revenant Pauldrons', 931401, 4, 4096, 0, 1, 0, 0, 3, 32, -1, 146, 70, 0, 0, 0, 0, 0, 0,
    0, 0, 1, 0, 7, 55, 12, 25, 4, 31, 37, 17, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1369, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1,
    0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9330, 100, 0, 0, 0, 0, 2, 0, 4, 0, 0, 0, 2876, 0,
    300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931402, 4, 4, -1, 'Crimson Revenant Battleplate', 931402, 4, 4096, 0, 1, 0, 0, 5, 32, -1, 146, 70, 0, 0, 0, 0, 0, 0,
    0, 0, 1, 0, 14, 28, 4, 37, 7, 71, 12, 37, 37, 23, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1825, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0,
    -1, 0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9330, 165, 0, 0, 0, 0, 2, 0, 2, 0, 4, 0, 2868, 0,
    300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931403, 4, 4, -1, 'Crimson Revenant Gauntlets', 931403, 4, 4096, 0, 1, 0, 0, 10, 32, -1, 146, 70, 0, 0, 0, 0, 0, 0,
    0, 0, 1, 0, 4, 36, 7, 52, 12, 32, 13, 27, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1141, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1,
    0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9330, 55, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 2925, 0, 300,
    0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931404, 4, 4, -1, 'Crimson Revenant Legplates', 931404, 4, 4096, 0, 1, 0, 0, 7, 32, -1, 146, 70, 0, 0, 0, 0, 0, 0,
    0, 0, 1, 0, 4, 68, 7, 80, 12, 24, 14, 41, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1597, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1,
    0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9330, 120, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 2925, 0,
    300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931405, 4, 4, -1, 'Crimson Revenant Bracers', 931405, 4, 4096, 0, 1, 0, 0, 9, 32, -1, 154, 70, 0, 0, 0, 0, 0, 0, 0,
    0, 1, 0, 7, 51, 12, 21, 14, 18, 13, 18, 4, 19, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 841, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1,
    0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9330, 55, 0, 0, 0, 0, 8, 0, 0, 0, 0, 0, 2926, 0, 300,
    0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931406, 4, 4, -1, 'Crimson Revenant Girdle', 931406, 4, 4096, 0, 1, 0, 0, 6, 32, -1, 154, 70, 0, 0, 0, 0, 0, 0, 0,
    0, 1, 0, 7, 66, 12, 24, 37, 27, 13, 26, 4, 65, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1081, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1,
    0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9330, 55, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 2925, 0, 300,
    0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931407, 4, 4, -1, 'Crimson Revenant Greaves', 931407, 4, 4096, 0, 1, 0, 0, 8, 32, -1, 154, 70, 0, 0, 0, 0, 0, 0, 0,
    0, 1, 0, 7, 66, 12, 25, 37, 26, 13, 20, 14, 20, 4, 25, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1322, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0,
    -1, 0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9330, 75, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 2925, 0,
    300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931408, 4, 4, -1, 'Hoarfrost Reaper Helm', 931408, 4, 4096, 0, 1, 0, 0, 1, 32, -1, 146, 70, 0, 0, 0, 0, 0, 0, 0, 0,
    1, 0, 4, 74, 32, 33, 7, 54, 31, 17, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1483, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0,
    0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9331, 100, 0, 0, 0, 0, 1, 0, 2, 0, 0, 0, 2927, 0, 300, 0,
    0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931409, 4, 4, -1, 'Hoarfrost Reaper Pauldrons', 931409, 4, 4096, 0, 1, 0, 0, 3, 32, -1, 146, 70, 0, 0, 0, 0, 0, 0,
    0, 0, 1, 0, 4, 50, 32, 27, 7, 34, 36, 12, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1369, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1,
    0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9331, 100, 0, 0, 0, 0, 4, 0, 8, 0, 0, 0, 2887, 0,
    300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931410, 4, 4, -1, 'Hoarfrost Reaper Battleplate', 931410, 4, 4096, 0, 1, 0, 0, 5, 32, -1, 146, 70, 0, 0, 0, 0, 0, 0,
    0, 0, 1, 0, 4, 69, 32, 21, 7, 54, 31, 13, 37, 15, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1825, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0,
    -1, 0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9331, 165, 0, 0, 0, 0, 2, 0, 8, 0, 8, 0, 2952, 0,
    300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931411, 4, 4, -1, 'Hoarfrost Reaper Gauntlets', 931411, 4, 4096, 0, 1, 0, 0, 10, 32, -1, 146, 70, 0, 0, 0, 0, 0, 0,
    0, 0, 1, 0, 4, 48, 32, 22, 7, 49, 36, 13, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1141, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1,
    0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9331, 55, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 2902, 0, 300,
    0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931412, 4, 4, -1, 'Hoarfrost Reaper Legplates', 931412, 4, 4096, 0, 1, 0, 0, 7, 32, -1, 146, 70, 0, 0, 0, 0, 0, 0,
    0, 0, 1, 0, 4, 69, 32, 29, 7, 55, 31, 13, 36, 14, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1597, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0,
    -1, 0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9331, 120, 0, 0, 0, 0, 8, 0, 0, 0, 0, 0, 3015, 0,
    300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931413, 4, 4, -1, 'Hoarfrost Reaper Bracers', 931413, 4, 4096, 0, 1, 0, 0, 9, 32, -1, 154, 70, 0, 0, 0, 0, 0, 0, 0,
    0, 1, 0, 4, 34, 32, 30, 31, 16, 37, 20, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 841, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0,
    0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9331, 55, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 2925, 0, 300, 0,
    0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931414, 4, 4, -1, 'Hoarfrost Reaper Girdle', 931414, 4, 4096, 0, 1, 0, 0, 6, 32, -1, 154, 70, 0, 0, 0, 0, 0, 0, 0,
    0, 1, 0, 4, 43, 37, 26, 32, 28, 36, 26, 7, 18, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1081, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1,
    0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9331, 55, 0, 0, 0, 0, 4, 0, 0, 0, 0, 0, 3015, 0, 300,
    0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931415, 4, 4, -1, 'Hoarfrost Reaper Greaves', 931415, 4, 4096, 0, 1, 0, 0, 8, 32, -1, 154, 70, 0, 0, 0, 0, 0, 0, 0,
    0, 1, 0, 4, 44, 32, 22, 31, 25, 36, 30, 7, 21, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1322, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1,
    0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9331, 75, 0, 0, 0, 0, 4, 0, 0, 0, 0, 0, 3015, 0, 300,
    0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931416, 4, 4, -1, 'Viridian Harbinger Helm', 931416, 4, 4096, 0, 1, 0, 0, 1, 32, -1, 146, 70, 0, 0, 0, 0, 0, 0, 0,
    0, 1, 0, 4, 74, 32, 22, 7, 54, 36, 28, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1483, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0,
    0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9332, 100, 0, 0, 0, 0, 1, 0, 2, 0, 0, 0, 2927, 0, 300,
    0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931417, 4, 4, -1, 'Viridian Harbinger Pauldrons', 931417, 4, 4096, 0, 1, 0, 0, 3, 32, -1, 146, 70, 0, 0, 0, 0, 0, 0,
    0, 0, 1, 0, 4, 50, 32, 18, 7, 34, 36, 21, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1369, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1,
    0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9332, 100, 0, 0, 0, 0, 4, 0, 8, 0, 0, 0, 2887, 0,
    300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931418, 4, 4, -1, 'Viridian Harbinger Battleplate', 931418, 4, 4096, 0, 1, 0, 0, 5, 32, -1, 146, 70, 0, 0, 0, 0, 0,
    0, 0, 0, 1, 0, 4, 69, 32, 14, 7, 54, 31, 13, 36, 22, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1825,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1,
    0, -1, 0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9332, 165, 0, 0, 0, 0, 2, 0, 8, 0, 8, 0, 2952,
    0, 300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931419, 4, 4, -1, 'Viridian Harbinger Gauntlets', 931419, 4, 4096, 0, 1, 0, 0, 10, 32, -1, 146, 70, 0, 0, 0, 0, 0,
    0, 0, 0, 1, 0, 4, 48, 32, 15, 7, 49, 36, 20, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1141, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0,
    -1, 0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9332, 55, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 2902, 0,
    300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931420, 4, 4, -1, 'Viridian Harbinger Legplates', 931420, 4, 4096, 0, 1, 0, 0, 7, 32, -1, 146, 70, 0, 0, 0, 0, 0, 0,
    0, 0, 1, 0, 4, 69, 32, 20, 7, 55, 31, 13, 36, 23, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1597, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0,
    -1, 0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9332, 120, 0, 0, 0, 0, 8, 0, 0, 0, 0, 0, 3015, 0,
    300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931421, 4, 4, -1, 'Viridian Harbinger Bracers', 931421, 4, 4096, 0, 1, 0, 0, 9, 32, -1, 154, 70, 0, 0, 0, 0, 0, 0,
    0, 0, 1, 0, 4, 34, 32, 20, 31, 16, 36, 30, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 841, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1,
    0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9332, 55, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 2925, 0, 300,
    0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931422, 4, 4, -1, 'Viridian Harbinger Girdle', 931422, 4, 4096, 0, 1, 0, 0, 6, 32, -1, 154, 70, 0, 0, 0, 0, 0, 0, 0,
    0, 1, 0, 4, 43, 37, 26, 32, 15, 36, 39, 7, 18, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1081, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1,
    0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9332, 55, 0, 0, 0, 0, 4, 0, 0, 0, 0, 0, 3015, 0, 300,
    0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(931423, 4, 4, -1, 'Viridian Harbinger Greaves', 931423, 4, 4096, 0, 1, 0, 0, 8, 32, -1, 154, 70, 0, 0, 0, 0, 0, 0,
    0, 0, 1, 0, 4, 44, 32, 10, 31, 25, 36, 42, 7, 21, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1322, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0,
    -1, 0, 0, 0, 0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 9332, 75, 0, 0, 0, 0, 4, 0, 0, 0, 0, 0, 3015, 0,
    300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340);
DELETE FROM `_dk6_guard` WHERE `id`=2;
INSERT INTO `_dk6_guard` (`id`)
SELECT 1 WHERE EXISTS (SELECT 1 FROM `item_template` AS `a` LEFT JOIN `_dk6_item_template` AS `b` ON
    `a`.`entry`=`b`.`entry`
WHERE `a`.`entry` BETWEEN 931400 AND 931423 AND (`b`.`entry` IS NULL OR NOT (`a`.`entry` <=> `b`.`entry` AND
    `a`.`class` <=> `b`.`class` AND `a`.`subclass` <=> `b`.`subclass` AND `a`.`SoundOverrideSubclass` <=>
    `b`.`SoundOverrideSubclass` AND `a`.`name` <=> `b`.`name` AND `a`.`displayid` <=> `b`.`displayid` AND
    `a`.`Quality` <=> `b`.`Quality` AND `a`.`Flags` <=> `b`.`Flags` AND `a`.`FlagsExtra` <=> `b`.`FlagsExtra` AND
    `a`.`BuyCount` <=> `b`.`BuyCount` AND `a`.`BuyPrice` <=> `b`.`BuyPrice` AND `a`.`SellPrice` <=> `b`.`SellPrice`
    AND `a`.`InventoryType` <=> `b`.`InventoryType` AND `a`.`AllowableClass` <=> `b`.`AllowableClass` AND
    `a`.`AllowableRace` <=> `b`.`AllowableRace` AND `a`.`ItemLevel` <=> `b`.`ItemLevel` AND `a`.`RequiredLevel` <=>
    `b`.`RequiredLevel` AND `a`.`RequiredSkill` <=> `b`.`RequiredSkill` AND `a`.`RequiredSkillRank` <=>
    `b`.`RequiredSkillRank` AND `a`.`requiredspell` <=> `b`.`requiredspell` AND `a`.`requiredhonorrank` <=>
    `b`.`requiredhonorrank` AND `a`.`RequiredCityRank` <=> `b`.`RequiredCityRank` AND `a`.`RequiredReputationFaction`
    <=> `b`.`RequiredReputationFaction` AND `a`.`RequiredReputationRank` <=> `b`.`RequiredReputationRank` AND
    `a`.`maxcount` <=> `b`.`maxcount` AND `a`.`stackable` <=> `b`.`stackable` AND `a`.`ContainerSlots` <=>
    `b`.`ContainerSlots` AND `a`.`stat_type1` <=> `b`.`stat_type1` AND `a`.`stat_value1` <=> `b`.`stat_value1` AND
    `a`.`stat_type2` <=> `b`.`stat_type2` AND `a`.`stat_value2` <=> `b`.`stat_value2` AND `a`.`stat_type3` <=>
    `b`.`stat_type3` AND `a`.`stat_value3` <=> `b`.`stat_value3` AND `a`.`stat_type4` <=> `b`.`stat_type4` AND
    `a`.`stat_value4` <=> `b`.`stat_value4` AND `a`.`stat_type5` <=> `b`.`stat_type5` AND `a`.`stat_value5` <=>
    `b`.`stat_value5` AND `a`.`stat_type6` <=> `b`.`stat_type6` AND `a`.`stat_value6` <=> `b`.`stat_value6` AND
    `a`.`stat_type7` <=> `b`.`stat_type7` AND `a`.`stat_value7` <=> `b`.`stat_value7` AND `a`.`stat_type8` <=>
    `b`.`stat_type8` AND `a`.`stat_value8` <=> `b`.`stat_value8` AND `a`.`stat_type9` <=> `b`.`stat_type9` AND
    `a`.`stat_value9` <=> `b`.`stat_value9` AND `a`.`stat_type10` <=> `b`.`stat_type10` AND `a`.`stat_value10` <=>
    `b`.`stat_value10` AND `a`.`ScalingStatDistribution` <=> `b`.`ScalingStatDistribution` AND `a`.`ScalingStatValue`
    <=> `b`.`ScalingStatValue` AND `a`.`dmg_min1` <=> `b`.`dmg_min1` AND `a`.`dmg_max1` <=> `b`.`dmg_max1` AND
    `a`.`dmg_type1` <=> `b`.`dmg_type1` AND `a`.`dmg_min2` <=> `b`.`dmg_min2` AND `a`.`dmg_max2` <=> `b`.`dmg_max2`
    AND `a`.`dmg_type2` <=> `b`.`dmg_type2` AND `a`.`armor` <=> `b`.`armor` AND `a`.`holy_res` <=> `b`.`holy_res` AND
    `a`.`fire_res` <=> `b`.`fire_res` AND `a`.`nature_res` <=> `b`.`nature_res` AND `a`.`frost_res` <=>
    `b`.`frost_res` AND `a`.`shadow_res` <=> `b`.`shadow_res` AND `a`.`arcane_res` <=> `b`.`arcane_res` AND
    `a`.`delay` <=> `b`.`delay` AND `a`.`ammo_type` <=> `b`.`ammo_type` AND `a`.`RangedModRange` <=>
    `b`.`RangedModRange` AND `a`.`spellid_1` <=> `b`.`spellid_1` AND `a`.`spelltrigger_1` <=> `b`.`spelltrigger_1`
    AND `a`.`spellcharges_1` <=> `b`.`spellcharges_1` AND `a`.`spellppmRate_1` <=> `b`.`spellppmRate_1` AND
    `a`.`spellcooldown_1` <=> `b`.`spellcooldown_1` AND `a`.`spellcategory_1` <=> `b`.`spellcategory_1` AND
    `a`.`spellcategorycooldown_1` <=> `b`.`spellcategorycooldown_1` AND `a`.`spellid_2` <=> `b`.`spellid_2` AND
    `a`.`spelltrigger_2` <=> `b`.`spelltrigger_2` AND `a`.`spellcharges_2` <=> `b`.`spellcharges_2` AND
    `a`.`spellppmRate_2` <=> `b`.`spellppmRate_2` AND `a`.`spellcooldown_2` <=> `b`.`spellcooldown_2` AND
    `a`.`spellcategory_2` <=> `b`.`spellcategory_2` AND `a`.`spellcategorycooldown_2` <=>
    `b`.`spellcategorycooldown_2` AND `a`.`spellid_3` <=> `b`.`spellid_3` AND `a`.`spelltrigger_3` <=>
    `b`.`spelltrigger_3` AND `a`.`spellcharges_3` <=> `b`.`spellcharges_3` AND `a`.`spellppmRate_3` <=>
    `b`.`spellppmRate_3` AND `a`.`spellcooldown_3` <=> `b`.`spellcooldown_3` AND `a`.`spellcategory_3` <=>
    `b`.`spellcategory_3` AND `a`.`spellcategorycooldown_3` <=> `b`.`spellcategorycooldown_3` AND `a`.`spellid_4` <=>
    `b`.`spellid_4` AND `a`.`spelltrigger_4` <=> `b`.`spelltrigger_4` AND `a`.`spellcharges_4` <=>
    `b`.`spellcharges_4` AND `a`.`spellppmRate_4` <=> `b`.`spellppmRate_4` AND `a`.`spellcooldown_4` <=>
    `b`.`spellcooldown_4` AND `a`.`spellcategory_4` <=> `b`.`spellcategory_4` AND `a`.`spellcategorycooldown_4` <=>
    `b`.`spellcategorycooldown_4` AND `a`.`spellid_5` <=> `b`.`spellid_5` AND `a`.`spelltrigger_5` <=>
    `b`.`spelltrigger_5` AND `a`.`spellcharges_5` <=> `b`.`spellcharges_5` AND `a`.`spellppmRate_5` <=>
    `b`.`spellppmRate_5` AND `a`.`spellcooldown_5` <=> `b`.`spellcooldown_5` AND `a`.`spellcategory_5` <=>
    `b`.`spellcategory_5` AND `a`.`spellcategorycooldown_5` <=> `b`.`spellcategorycooldown_5` AND `a`.`bonding` <=>
    `b`.`bonding` AND `a`.`description` <=> `b`.`description` AND `a`.`PageText` <=> `b`.`PageText` AND
    `a`.`LanguageID` <=> `b`.`LanguageID` AND `a`.`PageMaterial` <=> `b`.`PageMaterial` AND `a`.`startquest` <=>
    `b`.`startquest` AND `a`.`lockid` <=> `b`.`lockid` AND `a`.`Material` <=> `b`.`Material` AND `a`.`sheath` <=>
    `b`.`sheath` AND `a`.`RandomProperty` <=> `b`.`RandomProperty` AND `a`.`RandomSuffix` <=> `b`.`RandomSuffix` AND
    `a`.`block` <=> `b`.`block` AND `a`.`itemset` <=> `b`.`itemset` AND `a`.`MaxDurability` <=> `b`.`MaxDurability`
    AND `a`.`area` <=> `b`.`area` AND `a`.`Map` <=> `b`.`Map` AND `a`.`BagFamily` <=> `b`.`BagFamily` AND
    `a`.`TotemCategory` <=> `b`.`TotemCategory` AND `a`.`socketColor_1` <=> `b`.`socketColor_1` AND
    `a`.`socketContent_1` <=> `b`.`socketContent_1` AND `a`.`socketColor_2` <=> `b`.`socketColor_2` AND
    `a`.`socketContent_2` <=> `b`.`socketContent_2` AND `a`.`socketColor_3` <=> `b`.`socketColor_3` AND
    `a`.`socketContent_3` <=> `b`.`socketContent_3` AND `a`.`socketBonus` <=> `b`.`socketBonus` AND
    `a`.`GemProperties` <=> `b`.`GemProperties` AND `a`.`RequiredDisenchantSkill` <=> `b`.`RequiredDisenchantSkill`
    AND `a`.`ArmorDamageModifier` <=> `b`.`ArmorDamageModifier` AND `a`.`duration` <=> `b`.`duration` AND
    `a`.`ItemLimitCategory` <=> `b`.`ItemLimitCategory` AND `a`.`HolidayId` <=> `b`.`HolidayId` AND `a`.`ScriptName`
    <=> `b`.`ScriptName` AND `a`.`DisenchantID` <=> `b`.`DisenchantID` AND `a`.`FoodType` <=> `b`.`FoodType` AND
    `a`.`minMoneyLoot` <=> `b`.`minMoneyLoot` AND `a`.`maxMoneyLoot` <=> `b`.`maxMoneyLoot` AND `a`.`flagsCustom` <=>
    `b`.`flagsCustom` AND `a`.`VerifiedBuild` <=> `b`.`VerifiedBuild`)));
DROP TEMPORARY TABLE IF EXISTS `_dk6_creature_template`;
CREATE TEMPORARY TABLE `_dk6_creature_template` LIKE `creature_template`;
DELETE FROM `_dk6_creature_template`;
INSERT INTO `_dk6_creature_template` (`entry`, `difficulty_entry_1`, `difficulty_entry_2`, `difficulty_entry_3`,
    `KillCredit1`, `KillCredit2`, `name`, `subname`, `IconName`, `gossip_menu_id`, `minlevel`, `maxlevel`, `exp`,
    `faction`, `npcflag`, `speed_walk`, `speed_run`, `speed_swim`, `speed_flight`, `detection_range`, `rank`,
    `dmgschool`, `DamageModifier`, `BaseAttackTime`, `RangeAttackTime`, `BaseVariance`, `RangeVariance`,
    `unit_class`, `unit_flags`, `unit_flags2`, `dynamicflags`, `family`, `type`, `type_flags`, `lootid`,
    `pickpocketloot`, `skinloot`, `PetSpellDataId`, `VehicleId`, `mingold`, `maxgold`, `AIName`, `MovementType`,
    `HoverHeight`, `HealthModifier`, `ManaModifier`, `ArmorModifier`, `ExperienceModifier`, `RacialLeader`,
    `movementId`, `RegenHealth`, `CreatureImmunitiesId`, `flags_extra`, `ScriptName`, `VerifiedBuild`) VALUES
(931490, 0, 0, 0, 0, 0, 'Veyra Dawnforged', 'Tier 6 Armorer', '', 0, 70, 70, 1, 35, 128, 1.0, 1.14286, 1.0, 1.0,
    20.0, 1, 0, 1.0, 2000, 2000, 1.0, 1.0, 1, 0, 0, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 100.0, 8.0, 1.0,
    1.0, 0, 0, 1, 0, 0, '', 12340);
DELETE FROM `_dk6_guard` WHERE `id`=2;
INSERT INTO `_dk6_guard` (`id`)
SELECT 1 WHERE EXISTS (SELECT 1 FROM `creature_template` AS `a` LEFT JOIN `_dk6_creature_template` AS `b` ON
    `a`.`entry`=`b`.`entry`
WHERE `a`.`entry`=931490 AND (`b`.`entry` IS NULL OR NOT (`a`.`entry` <=> `b`.`entry` AND `a`.`difficulty_entry_1`
    <=> `b`.`difficulty_entry_1` AND `a`.`difficulty_entry_2` <=> `b`.`difficulty_entry_2` AND
    `a`.`difficulty_entry_3` <=> `b`.`difficulty_entry_3` AND `a`.`KillCredit1` <=> `b`.`KillCredit1` AND
    `a`.`KillCredit2` <=> `b`.`KillCredit2` AND `a`.`name` <=> `b`.`name` AND `a`.`subname` <=> `b`.`subname` AND
    `a`.`IconName` <=> `b`.`IconName` AND `a`.`gossip_menu_id` <=> `b`.`gossip_menu_id` AND `a`.`minlevel` <=>
    `b`.`minlevel` AND `a`.`maxlevel` <=> `b`.`maxlevel` AND `a`.`exp` <=> `b`.`exp` AND `a`.`faction` <=>
    `b`.`faction` AND `a`.`npcflag` <=> `b`.`npcflag` AND `a`.`speed_walk` <=> `b`.`speed_walk` AND `a`.`speed_run`
    <=> `b`.`speed_run` AND `a`.`speed_swim` <=> `b`.`speed_swim` AND `a`.`speed_flight` <=> `b`.`speed_flight` AND
    `a`.`detection_range` <=> `b`.`detection_range` AND `a`.`rank` <=> `b`.`rank` AND `a`.`dmgschool` <=>
    `b`.`dmgschool` AND `a`.`DamageModifier` <=> `b`.`DamageModifier` AND `a`.`BaseAttackTime` <=>
    `b`.`BaseAttackTime` AND `a`.`RangeAttackTime` <=> `b`.`RangeAttackTime` AND `a`.`BaseVariance` <=>
    `b`.`BaseVariance` AND `a`.`RangeVariance` <=> `b`.`RangeVariance` AND `a`.`unit_class` <=> `b`.`unit_class` AND
    `a`.`unit_flags` <=> `b`.`unit_flags` AND `a`.`unit_flags2` <=> `b`.`unit_flags2` AND `a`.`dynamicflags` <=>
    `b`.`dynamicflags` AND `a`.`family` <=> `b`.`family` AND `a`.`type` <=> `b`.`type` AND `a`.`type_flags` <=>
    `b`.`type_flags` AND `a`.`lootid` <=> `b`.`lootid` AND `a`.`pickpocketloot` <=> `b`.`pickpocketloot` AND
    `a`.`skinloot` <=> `b`.`skinloot` AND `a`.`PetSpellDataId` <=> `b`.`PetSpellDataId` AND `a`.`VehicleId` <=>
    `b`.`VehicleId` AND `a`.`mingold` <=> `b`.`mingold` AND `a`.`maxgold` <=> `b`.`maxgold` AND `a`.`AIName` <=>
    `b`.`AIName` AND `a`.`MovementType` <=> `b`.`MovementType` AND `a`.`HoverHeight` <=> `b`.`HoverHeight` AND
    `a`.`HealthModifier` <=> `b`.`HealthModifier` AND `a`.`ManaModifier` <=> `b`.`ManaModifier` AND
    `a`.`ArmorModifier` <=> `b`.`ArmorModifier` AND `a`.`ExperienceModifier` <=> `b`.`ExperienceModifier` AND
    `a`.`RacialLeader` <=> `b`.`RacialLeader` AND `a`.`movementId` <=> `b`.`movementId` AND `a`.`RegenHealth` <=>
    `b`.`RegenHealth` AND `a`.`CreatureImmunitiesId` <=> `b`.`CreatureImmunitiesId` AND `a`.`flags_extra` <=>
    `b`.`flags_extra` AND `a`.`ScriptName` <=> `b`.`ScriptName` AND `a`.`VerifiedBuild` <=> `b`.`VerifiedBuild`)));
DROP TEMPORARY TABLE IF EXISTS `_dk6_creature_template_model`;
CREATE TEMPORARY TABLE `_dk6_creature_template_model` LIKE `creature_template_model`;
DELETE FROM `_dk6_creature_template_model`;
INSERT INTO `_dk6_creature_template_model` (`CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`, `Probability`,
    `VerifiedBuild`) VALUES
(931490, 0, 960261, 1.0, 1.0, 12340);
DELETE FROM `_dk6_guard` WHERE `id`=2;
INSERT INTO `_dk6_guard` (`id`)
SELECT 1 WHERE EXISTS (SELECT 1 FROM `creature_template_model` AS `a` LEFT JOIN `_dk6_creature_template_model` AS `b`
    ON `a`.`CreatureID`=`b`.`CreatureID` AND `a`.`Idx`=`b`.`Idx`
WHERE `a`.`CreatureID`=931490 AND (`b`.`CreatureID` IS NULL OR NOT (`a`.`CreatureID` <=> `b`.`CreatureID` AND
    `a`.`Idx` <=> `b`.`Idx` AND `a`.`CreatureDisplayID` <=> `b`.`CreatureDisplayID` AND `a`.`DisplayScale` <=>
    `b`.`DisplayScale` AND `a`.`Probability` <=> `b`.`Probability` AND `a`.`VerifiedBuild` <=> `b`.`VerifiedBuild`)));
DROP TEMPORARY TABLE IF EXISTS `_dk6_creature`;
CREATE TEMPORARY TABLE `_dk6_creature` LIKE `creature`;
DELETE FROM `_dk6_creature`;
INSERT INTO `_dk6_creature` (`guid`, `id`, `map`, `zoneId`, `areaId`, `spawnMask`, `phaseMask`, `equipment_id`,
    `position_x`, `position_y`, `position_z`, `orientation`, `spawntimesecs`, `wander_distance`, `currentwaypoint`,
    `curhealth`, `curmana`, `MovementType`, `npcflag`, `unit_flags`, `dynamicflags`, `ScriptName`, `VerifiedBuild`,
    `CreateObject`, `Comment`) VALUES
(931490, 931490, 530, 4080, 4094, 1, 524288, 0, 12559.090730489224, -6780.327307855481, 15.018467222908969,
    0.0698132, 120, 0.0, 0, 1, 0, 0, 0, 0, 0, '', 12340, 0,
    'DK Tier 6 armorer - female Eredar in helmet-free Onslaught armor');
DELETE FROM `_dk6_guard` WHERE `id`=2;
INSERT INTO `_dk6_guard` (`id`)
SELECT 1 WHERE EXISTS (SELECT 1 FROM `creature` AS `a` LEFT JOIN `_dk6_creature` AS `b` ON `a`.`guid`=`b`.`guid`
WHERE (`a`.`guid`=931490 OR `a`.`id`=931490) AND (`b`.`guid` IS NULL OR NOT (`a`.`guid` <=> `b`.`guid` AND `a`.`id`
    <=> `b`.`id` AND `a`.`map` <=> `b`.`map` AND `a`.`zoneId` <=> `b`.`zoneId` AND `a`.`areaId` <=> `b`.`areaId` AND
    `a`.`spawnMask` <=> `b`.`spawnMask` AND `a`.`phaseMask` <=> `b`.`phaseMask` AND `a`.`equipment_id` <=>
    `b`.`equipment_id` AND `a`.`position_x` <=> `b`.`position_x` AND `a`.`position_y` <=> `b`.`position_y` AND
    `a`.`position_z` <=> `b`.`position_z` AND `a`.`orientation` <=> `b`.`orientation` AND `a`.`spawntimesecs` <=>
    `b`.`spawntimesecs` AND `a`.`wander_distance` <=> `b`.`wander_distance` AND `a`.`currentwaypoint` <=>
    `b`.`currentwaypoint` AND `a`.`curhealth` <=> `b`.`curhealth` AND `a`.`curmana` <=> `b`.`curmana` AND
    `a`.`MovementType` <=> `b`.`MovementType` AND `a`.`npcflag` <=> `b`.`npcflag` AND `a`.`unit_flags` <=>
    `b`.`unit_flags` AND `a`.`dynamicflags` <=> `b`.`dynamicflags` AND `a`.`ScriptName` <=> `b`.`ScriptName` AND
    `a`.`VerifiedBuild` <=> `b`.`VerifiedBuild` AND `a`.`CreateObject` <=> `b`.`CreateObject` AND `a`.`Comment` <=>
    `b`.`Comment`)));
DROP TEMPORARY TABLE IF EXISTS `_dk6_mod_dress_npc_outfit`;
CREATE TEMPORARY TABLE `_dk6_mod_dress_npc_outfit` LIKE `mod_dress_npc_outfit`;
DELETE FROM `_dk6_mod_dress_npc_outfit`;
INSERT INTO `_dk6_mod_dress_npc_outfit` (`entry`, `race`, `gender`, `skin`, `face`, `hair`, `haircolor`,
    `facialhair`, `head`, `shoulders`, `body`, `chest`, `waist`, `legs`, `feet`, `wrists`, `hands`, `back`, `tabard`)
    VALUES
(931490, 26, 1, 10, 0, 0, 0, 0, 0, 45661, 0, 45658, 45299, 45660, 45287, 45289, 45659, 0, 0);
DELETE FROM `_dk6_guard` WHERE `id`=2;
INSERT INTO `_dk6_guard` (`id`)
SELECT 1 WHERE EXISTS (SELECT 1 FROM `mod_dress_npc_outfit` AS `a` LEFT JOIN `_dk6_mod_dress_npc_outfit` AS `b` ON
    `a`.`entry`=`b`.`entry`
WHERE `a`.`entry`=931490 AND (`b`.`entry` IS NULL OR NOT (`a`.`entry` <=> `b`.`entry` AND `a`.`race` <=> `b`.`race`
    AND `a`.`gender` <=> `b`.`gender` AND `a`.`skin` <=> `b`.`skin` AND `a`.`face` <=> `b`.`face` AND `a`.`hair` <=>
    `b`.`hair` AND `a`.`haircolor` <=> `b`.`haircolor` AND `a`.`facialhair` <=> `b`.`facialhair` AND `a`.`head` <=>
    `b`.`head` AND `a`.`shoulders` <=> `b`.`shoulders` AND `a`.`body` <=> `b`.`body` AND `a`.`chest` <=> `b`.`chest`
    AND `a`.`waist` <=> `b`.`waist` AND `a`.`legs` <=> `b`.`legs` AND `a`.`feet` <=> `b`.`feet` AND `a`.`wrists` <=>
    `b`.`wrists` AND `a`.`hands` <=> `b`.`hands` AND `a`.`back` <=> `b`.`back` AND `a`.`tabard` <=> `b`.`tabard`)));
DROP TEMPORARY TABLE IF EXISTS `_dk6_npc_vendor`;
CREATE TEMPORARY TABLE `_dk6_npc_vendor` LIKE `npc_vendor`;
DELETE FROM `_dk6_npc_vendor`;
INSERT INTO `_dk6_npc_vendor` (`entry`, `slot`, `item`, `maxcount`, `incrtime`, `ExtendedCost`, `VerifiedBuild`)
    VALUES
(23381, 0, 931400, 0, 0, 1521, 12340),
(931490, 0, 931400, 0, 0, 1521, 12340),
(23381, 0, 931401, 0, 0, 1524, 12340),
(931490, 0, 931401, 0, 0, 1524, 12340),
(23381, 0, 931402, 0, 0, 1522, 12340),
(931490, 0, 931402, 0, 0, 1522, 12340),
(23381, 0, 931403, 0, 0, 1520, 12340),
(931490, 0, 931403, 0, 0, 1520, 12340),
(23381, 0, 931404, 0, 0, 1523, 12340),
(931490, 0, 931404, 0, 0, 1523, 12340),
(25976, 0, 931405, 0, 0, 2321, 12340),
(931490, 0, 931405, 0, 0, 2321, 12340),
(25976, 0, 931406, 0, 0, 2325, 12340),
(931490, 0, 931406, 0, 0, 2325, 12340),
(25976, 0, 931407, 0, 0, 2327, 12340),
(931490, 0, 931407, 0, 0, 2327, 12340),
(23381, 0, 931408, 0, 0, 1521, 12340),
(931490, 0, 931408, 0, 0, 1521, 12340),
(23381, 0, 931409, 0, 0, 1524, 12340),
(931490, 0, 931409, 0, 0, 1524, 12340),
(23381, 0, 931410, 0, 0, 1522, 12340),
(931490, 0, 931410, 0, 0, 1522, 12340),
(23381, 0, 931411, 0, 0, 1520, 12340),
(931490, 0, 931411, 0, 0, 1520, 12340),
(23381, 0, 931412, 0, 0, 1523, 12340),
(931490, 0, 931412, 0, 0, 1523, 12340),
(25976, 0, 931413, 0, 0, 2321, 12340),
(931490, 0, 931413, 0, 0, 2321, 12340),
(25976, 0, 931414, 0, 0, 2325, 12340),
(931490, 0, 931414, 0, 0, 2325, 12340),
(25976, 0, 931415, 0, 0, 2327, 12340),
(931490, 0, 931415, 0, 0, 2327, 12340),
(23381, 0, 931416, 0, 0, 1521, 12340),
(931490, 0, 931416, 0, 0, 1521, 12340),
(23381, 0, 931417, 0, 0, 1524, 12340),
(931490, 0, 931417, 0, 0, 1524, 12340),
(23381, 0, 931418, 0, 0, 1522, 12340),
(931490, 0, 931418, 0, 0, 1522, 12340),
(23381, 0, 931419, 0, 0, 1520, 12340),
(931490, 0, 931419, 0, 0, 1520, 12340),
(23381, 0, 931420, 0, 0, 1523, 12340),
(931490, 0, 931420, 0, 0, 1523, 12340),
(25976, 0, 931421, 0, 0, 2321, 12340),
(931490, 0, 931421, 0, 0, 2321, 12340),
(25976, 0, 931422, 0, 0, 2325, 12340),
(931490, 0, 931422, 0, 0, 2325, 12340),
(25976, 0, 931423, 0, 0, 2327, 12340),
(931490, 0, 931423, 0, 0, 2327, 12340),
(931490, 0, 34562, 0, 0, 2326, NULL),
(931490, 0, 34563, 0, 0, 2326, NULL),
(931490, 0, 34564, 0, 0, 2326, NULL),
(931490, 0, 34565, 0, 0, 2328, NULL),
(931490, 0, 34566, 0, 0, 2328, NULL),
(931490, 0, 34567, 0, 0, 2328, NULL),
(931490, 0, 34568, 0, 0, 2328, NULL),
(931490, 0, 34569, 0, 0, 2328, NULL),
(931490, 0, 34570, 0, 0, 2328, NULL),
(931490, 0, 34571, 0, 0, 2327, NULL),
(931490, 0, 34572, 0, 0, 2327, NULL),
(931490, 0, 34573, 0, 0, 2327, NULL),
(931490, 0, 34574, 0, 0, 2327, NULL),
(931490, 0, 34575, 0, 0, 2327, NULL);
DELETE FROM `_dk6_guard` WHERE `id`=2;
INSERT INTO `_dk6_guard` (`id`)
SELECT 1 WHERE EXISTS (SELECT 1 FROM `npc_vendor` AS `a` LEFT JOIN `_dk6_npc_vendor` AS `b` ON
    `a`.`entry`=`b`.`entry` AND `a`.`item`=`b`.`item` AND `a`.`ExtendedCost`=`b`.`ExtendedCost`
WHERE (`a`.`item` BETWEEN 931400 AND 931423 OR `a`.`entry`=931490) AND (`b`.`entry` IS NULL OR NOT (`a`.`entry` <=>
    `b`.`entry` AND `a`.`slot` <=> `b`.`slot` AND `a`.`item` <=> `b`.`item` AND `a`.`maxcount` <=> `b`.`maxcount` AND
    `a`.`incrtime` <=> `b`.`incrtime` AND `a`.`ExtendedCost` <=> `b`.`ExtendedCost` AND `a`.`VerifiedBuild` <=>
    `b`.`VerifiedBuild`)));
DROP TEMPORARY TABLE IF EXISTS `_dk6_item_set_names`;
CREATE TEMPORARY TABLE `_dk6_item_set_names` LIKE `item_set_names`;
DELETE FROM `_dk6_item_set_names`;
INSERT INTO `_dk6_item_set_names` (`entry`, `name`, `InventoryType`, `VerifiedBuild`) VALUES
(931400, 'Crimson Revenant Helm', 1, 12340),
(931401, 'Crimson Revenant Pauldrons', 3, 12340),
(931402, 'Crimson Revenant Battleplate', 5, 12340),
(931403, 'Crimson Revenant Gauntlets', 10, 12340),
(931404, 'Crimson Revenant Legplates', 7, 12340),
(931405, 'Crimson Revenant Bracers', 9, 12340),
(931406, 'Crimson Revenant Girdle', 6, 12340),
(931407, 'Crimson Revenant Greaves', 8, 12340),
(931408, 'Hoarfrost Reaper Helm', 1, 12340),
(931409, 'Hoarfrost Reaper Pauldrons', 3, 12340),
(931410, 'Hoarfrost Reaper Battleplate', 5, 12340),
(931411, 'Hoarfrost Reaper Gauntlets', 10, 12340),
(931412, 'Hoarfrost Reaper Legplates', 7, 12340),
(931413, 'Hoarfrost Reaper Bracers', 9, 12340),
(931414, 'Hoarfrost Reaper Girdle', 6, 12340),
(931415, 'Hoarfrost Reaper Greaves', 8, 12340),
(931416, 'Viridian Harbinger Helm', 1, 12340),
(931417, 'Viridian Harbinger Pauldrons', 3, 12340),
(931418, 'Viridian Harbinger Battleplate', 5, 12340),
(931419, 'Viridian Harbinger Gauntlets', 10, 12340),
(931420, 'Viridian Harbinger Legplates', 7, 12340),
(931421, 'Viridian Harbinger Bracers', 9, 12340),
(931422, 'Viridian Harbinger Girdle', 6, 12340),
(931423, 'Viridian Harbinger Greaves', 8, 12340);
DELETE FROM `_dk6_guard` WHERE `id`=2;
INSERT INTO `_dk6_guard` (`id`)
SELECT 1 WHERE EXISTS (SELECT 1 FROM `item_set_names` AS `a` LEFT JOIN `_dk6_item_set_names` AS `b` ON
    `a`.`entry`=`b`.`entry`
WHERE `a`.`entry` BETWEEN 931400 AND 931423 AND (`b`.`entry` IS NULL OR NOT (`a`.`entry` <=> `b`.`entry` AND
    `a`.`name` <=> `b`.`name` AND `a`.`InventoryType` <=> `b`.`InventoryType` AND `a`.`VerifiedBuild` <=>
    `b`.`VerifiedBuild`)));
DROP TEMPORARY TABLE IF EXISTS `_dk6_spell_script_names`;
CREATE TEMPORARY TABLE `_dk6_spell_script_names` LIKE `spell_script_names`;
DELETE FROM `_dk6_spell_script_names`;
INSERT INTO `_dk6_spell_script_names` (`spell_id`, `ScriptName`) VALUES
(970350, 'spell_dk_tier6_set_bonus'),
(970352, 'spell_dk_tier6_set_bonus'),
(970353, 'spell_dk_tier6_set_bonus'),
(970354, 'spell_dk_tier6_set_bonus'),
(970355, 'spell_dk_tier6_set_bonus'),
(970351, 'spell_dk_tier6_deathless'),
(970363, 'spell_dk_tier6_whiteout'),
(970365, 'spell_dk_tier6_rot');
DELETE FROM `_dk6_guard` WHERE `id`=2;
INSERT INTO `_dk6_guard` (`id`)
SELECT 1 WHERE EXISTS (SELECT 1 FROM `spell_script_names` AS `a` LEFT JOIN `_dk6_spell_script_names` AS `b` ON
    `a`.`spell_id`=`b`.`spell_id` AND `a`.`ScriptName`=`b`.`ScriptName`
WHERE ABS(`a`.`spell_id`) BETWEEN 970350 AND 970366 AND (`b`.`spell_id` IS NULL OR NOT (`a`.`spell_id` <=>
    `b`.`spell_id` AND `a`.`ScriptName` <=> `b`.`ScriptName`)));
DROP TEMPORARY TABLE IF EXISTS `_dk6_spell_proc`;
CREATE TEMPORARY TABLE `_dk6_spell_proc` LIKE `spell_proc`;
DELETE FROM `_dk6_spell_proc`;
INSERT INTO `_dk6_spell_proc` (`SpellId`, `SchoolMask`, `SpellFamilyName`, `SpellFamilyMask0`, `SpellFamilyMask1`,
    `SpellFamilyMask2`, `ProcFlags`, `SpellTypeMask`, `SpellPhaseMask`, `HitMask`, `AttributesMask`,
    `DisableEffectsMask`, `ProcsPerMinute`, `Chance`, `Cooldown`, `Charges`) VALUES
(970350, 0, 15, 16, 0, 0, 16, 1, 2, 0, 0, 0, 0, 100, 6000, 0),
(970352, 0, 15, 0, 131076, 0, 16, 1, 2, 0, 0, 0, 0, 100, 0, 0),
(970353, 0, 15, 0, 131072, 0, 16, 1, 2, 2, 0, 0, 0, 100, 15000, 0),
(970354, 0, 15, 0, 134217728, 0, 16, 1, 2, 0, 0, 0, 0, 100, 0, 0),
(970355, 0, 15, 8192, 0, 0, 65536, 1, 2, 0, 2, 0, 0, 100, 4000, 0);
DELETE FROM `_dk6_guard` WHERE `id`=2;
INSERT INTO `_dk6_guard` (`id`)
SELECT 1 WHERE EXISTS (SELECT 1 FROM `spell_proc` AS `a` LEFT JOIN `_dk6_spell_proc` AS `b` ON
    `a`.`SpellId`=`b`.`SpellId`
WHERE ABS(`a`.`SpellId`) BETWEEN 970350 AND 970366 AND (`b`.`SpellId` IS NULL OR NOT (`a`.`SpellId` <=> `b`.`SpellId`
    AND `a`.`SchoolMask` <=> `b`.`SchoolMask` AND `a`.`SpellFamilyName` <=> `b`.`SpellFamilyName` AND
    `a`.`SpellFamilyMask0` <=> `b`.`SpellFamilyMask0` AND `a`.`SpellFamilyMask1` <=> `b`.`SpellFamilyMask1` AND
    `a`.`SpellFamilyMask2` <=> `b`.`SpellFamilyMask2` AND `a`.`ProcFlags` <=> `b`.`ProcFlags` AND `a`.`SpellTypeMask`
    <=> `b`.`SpellTypeMask` AND `a`.`SpellPhaseMask` <=> `b`.`SpellPhaseMask` AND `a`.`HitMask` <=> `b`.`HitMask` AND
    `a`.`AttributesMask` <=> `b`.`AttributesMask` AND `a`.`DisableEffectsMask` <=> `b`.`DisableEffectsMask` AND
    `a`.`ProcsPerMinute` <=> `b`.`ProcsPerMinute` AND `a`.`Chance` <=> `b`.`Chance` AND `a`.`Cooldown` <=>
    `b`.`Cooldown` AND `a`.`Charges` <=> `b`.`Charges`)));
DROP TEMPORARY TABLE IF EXISTS `_dk6_spell_bonus_data`;
CREATE TEMPORARY TABLE `_dk6_spell_bonus_data` LIKE `spell_bonus_data`;
DELETE FROM `_dk6_spell_bonus_data`;
INSERT INTO `_dk6_spell_bonus_data` (`entry`, `direct_bonus`, `dot_bonus`, `ap_bonus`, `ap_dot_bonus`, `comments`)
    VALUES
(970356, 0, 0, 0, 0, 'DK T6 - Crimson Court - scripted amount'),
(970357, 0, 0, 0, 0, 'DK T6 - Deathless Reign - scripted amount'),
(970364, 0, 0, 0, 0, 'DK T6 - Whiteout - scripted amount'),
(970365, 0, 0, 0, 0, 'DK T6 - Grave Rot - scripted amount'),
(970366, 0, 0, 0, 0, 'DK T6 - Contagion Crown - scripted amount');
DELETE FROM `_dk6_guard` WHERE `id`=2;
INSERT INTO `_dk6_guard` (`id`)
SELECT 1 WHERE EXISTS (SELECT 1 FROM `spell_bonus_data` AS `a` LEFT JOIN `_dk6_spell_bonus_data` AS `b` ON
    `a`.`entry`=`b`.`entry`
WHERE `a`.`entry` BETWEEN 970350 AND 970366 AND (`b`.`entry` IS NULL OR NOT (`a`.`entry` <=> `b`.`entry` AND
    `a`.`direct_bonus` <=> `b`.`direct_bonus` AND `a`.`dot_bonus` <=> `b`.`dot_bonus` AND `a`.`ap_bonus` <=>
    `b`.`ap_bonus` AND `a`.`ap_dot_bonus` <=> `b`.`ap_dot_bonus` AND `a`.`comments` <=> `b`.`comments`)));
DELETE FROM `_dk6_guard` WHERE `id`=2;
INSERT INTO `_dk6_guard` (`id`)
SELECT 1 WHERE EXISTS (SELECT 1 FROM `spell_dbc` WHERE `Id` BETWEEN 970350 AND 970366);
DELETE FROM `_dk6_guard` WHERE `id`=2;
INSERT INTO `_dk6_guard` (`id`)
SELECT 1 WHERE (SELECT COUNT(*) FROM `item_template` WHERE `entry` IN
    (31096,31102,31090,31093,31099,34852,34855,34858) AND (`AllowableClass` & 1160)=1160)<>8;
DELETE FROM `_dk6_guard` WHERE `id`=2;
INSERT INTO `_dk6_guard` (`id`)
SELECT 1 WHERE (SELECT COUNT(*) FROM `npc_vendor` WHERE `entry`=37527 AND `item` NOT IN
    (34562,34563,34564,34565,34566,34567,34568,34569,34570,34571,34572,34573,34574,34575))<>150;
DELETE FROM `_dk6_guard` WHERE `id`=2;
INSERT INTO `_dk6_guard` (`id`)
SELECT 1 WHERE (SELECT COUNT(*) FROM `npc_vendor` WHERE `entry` IN (37527,931490) AND `item` IN
    (34562,34563,34564,34565,34566,34567,34568,34569,34570,34571,34572,34573,34574,34575))<>14;
DELETE FROM `_dk6_guard` WHERE `id`=2;
INSERT INTO `_dk6_guard` (`id`)
SELECT 1 WHERE EXISTS (SELECT 1 FROM `npc_vendor` WHERE `entry` IN (37527,931490) AND `item` IN
    (34562,34563,34564,34565,34566,34567,34568,34569,34570,34571,34572,34573,34574,34575) GROUP BY `item` HAVING
    COUNT(*)<>1);
DELETE FROM `_dk6_guard` WHERE `id`=2;
INSERT INTO `_dk6_guard` (`id`)
SELECT 1 WHERE EXISTS (SELECT 1 FROM `npc_vendor` AS `a` LEFT JOIN `_dk6_npc_vendor` AS `b` ON `b`.`entry`=931490 AND
    `a`.`item`=`b`.`item` AND `a`.`ExtendedCost`=`b`.`ExtendedCost` WHERE `a`.`entry`=37527 AND `a`.`item` IN
    (34562,34563,34564,34565,34566,34567,34568,34569,34570,34571,34572,34573,34574,34575) AND (`b`.`item` IS NULL OR
    NOT (`a`.`slot` <=> `b`.`slot` AND `a`.`item` <=> `b`.`item` AND `a`.`maxcount` <=> `b`.`maxcount` AND
    `a`.`incrtime` <=> `b`.`incrtime` AND `a`.`ExtendedCost` <=> `b`.`ExtendedCost` AND `a`.`VerifiedBuild` <=>
    `b`.`VerifiedBuild`)));
DELETE FROM `npc_vendor` WHERE `entry`=37527 AND `item` IN
    (34562,34563,34564,34565,34566,34567,34568,34569,34570,34571,34572,34573,34574,34575);
DELETE FROM `item_template` WHERE `entry` BETWEEN 931400 AND 931423;
INSERT INTO `item_template` SELECT * FROM `_dk6_item_template`;
DELETE FROM `creature_template` WHERE `entry`=931490;
INSERT INTO `creature_template` SELECT * FROM `_dk6_creature_template`;
DELETE FROM `creature_template_model` WHERE `CreatureID`=931490;
INSERT INTO `creature_template_model` SELECT * FROM `_dk6_creature_template_model`;
DELETE FROM `creature` WHERE (`guid`=931490 OR `id`=931490);
INSERT INTO `creature` SELECT * FROM `_dk6_creature`;
DELETE FROM `mod_dress_npc_outfit` WHERE `entry`=931490;
INSERT INTO `mod_dress_npc_outfit` SELECT * FROM `_dk6_mod_dress_npc_outfit`;
DELETE FROM `npc_vendor` WHERE (`item` BETWEEN 931400 AND 931423 OR `entry`=931490);
INSERT INTO `npc_vendor` SELECT * FROM `_dk6_npc_vendor`;
DELETE FROM `item_set_names` WHERE `entry` BETWEEN 931400 AND 931423;
INSERT INTO `item_set_names` SELECT * FROM `_dk6_item_set_names`;
DELETE FROM `spell_script_names` WHERE ABS(`spell_id`) BETWEEN 970350 AND 970366;
INSERT INTO `spell_script_names` SELECT * FROM `_dk6_spell_script_names`;
DELETE FROM `spell_proc` WHERE ABS(`SpellId`) BETWEEN 970350 AND 970366;
INSERT INTO `spell_proc` SELECT * FROM `_dk6_spell_proc`;
DELETE FROM `spell_bonus_data` WHERE `entry` BETWEEN 970350 AND 970366;
INSERT INTO `spell_bonus_data` SELECT * FROM `_dk6_spell_bonus_data`;
UPDATE `item_template` SET `AllowableClass`=`AllowableClass` | 32 WHERE `entry` IN
    (31096,31102,31090,31093,31099,34852,34855,34858);
COMMIT;
