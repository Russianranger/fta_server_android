-- Palace humanoids use native dress-NPC clothing instead of incompatible baked character atlases.
-- Preserve authored model size; no new spell_dbc rows. Existing ray overrides are updated in place.
START TRANSACTION;
DELETE FROM `mod_dress_npc_outfit` WHERE `entry` IN (939021, 939022, 939023, 939037, 939038, 939039, 939040);
INSERT INTO `mod_dress_npc_outfit` (
    `entry`, `race`, `gender`, `skin`, `face`, `hair`, `haircolor`, `facialhair`,
    `head`, `shoulders`, `body`, `chest`, `waist`, `legs`, `feet`, `wrists`, `hands`, `back`, `tabard`) VALUES
(939021, 4, 0, 4, 1, 4, 4, 5, 103760, 96268, 0, 103761, 96260, 103763, 103764, 0, 103765, 0, 0),
(939022, 4, 0, 5, 5, 1, 4, 3, 103766, 96256, 0, 103767, 96248, 103768, 103769, 96249, 103770, 0, 0),
(939023, 4, 0, 5, 4, 6, 4, 4, 96257, 96246, 105337, 96241, 96226, 105339, 96240, 0, 105340, 0, 0),
(939037, 4, 0, 0, 6, 3, 12, 1, 15361, 48643, 102190, 0, 0, 102191, 102192, 0, 48640, 0, 102211),
(939038, 4, 1, 3, 2, 5, 2, 4, 0, 15375, 0, 7853, 0, 7855, 24438, 0, 16027, 0, 0),
(939039, 4, 1, 0, 0, 0, 5, 9, 8446, 0, 20751, 0, 14066, 22183, 8997, 0, 0, 0, 0),
(939040, 4, 1, 3, 2, 5, 2, 4, 0, 15375, 0, 7853, 0, 7855, 24438, 0, 16027, 0, 0);
UPDATE `creature_template_model` SET `CreatureDisplayID` = 55,
    `DisplayScale` = 1.82 WHERE `CreatureID` = 939021;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 55,
    `DisplayScale` = 1.82 WHERE `CreatureID` = 939022;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 55,
    `DisplayScale` = 1.82 WHERE `CreatureID` = 939023;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 55,
    `DisplayScale` = 1.298 WHERE `CreatureID` = 939037;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 56,
    `DisplayScale` = 1.495 WHERE `CreatureID` = 939038;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 56,
    `DisplayScale` = 1.495 WHERE `CreatureID` = 939039;
UPDATE `creature_template_model` SET `CreatureDisplayID` = 56,
    `DisplayScale` = 1.495 WHERE `CreatureID` = 939040;
UPDATE `spell_dbc` SET `Attributes` = 2149646336, `EffectAura_1` = 4,
    `EffectAuraPeriod_1` = 0, `EffectTriggerSpell_1` = 0, `SpellVisualID_1` = 939140 WHERE `ID` = 939125;
UPDATE `spell_dbc` SET `ImplicitTargetA_2` = 6, `EffectRadiusIndex_1` = 0,
    `EffectRadiusIndex_2` = 0, `SpellVisualID_1` = 0 WHERE `ID` = 939127;
DELETE FROM `spell_script_names` WHERE `spell_id` = 939127
    AND `ScriptName` = 'spell_fta_azshara_glacial_ray';
DELETE FROM `spell_cone` WHERE `ID` = 939127;
DELETE FROM `creature_model_info` WHERE `DisplayID` = 939140;
INSERT INTO `creature_model_info` (`DisplayID`, `BoundingRadius`, `CombatReach`, `Gender`,
    `DisplayID_Other_Gender`, `VerifiedBuild`) VALUES (939140, 0.1, 0, 2, 0, 12340);
COMMIT;
