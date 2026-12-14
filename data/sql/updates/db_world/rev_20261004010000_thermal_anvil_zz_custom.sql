-- Thermal Anvil: vanilla Engineering 300, five per craft, five-minute anvil/forge.
-- Recipe scroll template only: place entry 900502 manually. No world spawn is inserted.
DELETE FROM `item_template` WHERE `entry` IN (811500, 811501);
INSERT INTO `item_template` (
    `entry`,
    `class`,
    `subclass`,
    `name`,
    `displayid`,
    `Quality`,
    `BuyCount`,
    `BuyPrice`,
    `SellPrice`,
    `AllowableClass`,
    `AllowableRace`,
    `ItemLevel`,
    `RequiredSkill`,
    `RequiredSkillRank`,
    `stackable`,
    `spellid_1`,
    `spelltrigger_1`,
    `spellcharges_1`,
    `spellcooldown_1`,
    `spellcategorycooldown_1`,
    `spellid_2`,
    `spelltrigger_2`,
    `spellcooldown_2`,
    `spellcategorycooldown_2`,
    `bonding`,
    `description`,
    `Material`,
    `maxcount`
) VALUES
(811500, 0, 0, 'Thermal Anvil', 978100, 1, 5, 10000, 1000, -1, -1, 60, 202, 300, 50, 978100, 0, -1, -1, -1, 0, 0,
    -1, -1, 0, 'A portable anvil and forge. Lasts 5 minutes.', 4, 0),
(811501, 9, 3, 'Schematic: Thermal Anvil', 1301, 2, 1, 20000, 5000, -1, -1, 60, 202, 300, 1, 483, 0, -1, -1, -1,
    978101, 6, -1, -1, 1, 'Teaches you to craft five Thermal Anvils at a time.', -1, 1);

DELETE FROM `gameobject_template` WHERE `entry` IN (900500, 900501, 900502);
INSERT INTO `gameobject_template` (
    `entry`,
    `type`,
    `displayId`,
    `name`,
    `castBarCaption`,
    `size`,
    `Data0`,
    `Data1`,
    `Data2`,
    `Data3`,
    `Data15`,
    `Data16`,
    `ScriptName`
) VALUES
(900500, 8, 978100, 'Thermal Anvil', '', 1, 1, 10, 0, 0, 0, 1, ''),
(900501, 8, 0, 'Thermal Anvil Forge', '', 1, 3, 10, 0, 0, 0, 0, ''),
(900502, 3, 163, 'Thermal Anvil Schematic (Engineering 275)', 'Reading schematic', 1.5, 57, 900502, 0, 1, 0, 1,
    'go_thermal_anvil_schematic');

DELETE FROM `gameobject_template_addon` WHERE `entry` = 900502;
INSERT INTO `gameobject_template_addon` (
    `entry`,
    `faction`,
    `flags`
) VALUES
(900502, 0, 0);

DELETE FROM `gameobject_loot_template` WHERE `Entry` = 900502;
INSERT INTO `gameobject_loot_template` (
    `Entry`,
    `Item`,
    `Reference`,
    `Chance`,
    `QuestRequired`,
    `LootMode`,
    `GroupId`,
    `MinCount`,
    `MaxCount`
) VALUES
(900502, 811501, 0, 100, 0, 1, 0, 1, 1);

DELETE FROM `conditions` WHERE `SourceTypeOrReferenceId` = 4 AND `SourceGroup` = 900502 AND `SourceEntry` = 811501;
INSERT INTO `conditions` (
    `SourceTypeOrReferenceId`,
    `SourceGroup`,
    `SourceEntry`,
    `ConditionTypeOrReference`,
    `ConditionValue1`,
    `ConditionValue2`,
    `Comment`
) VALUES
(4, 900502, 811501, 7, 202, 275, 'Thermal Anvil schematic loot requires Engineering 275');

DELETE FROM `item_dbc` WHERE `ID` IN (811500, 811501);
INSERT INTO `item_dbc` (
    `ID`,
    `ClassID`,
    `SubclassID`,
    `Sound_Override_Subclassid`,
    `Material`,
    `DisplayInfoID`,
    `InventoryType`,
    `SheatheType`
) VALUES
(811500, 0, 0, -1, 8, 978100, 0, 0),
(811501, 9, 3, -1, -1, 1301, 0, 0);

DELETE FROM `gameobjectdisplayinfo_dbc` WHERE `ID` = 978100;
INSERT INTO `gameobjectdisplayinfo_dbc` (
    `ID`,
    `ModelName`,
    `Sound_1`,
    `Sound_2`,
    `Sound_3`,
    `Sound_4`,
    `Sound_5`,
    `Sound_6`,
    `Sound_7`,
    `Sound_8`,
    `Sound_9`,
    `Sound_10`,
    `GeoBoxMinX`,
    `GeoBoxMinY`,
    `GeoBoxMinZ`,
    `GeoBoxMaxX`,
    `GeoBoxMaxY`,
    `GeoBoxMaxZ`,
    `ObjectEffectPackageID`
) VALUES
(978100, 'world\\expansion04\\doodads\\engineering\\tradeskill_engineering_anvil.m2', 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, -0.7817991971969604, -0.7510172128677368, -0.18651367723941803, 0.7446098327636719, 0.7113205194473267,
    2.059175968170166, 0);
