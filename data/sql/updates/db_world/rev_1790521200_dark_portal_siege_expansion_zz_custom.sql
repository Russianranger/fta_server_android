-- Battle for the Dark Portal: passage keeper, exit portals, champions and active Portal Garrison.
-- Requires the prototype and ambient siege migrations plus matching expansion C++ and map 901 assets.
-- Only custom map 901 content and its one map 530 entrance spawn are changed.
-- Cosmetic armor columns below are uint32 display IDs; creature_equip_template uses item entry IDs.
-- Mythic Onslaught Lightning: items 386110-386117 -> displays 486110-486117. Helm intentionally omitted.
-- Might of Menethil: item 22798 -> display 35239. All referenced assets already exist in the custom client.
-- Hero scaling, one-shot dialogue, hard mode, death persistence and graveyard relocation belong to the instance script.
-- New creature entries 68028-68030, text 68028, GO 68000 and GO GUIDs 9100000-9100001 were unused.
-- These are below reserved NPCBot template entries and use uint32 equipment display storage.

DELETE FROM `creature_template` WHERE `entry` IN (68028, 68029, 68030);
INSERT INTO `creature_template` (
    `entry`, `difficulty_entry_1`, `difficulty_entry_2`, `difficulty_entry_3`, `KillCredit1`,
    `KillCredit2`, `name`, `subname`, `IconName`, `gossip_menu_id`,
    `minlevel`, `maxlevel`, `exp`, `faction`, `npcflag`,
    `speed_walk`, `speed_run`, `speed_swim`, `speed_flight`, `detection_range`,
    `rank`, `dmgschool`, `DamageModifier`, `BaseAttackTime`, `RangeAttackTime`,
    `BaseVariance`, `RangeVariance`, `unit_class`, `unit_flags`, `unit_flags2`,
    `dynamicflags`, `family`, `type`, `type_flags`, `lootid`,
    `pickpocketloot`, `skinloot`, `PetSpellDataId`, `VehicleId`, `mingold`,
    `maxgold`, `AIName`, `MovementType`, `HoverHeight`, `HealthModifier`,
    `ManaModifier`, `ArmorModifier`, `ExperienceModifier`, `RacialLeader`, `movementId`,
    `RegenHealth`, `CreatureImmunitiesId`, `flags_extra`, `ScriptName`, `VerifiedBuild`) VALUES
(
    68028, 0, 0, 0, 0, 0, 'Riftwarden Vaelira', 'Keeper of the Shattered Passage', NULL, 0, 70, 70, 1, 35, 1, 1.0,
    1.14286, 1.0, 1.0, 25.0, 1, 0, 1.0, 2000, 2000, 1.0, 1.0, 1, 33536, 2048, 0, 0, 7, 2, 0, 0, 0, 0, 0, 0, 0, '',
    0, 1.0, 100.0, 10.0, 1.0, 0.0, 0, 0, 1, 0, 2, 'npc_dark_portal_siege_marshal', 0
),
(
    68029, 0, 0, 0, 0, 0, 'Vindicator Seradus', 'Expedition Champion', NULL, 0, 70, 70, 1, 250, 0, 1.0, 1.14286,
    1.0, 1.0, 25.0, 1, 0, 1.1, 2000, 2000, 1.0, 1.0, 2, 0, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 8.0,
    10.0, 1.0, 0.0, 0, 0, 0, 0, 0, 'npc_dark_portal_siege_defender', 0
),
(
    68030, 0, 0, 0, 0, 0, 'Warlord Kargan Ironbound', 'Expedition Champion', NULL, 0, 70, 70, 1, 250, 0, 1.0,
    1.14286, 1.0, 1.0, 25.0, 1, 0, 1.1, 2000, 2000, 1.0, 1.0, 1, 0, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, '', 0,
    1.0, 8.0, 10.0, 1.0, 0.0, 0, 0, 0, 0, 0, 'npc_dark_portal_siege_defender', 0
);

DELETE FROM `creature_template_model` WHERE `CreatureID` IN (68028, 68029, 68030);
INSERT INTO `creature_template_model` (
    `CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`, `Probability`,
    `VerifiedBuild`) VALUES
(
    68028, 0, 960261, 1.0, 1.0, 0
),
(
    68029, 0, 16125, 1.0, 1.0, 0
),
(
    68030, 0, 51, 1.0, 1.0, 0
);

DELETE FROM `creature_equip_template` WHERE `CreatureID` IN (68028, 68029, 68030);
INSERT INTO `creature_equip_template` (
    `CreatureID`, `ID`, `ItemID1`, `ItemID2`, `ItemID3`,
    `VerifiedBuild`) VALUES
(
    68028, 1, 22798, 0, 0, 0
),
(
    68029, 1, 30918, 32375, 0, 0
),
(
    68030, 1, 30902, 0, 0, 0
);

DELETE FROM `creature_template_addon` WHERE `entry` IN (68028, 68029, 68030);
INSERT INTO `creature_template_addon` (
    `entry`, `path_id`, `mount`, `bytes1`, `bytes2`,
    `emote`, `visibilityDistanceType`, `auras`) VALUES
(
    68028, 0, 0, 0, 1, 0, 0, NULL
),
(
    68029, 0, 0, 0, 1, 0, 0, NULL
),
(
    68030, 0, 0, 0, 1, 0, 0, NULL
);

DELETE FROM `mod_dress_npc_outfit` WHERE `entry` IN (68028, 68029, 68030);
INSERT INTO `mod_dress_npc_outfit` (
    `entry`, `race`, `gender`, `skin`, `face`,
    `hair`, `haircolor`, `facialhair`, `head`, `shoulders`,
    `body`, `chest`, `waist`, `legs`, `feet`,
    `wrists`, `hands`, `back`, `tabard`) VALUES
(
    68028, 26, 1, 10, 0, 0, 0, 0, 0, 486110, 0, 486111, 486112, 486113, 486114, 486115, 486116, 486117, 0
),
(
    68029, 11, 0, 0, 0, 0, 0, 0, 45684, 45884, 0, 45683, 48355, 45686, 48366, 48314, 45685, 0, 0
),
(
    68030, 2, 0, 0, 0, 0, 0, 0, 49684, 45661, 0, 45658, 48361, 45660, 48372, 48348, 45659, 0, 0
);

-- Separate the exterior neutral passage keeper from the internal rally marshal.
UPDATE `creature` SET `id` = 68028, `equipment_id` = 1
WHERE `guid` = 9100000 AND `map` = 530 AND `id` IN (68000, 68028);
UPDATE `creature` SET `position_x` = -250.98, `position_y` = 1074.22, `position_z` = 54.31,
    `orientation` = 1.570796
WHERE `guid` = 9100001 AND `map` = 901 AND `id` = 68000;

DELETE FROM `npc_text` WHERE `ID` IN (68000, 68028);
INSERT INTO `npc_text` (
    `ID`, `text0_0`, `Probability0`) VALUES
(
    68028,
    CONCAT(
        'The Legion taught my people to open doors to conquered worlds. Today, I hold this ',
        'passage for those who would defy them.$B$BAlliance or Horde, your banners matter ',
        'little beyond it. Gather your allies and help the expedition hold the Dark Portal.'
    ),
    1.0
),
(
    68000,
    CONCAT(
        'Beyond these steps, the Legion gathers for another assault. Our champions will hold ',
        'this line while your raid breaks their siege.$B$BKeep our defenders alive. The ',
        'garrison will fight beside us, but they cannot carry this battle. When you are ready, ',
        'we stand together.'
    ),
    1.0
);

DELETE FROM `gameobject_template` WHERE `entry` = 68000;
INSERT INTO `gameobject_template` (
    `entry`, `type`, `displayId`, `name`, `IconName`,
    `castBarCaption`, `unk1`, `size`, `Data0`, `Data1`,
    `Data2`, `Data3`, `Data4`, `Data5`, `Data6`,
    `Data7`, `Data8`, `Data9`, `Data10`, `Data11`,
    `Data12`, `Data13`, `Data14`, `Data15`, `Data16`,
    `Data17`, `Data18`, `Data19`, `Data20`, `Data21`,
    `Data22`, `Data23`, `AIName`, `ScriptName`, `VerifiedBuild`) VALUES
(
    68000, 10, 8948, 'Portal to Hellfire Peninsula', 'Interact', '', '', 1.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, '', 'go_dark_portal_siege_exit', 0
);

DELETE FROM `gameobject` WHERE `guid` IN (9100000, 9100001) AND `map` = 901;
INSERT INTO `gameobject` (
    `guid`, `id`, `map`, `zoneId`, `areaId`,
    `spawnMask`, `phaseMask`, `position_x`, `position_y`, `position_z`,
    `orientation`, `rotation0`, `rotation1`, `rotation2`, `rotation3`,
    `spawntimesecs`, `animprogress`, `state`, `ScriptName`, `VerifiedBuild`,
    `Comment`) VALUES
(
    9100000, 68000, 901, 5100, 5103, 1, 1, -161.38, 964.68, 54.3, 1.570796, 0, 0, 0.7071067, 0.7071068, 300, 255,
    1, '', 0, 'Battle for the Dark Portal - Return to Hellfire'
),
(
    9100001, 68000, 901, 5100, 5103, 1, 1, -337.2, 961.9, 54.3, 1.570796, 0, 0, 0.7071067, 0.7071068, 300, 255, 1,
    '', 0, 'Battle for the Dark Portal - Return to Hellfire'
);

-- Former ambient-only clones become weak allies, without services, loot or objective-count membership.
-- Remove the inherited PC/NPC immunity (768); their dedicated AI handles roles and engagement.
UPDATE `creature_template` SET `minlevel` = 68, `maxlevel` = 68, `exp` = 1, `faction` = 250,
    `HealthModifier` = 1.25, `DamageModifier` = 0.25, `ExperienceModifier` = 0,
    `unit_flags` = `unit_flags` & ~768, `AIName` = '', `ScriptName` = 'npc_dark_portal_siege_garrison'
WHERE `entry` BETWEEN 68010 AND 68027;
UPDATE `creature_template_addon` SET `path_id` = 0, `bytes1` = 0, `bytes2` = 1, `emote` = 0, `auras` = NULL
WHERE `entry` BETWEEN 68010 AND 68027;
UPDATE `creature_addon` SET `path_id` = 0, `bytes1` = 0, `bytes2` = 1, `emote` = 0, `auras` = NULL
WHERE `guid` BETWEEN 9100100 AND 9100135
    AND `guid` IN (SELECT `guid` FROM `creature` WHERE `map` = 901 AND `id` BETWEEN 68010 AND 68027);
-- The script persists fallen spawn GUIDs for the entire instance run. Long respawn is an additional safeguard.
UPDATE `creature` SET `spawntimesecs` = 604800
WHERE `map` = 901 AND `id` BETWEEN 68010 AND 68027;
