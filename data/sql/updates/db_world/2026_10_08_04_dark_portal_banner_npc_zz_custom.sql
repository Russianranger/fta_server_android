-- Drazkul now summons a passive, friendly, right-clickable NPC instead of the goober banner.
-- Display 901400 uses the same native FelOrcBanner01 model through matching client/server DBC rows.
-- Newly allocated custom NPC ID; repeat installation replaces only this raid helper, never a stock template.
DELETE FROM `creature_template` WHERE `entry` = 68038;
INSERT INTO `creature_template`
(`entry`, `name`, `subname`, `minlevel`, `maxlevel`, `faction`, `npcflag`, `unit_class`, `type`,
`AIName`, `ScriptName`, `VerifiedBuild`) VALUES
(68038, 'Fel Command Banner', 'Tear down banner', 70, 70, 35, 1, 1, 10, '', 'npc_dark_portal_command_banner', 12340);

DELETE FROM `creature_template_model` WHERE `CreatureID` = 68038;
INSERT INTO `creature_template_model`
(`CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`, `Probability`, `VerifiedBuild`) VALUES
(68038, 0, 901400, 2.0, 1.0, 12340);

DELETE FROM `creature_model_info` WHERE `DisplayID` = 901400;
INSERT INTO `creature_model_info`
(`DisplayID`, `BoundingRadius`, `CombatReach`, `Gender`, `DisplayID_Other_Gender`) VALUES
(901400, 0.5, 0.5, 2, 0);

-- Retain the retired template for historical updates while removing its unused script binding.
UPDATE `gameobject_template` SET `ScriptName` = ''
WHERE `entry` = 68003 AND `ScriptName` = 'go_dark_portal_command_banner';
