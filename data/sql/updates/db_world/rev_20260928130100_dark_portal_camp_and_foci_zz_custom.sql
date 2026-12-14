-- Keep camp personnel at their jobs. Restore the original ambient migration's passive AI and PC/NPC immunity.
-- Actual soldiers, archers and battle mages (68010-68017) remain combat defenders.
-- Infernus gains 50% health over his existing 325 modifier; fixed assignment is safe to reapply.
UPDATE `creature_template` SET `HealthModifier` = 487.5, `DamageModifier` = 33 WHERE `entry` = 68002;

UPDATE `creature_template` SET `AIName` = 'NullCreatureAI', `ScriptName` = '',
`unit_flags` = `unit_flags` | 768, `RegenHealth` = 1 WHERE `entry` BETWEEN 68018 AND 68027;

DELETE FROM `creature_template_addon` WHERE `entry` BETWEEN 68018 AND 68027;
INSERT INTO `creature_template_addon`
(`entry`, `path_id`, `mount`, `bytes1`, `bytes2`, `emote`, `visibilityDistanceType`, `auras`) VALUES
(68018, 0, 0, 0, 1, 0, 0, NULL),
(68019, 0, 0, 0, 1, 0, 0, NULL),
(68020, 0, 0, 0, 1, 173, 0, NULL),
(68021, 0, 0, 0, 1, 69, 0, NULL),
(68022, 0, 0, 0, 1, 0, 0, NULL),
(68023, 0, 0, 0, 1, 0, 0, NULL),
(68024, 0, 0, 0, 1, 0, 0, NULL),
(68025, 0, 0, 7, 1, 0, 0, NULL),
(68026, 0, 0, 0, 1, 0, 0, NULL),
(68027, 0, 0, 0, 1, 0, 0, NULL);

DELETE FROM `creature_addon` WHERE `guid` BETWEEN 9100118 AND 9100135;
INSERT INTO `creature_addon`
(`guid`, `path_id`, `mount`, `bytes1`, `bytes2`, `emote`, `visibilityDistanceType`, `auras`) VALUES
(9100123, 0, 0, 0, 1, 69, 0, NULL),
(9100124, 0, 0, 0, 1, 69, 0, NULL),
(9100126, 0, 0, 0, 1, 0, 0, NULL),
(9100127, 0, 0, 0, 1, 69, 0, NULL),
(9100130, 0, 0, 1, 1, 0, 0, NULL),
(9100132, 0, 0, 7, 1, 0, 0, NULL),
(9100133, 0, 0, 3, 1, 0, 0, NULL);

-- Replace the two crates with native Wrath models: Draenei holographic runes and a Holy Lightwell.
-- Keep gossip confirmation and the same shared four-charge pool. No client model/DBC patch is required.
UPDATE `gameobject_template` SET `name` = 'Expedition Aegis Beacon', `displayId` = 7036, `size` = 1.5
WHERE `entry` = 68001;

DELETE FROM `gameobject_template` WHERE `entry` = 68002;
INSERT INTO `gameobject_template`
(`entry`, `type`, `displayId`, `name`, `IconName`, `castBarCaption`, `unk1`, `size`, `Data8`, `AIName`, `ScriptName`)
VALUES (68002, 2, 6671, 'Expedition Lightwell', 'Interact', '', '', 1.2, 1, '', 'go_dark_portal_siege_supplies');

UPDATE `gameobject` SET `id` = 68002, `Comment` = 'Battle for the Dark Portal - expedition Lightwell'
WHERE `guid` = 9100021 AND `map` = 901;
UPDATE `gameobject` SET `Comment` = 'Battle for the Dark Portal - expedition Aegis Beacon'
WHERE `guid` = 9100020 AND `map` = 901;

DELETE FROM `npc_text` WHERE `ID` = 68038;
INSERT INTO `npc_text` (`ID`, `text0_0`, `Probability0`) VALUES
(68038, 'The beacon and Lightwell draw upon the same four reserves of power for this expedition.$B$B'
'Channel the beacon to ward every defender, or invoke the Lightwell to mend their wounds. Each use spends '
'one reserve and leaves both foci recovering for twenty seconds. Save their strength for the fiercest fighting.', 1);

-- Only Infernus on map 901 gets this reduction, and only against actual defender NPCs.
-- Player/NPCBot damage and boss melee damage are unchanged. Preserve other bindings on the stock stomp.
DELETE FROM `spell_script_names` WHERE `spell_id` IN (16727, 900203)
AND `ScriptName` = 'spell_dark_portal_infernus_defender_damage';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(16727, 'spell_dark_portal_infernus_defender_damage'),
(900203, 'spell_dark_portal_infernus_defender_damage');
