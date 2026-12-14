-- Varo'then: retain his authored Night Elf features and armor via the dress-NPC packet path.
-- Display IDs come from the installed CreatureDisplayInfoExtra 939007, not item entries.
-- Native player display 55 allows the dress module to retain the explicit 1.3 base scale.
START TRANSACTION;
DELETE FROM `mod_dress_npc_outfit` WHERE `entry` = 939004;
INSERT INTO `mod_dress_npc_outfit` (
    `entry`, `race`, `gender`, `skin`, `face`, `hair`, `haircolor`, `facialhair`,
    `head`, `shoulders`, `body`, `chest`, `waist`, `legs`, `feet`, `wrists`, `hands`, `back`, `tabard`) VALUES
(939004, 4, 0, 0, 6, 3, 12, 1, 15361, 48643, 102190, 0, 0, 102191, 102192, 0, 48640, 0, 102211);
UPDATE `creature_template_model` SET `CreatureDisplayID` = 55, `DisplayScale` = 1.3
WHERE `CreatureID` = 939004 AND `Idx` = 0;
COMMIT;
