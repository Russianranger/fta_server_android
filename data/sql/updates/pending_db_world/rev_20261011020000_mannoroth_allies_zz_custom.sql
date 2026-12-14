-- Tyrande uses her existing Cataclysm bow; her Lunar Shot damage lives in native Spell.dbc.
DELETE FROM `creature_equip_template` WHERE `CreatureID` = 939007 AND `ID` = 1;
INSERT INTO `creature_equip_template` (`CreatureID`, `ID`, `ItemID1`, `ItemID2`, `ItemID3`)
VALUES (939007, 1, 0, 0, 77364);

UPDATE `creature` SET `equipment_id` = 1 WHERE `id` = 939007 AND `map` = 939;

-- Cosmetic portal, summoned and removed by this encounter; no persistent spawn or invisible NPC.
DELETE FROM `gameobject_template` WHERE `entry` = 939003;
INSERT INTO `gameobject_template` (`entry`, `type`, `displayId`, `name`, `size`, `VerifiedBuild`)
VALUES (939003, 5, 939153, 'Nether Portal', 0.25, 12340);
