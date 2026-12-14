-- Race and sex variation across existing starter boost and adventure NPCs.
-- Retain all armor displays, equipment, script bindings, flags and spawn positions.
-- All eight custom races are represented; each area has an opposite-sex pair.
START TRANSACTION;
UPDATE `mod_dress_npc_outfit` SET `race` = 23, `gender` = 1 WHERE `entry` = 732714;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 960231 WHERE `CreatureID` = 732714 AND `Idx` = 0;
UPDATE `mod_dress_npc_outfit` SET `race` = 22, `gender` = 1 WHERE `entry` = 732716;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 960221 WHERE `CreatureID` = 732716 AND `Idx` = 0;
UPDATE `mod_dress_npc_outfit` SET `race` = 9, `gender` = 1 WHERE `entry` = 732718;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 960091 WHERE `CreatureID` = 732718 AND `Idx` = 0;
UPDATE `mod_dress_npc_outfit` SET `race` = 6, `gender` = 1 WHERE `entry` = 732719;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 60 WHERE `CreatureID` = 732719 AND `Idx` = 0;
UPDATE `mod_dress_npc_outfit` SET `race` = 24, `gender` = 0 WHERE `entry` = 732720;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 960240 WHERE `CreatureID` = 732720 AND `Idx` = 0;
UPDATE `mod_dress_npc_outfit` SET `race` = 4, `gender` = 0 WHERE `entry` = 750002;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 55 WHERE `CreatureID` = 750002 AND `Idx` = 0;
UPDATE `creature_template` SET `name` = 'Elyndor' WHERE `entry` = 750002;
UPDATE `mod_dress_npc_outfit` SET `race` = 25, `gender` = 1 WHERE `entry` = 750003;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 960251 WHERE `CreatureID` = 750003 AND `Idx` = 0;
UPDATE `creature_template` SET `name` = 'Dawnguard Aelira' WHERE `entry` = 750003;
UPDATE `mod_dress_npc_outfit` SET `race` = 26, `gender` = 1 WHERE `entry` = 750005;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 960261 WHERE `CreatureID` = 750005 AND `Idx` = 0;
UPDATE `creature_template` SET `name` = 'Seer Zarethi' WHERE `entry` = 750005;
UPDATE `mod_dress_npc_outfit` SET `race` = 5, `gender` = 0 WHERE `entry` = 750006;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 57 WHERE `CreatureID` = 750006 AND `Idx` = 0;
UPDATE `creature_template` SET `name` = 'Darkcaller Maeron' WHERE `entry` = 750006;
UPDATE `mod_dress_npc_outfit` SET `race` = 17, `gender` = 0 WHERE `entry` = 750007;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 21780 WHERE `CreatureID` = 750007 AND `Idx` = 0;
UPDATE `creature_template` SET `name` = 'Huntmaster Kalu' WHERE `entry` = 750007;
UPDATE `mod_dress_npc_outfit` SET `race` = 14, `gender` = 0 WHERE `entry` = 750009;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 17576 WHERE `CreatureID` = 750009 AND `Idx` = 0;
UPDATE `creature_template` SET `name` = 'Elder Toruun' WHERE `entry` = 750009;
COMMIT;
