-- Battle for the Dark Portal: player objectives and consistent ordinary-defender durability.
-- GOOBER Data1=-1 advertises activation to all players (GameObject::ActivateToQuest).
UPDATE `gameobject_template` SET `Data1` = -1, `Data3` = 1000, `Data16` = 1
WHERE `entry` = 68003 AND `ScriptName` = 'go_dark_portal_command_banner';

-- Absolute values are 115% of the installed 7.5 / 1.875 baseline; reapplication cannot compound them.
UPDATE `creature_template` SET `HealthModifier` = 8.625
WHERE `entry` BETWEEN 68006 AND 68009 AND `ScriptName` = 'npc_dark_portal_siege_defender';
UPDATE `creature_template` SET `HealthModifier` = 2.15625
WHERE `entry` BETWEEN 68010 AND 68017 AND `ScriptName` = 'npc_dark_portal_siege_garrison';

-- The ordinary-defender AI now halves all damage; remove the former 90% Infernus-only reduction.
DELETE FROM `spell_script_names`
WHERE `spell_id` IN (16727, 900203) AND `ScriptName` = 'spell_dark_portal_infernus_defender_damage';
