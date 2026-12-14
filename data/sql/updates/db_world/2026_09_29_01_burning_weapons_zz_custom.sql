-- Burning Weapons: preserve the older client's fire proc, add a vanilla skill 300 formula and scroll.
-- Client/server DBC companions: recipe 80051, enchant 94000, damage 920033, SkillLineAbility Enchanting 333/300.
-- The old enchant 3884 and old scroll 38873 belong to different active content and are never changed here.

DELETE FROM `item_template` WHERE `entry` IN (940000, 940001);
INSERT INTO `item_template` (
    `entry`, `class`, `subclass`, `SoundOverrideSubclass`, `name`, `displayid`, `Quality`, `Flags`, `FlagsExtra`,
    `BuyCount`, `BuyPrice`, `SellPrice`, `InventoryType`, `AllowableClass`, `AllowableRace`, `ItemLevel`,
    `RequiredLevel`, `RequiredSkill`, `RequiredSkillRank`, `requiredspell`, `requiredhonorrank`,
    `RequiredCityRank`, `RequiredReputationFaction`, `RequiredReputationRank`, `maxcount`, `stackable`,
    `ContainerSlots`, `stat_type1`, `stat_value1`, `stat_type2`, `stat_value2`, `stat_type3`, `stat_value3`,
    `stat_type4`, `stat_value4`, `stat_type5`, `stat_value5`, `stat_type6`, `stat_value6`, `stat_type7`,
    `stat_value7`, `stat_type8`, `stat_value8`, `stat_type9`, `stat_value9`, `stat_type10`, `stat_value10`,
    `ScalingStatDistribution`, `ScalingStatValue`, `dmg_min1`, `dmg_max1`, `dmg_type1`, `dmg_min2`, `dmg_max2`,
    `dmg_type2`, `armor`, `holy_res`, `fire_res`, `nature_res`, `frost_res`, `shadow_res`, `arcane_res`, `delay`,
    `ammo_type`, `RangedModRange`, `spellid_1`, `spelltrigger_1`, `spellcharges_1`, `spellppmRate_1`,
    `spellcooldown_1`, `spellcategory_1`, `spellcategorycooldown_1`, `spellid_2`, `spelltrigger_2`,
    `spellcharges_2`, `spellppmRate_2`, `spellcooldown_2`, `spellcategory_2`, `spellcategorycooldown_2`,
    `spellid_3`, `spelltrigger_3`, `spellcharges_3`, `spellppmRate_3`, `spellcooldown_3`, `spellcategory_3`,
    `spellcategorycooldown_3`, `spellid_4`, `spelltrigger_4`, `spellcharges_4`, `spellppmRate_4`,
    `spellcooldown_4`, `spellcategory_4`, `spellcategorycooldown_4`, `spellid_5`, `spelltrigger_5`,
    `spellcharges_5`, `spellppmRate_5`, `spellcooldown_5`, `spellcategory_5`, `spellcategorycooldown_5`,
    `bonding`, `description`, `PageText`, `LanguageID`, `PageMaterial`, `startquest`, `lockid`, `Material`,
    `sheath`, `RandomProperty`, `RandomSuffix`, `block`, `itemset`, `MaxDurability`, `area`, `Map`, `BagFamily`,
    `TotemCategory`, `socketColor_1`, `socketContent_1`, `socketColor_2`, `socketContent_2`, `socketColor_3`,
    `socketContent_3`, `socketBonus`, `GemProperties`, `RequiredDisenchantSkill`, `ArmorDamageModifier`,
    `duration`, `ItemLimitCategory`, `HolidayId`, `ScriptName`, `DisenchantID`, `FoodType`, `minMoneyLoot`,
    `maxMoneyLoot`, `flagsCustom`, `VerifiedBuild`
) VALUES
(940000, 9, 8, -1, 'Formula: Enchant Weapon - Burning Weapons', 7798, 2, 64, 0, 1, 30000, 7500, 0, -1, -1, 61, 0,
    333, 300, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 483, 0, -1, -1, -1, 0, -1, 80051, 6, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1,
    0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0,
    'Teaches you how to permanently enchant a melee weapon with Burning Weapons.', 0, 0, 0, 0, 0, -1, 0, 0, 0, 0,
    0, 0, 0, 0, 64, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0, '', 0, 0, 0, 0, 0, 0),
(940001, 0, 6, -1, 'Scroll of Enchant Weapon - Burning Weapons', 811, 3, 268435520, 0, 1, 0, 0, 0, -1, -1, 61, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 50, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 80051, 0, -1, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0,
    0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0,
    'Permanently enchants a melee weapon with Burning Weapons.',
    0, 0, 0, 0, 0, 8, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0, '', 0, 0, 0, 0, 0, 0);

-- Vanilla Naxxramas Kel'Thuzad (level 63, creature and loot entry 351019): independent 20% formula drop.
-- Group 0 preserves the existing equipment references and quest drops; Wrath loot 15990/30061 is unchanged.
DELETE FROM `creature_loot_template` WHERE `Entry` = 351019 AND `Item` = 940000 AND `Reference` = 0 AND `GroupId` = 0;
INSERT INTO `creature_loot_template` (
    `Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`, `MinCount`, `MaxCount`, `Comment`
) VALUES
(351019, 940000, 0, 20, 0, 1, 0, 1, 1, 'Vanilla Kel''Thuzad - Formula: Enchant Weapon - Burning Weapons');

-- Match the collision-free client/server SpellItemEnchantment row. Ordinary enchant flags support bot gear.
DELETE FROM `spellitemenchantment_dbc` WHERE `ID` = 94000;
INSERT INTO `spellitemenchantment_dbc` (
    `ID`, `Charges`, `Effect_1`, `Effect_2`, `Effect_3`,
    `EffectPointsMin_1`, `EffectPointsMin_2`, `EffectPointsMin_3`,
    `EffectPointsMax_1`, `EffectPointsMax_2`, `EffectPointsMax_3`,
    `EffectArg_1`, `EffectArg_2`, `EffectArg_3`, `Name_Lang_enUS`, `Name_Lang_Mask`,
    `ItemVisual`, `Flags`, `Src_ItemID`, `Condition_Id`, `RequiredSkillID`, `RequiredSkillRank`, `MinLevel`
) VALUES
(94000, 0, 1, 0, 0, 100, 0, 0, 0, 0, 0, 920033, 0, 0, 'Burning Weapons', 16712190, 950000, 0, 0, 0, 0, 0, 0);

-- The native item combat cast retains spell/category cooldown checks: damage spell 920033 limits this to 25 sec.
DELETE FROM `spell_enchant_proc_data` WHERE `entry` = 94000;
INSERT INTO `spell_enchant_proc_data` (`entry`, `customChance`, `PPMChance`, `procEx`, `attributeMask`) VALUES
(94000, 100, 0, 0, 0);
