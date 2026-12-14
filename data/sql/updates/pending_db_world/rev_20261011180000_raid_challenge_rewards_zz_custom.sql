-- One additional, equally weighted hard-mode necklace roll on Vorath's corpse.
-- Existing normal loot and hard-mode achievements remain; titles require no defender casualties.
-- Item/Achievement DBC records are shipped separately. No spell overrides are introduced.
START TRANSACTION;
DELETE FROM `item_template` WHERE `entry` IN (901170,901171,901172,901173,902170,902171,902172,902173);
INSERT INTO `item_template` (
    `entry`, `class`, `subclass`, `SoundOverrideSubclass`, `name`, `displayid`, `Quality`, `Flags`, `FlagsExtra`,
    `BuyCount`, `BuyPrice`, `SellPrice`, `InventoryType`, `AllowableClass`, `AllowableRace`, `ItemLevel`,
    `RequiredLevel`, `RequiredSkill`, `RequiredSkillRank`, `requiredspell`, `requiredhonorrank`, `RequiredCityRank`,
    `RequiredReputationFaction`, `RequiredReputationRank`, `maxcount`, `stackable`, `ContainerSlots`, `stat_type1`,
    `stat_value1`, `stat_type2`, `stat_value2`, `stat_type3`, `stat_value3`, `stat_type4`, `stat_value4`,
    `stat_type5`, `stat_value5`, `stat_type6`, `stat_value6`, `stat_type7`, `stat_value7`, `stat_type8`,
    `stat_value8`, `stat_type9`, `stat_value9`, `stat_type10`, `stat_value10`, `ScalingStatDistribution`,
    `ScalingStatValue`, `dmg_min1`, `dmg_max1`, `dmg_type1`, `dmg_min2`, `dmg_max2`, `dmg_type2`, `armor`,
    `holy_res`, `fire_res`, `nature_res`, `frost_res`, `shadow_res`, `arcane_res`, `delay`, `ammo_type`,
    `RangedModRange`, `spellid_1`, `spelltrigger_1`, `spellcharges_1`, `spellppmRate_1`, `spellcooldown_1`,
    `spellcategory_1`, `spellcategorycooldown_1`, `spellid_2`, `spelltrigger_2`, `spellcharges_2`, `spellppmRate_2`,
    `spellcooldown_2`, `spellcategory_2`, `spellcategorycooldown_2`, `spellid_3`, `spelltrigger_3`,
    `spellcharges_3`, `spellppmRate_3`, `spellcooldown_3`, `spellcategory_3`, `spellcategorycooldown_3`,
    `spellid_4`, `spelltrigger_4`, `spellcharges_4`, `spellppmRate_4`, `spellcooldown_4`, `spellcategory_4`,
    `spellcategorycooldown_4`, `spellid_5`, `spelltrigger_5`, `spellcharges_5`, `spellppmRate_5`, `spellcooldown_5`,
    `spellcategory_5`, `spellcategorycooldown_5`, `bonding`, `description`, `PageText`, `LanguageID`,
    `PageMaterial`, `startquest`, `lockid`, `Material`, `sheath`, `RandomProperty`, `RandomSuffix`, `block`,
    `itemset`, `MaxDurability`, `area`, `Map`, `BagFamily`, `TotemCategory`, `socketColor_1`, `socketContent_1`,
    `socketColor_2`, `socketContent_2`, `socketColor_3`, `socketContent_3`, `socketBonus`, `GemProperties`,
    `RequiredDisenchantSkill`, `ArmorDamageModifier`, `duration`, `ItemLimitCategory`, `HolidayId`, `ScriptName`,
    `DisenchantID`, `FoodType`, `minMoneyLoot`, `maxMoneyLoot`, `flagsCustom`, `VerifiedBuild`) VALUES
(
    901170, 4, 0, -1, 'Chain of the Unbroken Line', 33906, 4, 0, 0, 1, 375508, 93877, 2, -1, -1, 136, 70, 0, 0, 0,
    0, 0, 0, 0, 0, 1, 0, 32, 28, 7, 26, 38, 71, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0, 0.0,
    0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0, 0, 0, 0.0, 0, 0, 0, 0, 0, 0, 0.0, -1, 0, -1, 0, 0, 0, 0.0, -1, 0, -1,
    0, 0, 0, 0.0, -1, 0, -1, 0, 0, 0, 0.0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 300, 0.0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(
    901171, 4, 0, -1, 'Pendant of the Sealed Rift', 34303, 4, 0, 0, 1, 417956, 104489, 2, -1, -1, 136, 70, 0, 0, 0,
    0, 0, 0, 0, 0, 1, 0, 7, 30, 5, 27, 31, 19, 45, 39, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0, 0.0,
    0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0, 0, 0, 0.0, 0, 0, 0, 0, 0, 0, 0.0, -1, 0, -1, 0, 0, 0, 0.0, -1, 0, -1,
    0, 0, 0, 0.0, -1, 0, -1, 0, 0, 0, 0.0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 300, 0.0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(
    901172, 4, 0, -1, 'Light of the Last Watch', 39212, 4, 0, 0, 1, 396528, 99132, 2, -1, -1, 136, 70, 0, 0, 0, 0,
    0, 0, 0, 0, 1, 0, 7, 15, 5, 13, 32, 17, 45, 39, 43, 9, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0, 0.0,
    0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0, 0, 0, 0.0, 0, 0, 0, 0, 0, 0, 0.0, 0, 0, 0, 0, 0, 0, 0.0, -1, 0, -1,
    0, 0, 0, 0.0, -1, 0, -1, 0, 0, 0, 0.0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 300, 0.0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(
    901173, 4, 0, -1, 'Gorget of the Last Defender', 4841, 4, 0, 0, 1, 333508, 83377, 2, -1, -1, 136, 70, 0, 0, 0,
    0, 0, 0, 0, 0, 1, 0, 7, 41, 12, 19, 13, 23, 31, 18, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0, 0.0,
    0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0, 1, 0, 0.0, -1, 0, -1, 0, 1, 0, 0.0, -1, 0, -1, 0, 1, 0, 0.0, -1, 0,
    -1, 0, 0, 0, 0.0, -1, 0, -1, 0, 0, 0, 0.0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 300, 0.0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(
    902170, 4, 0, -1, 'Chain of the Unbroken Line', 33906, 4, 0, 0, 1, 289912, 72478, 2, -1, -1, 105, 60, 0, 0, 0,
    0, 0, 0, 0, 0, 1, 0, 32, 19, 7, 17, 38, 48, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0, 0.0,
    0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0, 0, 0, 0.0, 0, 0, 0, 0, 0, 0, 0.0, -1, 0, -1, 0, 0, 0, 0.0, -1, 0, -1,
    0, 0, 0, 0.0, -1, 0, -1, 0, 0, 0, 0.0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 300, 0.0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(
    902171, 4, 0, -1, 'Pendant of the Sealed Rift', 34303, 4, 0, 0, 1, 322684, 80671, 2, -1, -1, 105, 60, 0, 0, 0,
    0, 0, 0, 0, 0, 1, 0, 7, 20, 5, 18, 31, 13, 45, 27, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0, 0.0,
    0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0, 0, 0, 0.0, 0, 0, 0, 0, 0, 0, 0.0, -1, 0, -1, 0, 0, 0, 0.0, -1, 0, -1,
    0, 0, 0, 0.0, -1, 0, -1, 0, 0, 0, 0.0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 300, 0.0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(
    902172, 4, 0, -1, 'Light of the Last Watch', 39212, 4, 0, 0, 1, 306144, 76536, 2, -1, -1, 105, 60, 0, 0, 0, 0,
    0, 0, 0, 0, 1, 0, 7, 10, 5, 8, 32, 12, 45, 26, 43, 6, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0, 0.0, 0.0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0, 0, 0, 0.0, 0, 0, 0, 0, 0, 0, 0.0, 0, 0, 0, 0, 0, 0, 0.0, -1, 0, -1, 0, 0,
    0, 0.0, -1, 0, -1, 0, 0, 0, 0.0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 300, 0.0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340),
(
    902173, 4, 0, -1, 'Gorget of the Last Defender', 4841, 4, 0, 0, 1, 257488, 64372, 2, -1, -1, 105, 60, 0, 0, 0,
    0, 0, 0, 0, 0, 1, 0, 7, 28, 12, 13, 13, 16, 31, 12, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0, 0.0,
    0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0, 1, 0, 0.0, -1, 0, -1, 0, 1, 0, 0.0, -1, 0, -1, 0, 1, 0, 0.0, -1, 0,
    -1, 0, 0, 0, 0.0, -1, 0, -1, 0, 0, 0, 0.0, -1, 0, -1, 1, '', 0, 0, 0, 0, 0, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 300, 0.0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340);
DELETE FROM `creature_loot_template` WHERE `Entry` IN (68003,68103)
    AND `Item` IN (901170,901171,901172,901173,902170,902171,902172,902173);
INSERT INTO `creature_loot_template` (
    `Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`, `MinCount`, `MaxCount`,
    `Comment`) VALUES
(
    68003, 901170, 0, 0.0, 0, 2, 4, 1, 1, 'Chain of the Unbroken Line - Hard Mode'),
(
    68003, 901171, 0, 0.0, 0, 2, 4, 1, 1, 'Pendant of the Sealed Rift - Hard Mode'),
(
    68003, 901172, 0, 0.0, 0, 2, 4, 1, 1, 'Light of the Last Watch - Hard Mode'),
(
    68003, 901173, 0, 0.0, 0, 2, 4, 1, 1, 'Gorget of the Last Defender - Hard Mode'),
(
    68103, 902170, 0, 0.0, 0, 2, 4, 1, 1, 'Chain of the Unbroken Line - Hard Mode'),
(
    68103, 902171, 0, 0.0, 0, 2, 4, 1, 1, 'Pendant of the Sealed Rift - Hard Mode'),
(
    68103, 902172, 0, 0.0, 0, 2, 4, 1, 1, 'Light of the Last Watch - Hard Mode'),
(
    68103, 902173, 0, 0.0, 0, 2, 4, 1, 1, 'Gorget of the Last Defender - Hard Mode');
DELETE FROM `achievement_reward` WHERE `ID` IN (60103,60104,60105,60106);
INSERT INTO `achievement_reward` (
    `ID`, `TitleA`, `TitleH`, `ItemID`, `Sender`, `Subject`, `Body`, `MailTemplateID`) VALUES
(
    60105, 60103, 60103, 0, 0, '', '', 0),
(
    60106, 60104, 60104, 0, 0, '', '', 0);
COMMIT;
