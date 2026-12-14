-- Azshara's unlocked timeway, including already completed instance saves.
UPDATE `gameobject` SET `position_x` = 3456.81, `position_y` = -5240, `position_z` = 230.57
WHERE `guid` = 9390102 AND `id` = 939000 AND `map` = 939;

-- Stock Arcane Sphere 24708 uses an invisible creature and a persistent spell visual.
-- ArcaneBomb_Missle has no creature animation lookup: do not use it as a moving creature model.
UPDATE `creature_template_model` SET `CreatureDisplayID` = 11686
WHERE `CreatureID` = 939036 AND `Idx` = 0;

-- Private harmless visual aura defined in Spell.dbc; no duplicate spell_dbc override.
DELETE FROM `creature_template_addon` WHERE `entry` = 939036;
INSERT INTO `creature_template_addon`
(`entry`, `path_id`, `mount`, `bytes1`, `bytes2`, `emote`, `visibilityDistanceType`, `auras`) VALUES
(939036, 0, 0, 0, 0, 0, 0, '939146');
