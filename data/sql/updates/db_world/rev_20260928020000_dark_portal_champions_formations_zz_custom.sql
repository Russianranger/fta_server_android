-- Battle for the Dark Portal: optional one-use champions and escalating level-70 Legion waves.
-- Matching C++ and client/server Spell.dbc record 900201 are required.
-- The portal uses Jaraxxus' existing appearance and a visual-only aura; no level-80 summons or ToC AI.
-- Entries 68035-68037 were unused. Existing outfits, equipment, corpses and spawn identities are retained.
-- Immunities and champion healing/selection/persistence are enforced by the scoped C++ AIs.

-- New custom templates use an upsert so reapplication never deletes template identities.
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
    68035, 0, 0, 0, 0, 0, 'Legion Shivan Blade-Dancer', '', NULL, 0, 70, 70, 1, 14, 0, 1.0, 1.14286, 1.0, 1.0, 25.0,
    1, 0, 4.5, 2000, 2000, 1.0, 1.0, 1, 0, 2048, 0, 0, 3, 8, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 16.0, 10.0, 1.0, 0.0,
    0, 0, 0, 0, 0, 'npc_dark_portal_siege_enemy', 0
),
(
    68036, 0, 0, 0, 0, 0, 'Legion Eredar Riftcaller', '', NULL, 0, 70, 70, 1, 14, 0, 1.0, 1.14286, 1.0, 1.0, 25.0, 1,
    0, 2.0, 2000, 2000, 1.0, 1.0, 2, 0, 2048, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 12.0, 10.0, 1.0, 0.0, 0,
    0, 0, 0, 0, 'npc_dark_portal_siege_enemy', 0
),
(
    68037, 0, 0, 0, 0, 0, 'Legion Nether Rift', '', '', 0, 70, 70, 1, 35, 0, 1.0, 1.14286, 1.0, 1.0, 20.0, 0, 0, 1.0,
    0, 2000, 1.0, 1.0, 1, 33685508, 2048, 8, 0, 10, 1024, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 1.0, 1.0, 1.0, 0.0, 0, 0,
    0, -361, 0, 'npc_dark_portal_siege_portal', 10314
)
ON DUPLICATE KEY UPDATE
    `difficulty_entry_1` = VALUES(`difficulty_entry_1`),
    `difficulty_entry_2` = VALUES(`difficulty_entry_2`),
    `difficulty_entry_3` = VALUES(`difficulty_entry_3`),
    `KillCredit1` = VALUES(`KillCredit1`),
    `KillCredit2` = VALUES(`KillCredit2`),
    `name` = VALUES(`name`),
    `subname` = VALUES(`subname`),
    `IconName` = VALUES(`IconName`),
    `gossip_menu_id` = VALUES(`gossip_menu_id`),
    `minlevel` = VALUES(`minlevel`),
    `maxlevel` = VALUES(`maxlevel`),
    `exp` = VALUES(`exp`),
    `faction` = VALUES(`faction`),
    `npcflag` = VALUES(`npcflag`),
    `speed_walk` = VALUES(`speed_walk`),
    `speed_run` = VALUES(`speed_run`),
    `speed_swim` = VALUES(`speed_swim`),
    `speed_flight` = VALUES(`speed_flight`),
    `detection_range` = VALUES(`detection_range`),
    `rank` = VALUES(`rank`),
    `dmgschool` = VALUES(`dmgschool`),
    `DamageModifier` = VALUES(`DamageModifier`),
    `BaseAttackTime` = VALUES(`BaseAttackTime`),
    `RangeAttackTime` = VALUES(`RangeAttackTime`),
    `BaseVariance` = VALUES(`BaseVariance`),
    `RangeVariance` = VALUES(`RangeVariance`),
    `unit_class` = VALUES(`unit_class`),
    `unit_flags` = VALUES(`unit_flags`),
    `unit_flags2` = VALUES(`unit_flags2`),
    `dynamicflags` = VALUES(`dynamicflags`),
    `family` = VALUES(`family`),
    `type` = VALUES(`type`),
    `type_flags` = VALUES(`type_flags`),
    `lootid` = VALUES(`lootid`),
    `pickpocketloot` = VALUES(`pickpocketloot`),
    `skinloot` = VALUES(`skinloot`),
    `PetSpellDataId` = VALUES(`PetSpellDataId`),
    `VehicleId` = VALUES(`VehicleId`),
    `mingold` = VALUES(`mingold`),
    `maxgold` = VALUES(`maxgold`),
    `AIName` = VALUES(`AIName`),
    `MovementType` = VALUES(`MovementType`),
    `HoverHeight` = VALUES(`HoverHeight`),
    `HealthModifier` = VALUES(`HealthModifier`),
    `ManaModifier` = VALUES(`ManaModifier`),
    `ArmorModifier` = VALUES(`ArmorModifier`),
    `ExperienceModifier` = VALUES(`ExperienceModifier`),
    `RacialLeader` = VALUES(`RacialLeader`),
    `movementId` = VALUES(`movementId`),
    `RegenHealth` = VALUES(`RegenHealth`),
    `CreatureImmunitiesId` = VALUES(`CreatureImmunitiesId`),
    `flags_extra` = VALUES(`flags_extra`),
    `ScriptName` = VALUES(`ScriptName`),
    `VerifiedBuild` = VALUES(`VerifiedBuild`);

DELETE FROM `creature_template_model` WHERE `CreatureID` IN (68035, 68036, 68037);
INSERT INTO `creature_template_model` (
    `CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`, `Probability`,
    `VerifiedBuild`) VALUES
(
    68035, 0, 29442, 1.0, 1.0, 10314
),
(
    68036, 0, 22833, 1.0, 1.0, 12340
),
(
    68037, 0, 30039, 1.0, 1.0, 10314
);

DELETE FROM `creature_template_addon` WHERE `entry` IN (68035, 68036, 68037);
INSERT INTO `creature_template_addon` (
    `entry`, `path_id`, `mount`, `bytes1`, `bytes2`,
    `emote`, `visibilityDistanceType`, `auras`) VALUES
(
    68035, 0, 0, 0, 1, 0, 0, NULL
),
(
    68036, 0, 0, 0, 1, 0, 0, NULL
),
(
    68037, 0, 0, 0, 1, 0, 0, NULL
);

UPDATE `creature_template` SET `npcflag` = `npcflag` | 1,
    `ScriptName` = 'npc_dark_portal_siege_champion', `RegenHealth` = 0
WHERE `entry` IN (68029, 68030) AND `ScriptName` IN
    ('npc_dark_portal_siege_defender', 'npc_dark_portal_siege_champion');

DELETE FROM `npc_text` WHERE `ID` = 68000;
INSERT INTO `npc_text` (`ID`, `text0_0`, `Probability0`) VALUES
(
    68000, CONCAT(
        'Beyond these steps, the Legion gathers for another assault. Every soldier in this garrison ',
        'stands with us.$B$BKeep our defenders alive. If the last of them falls, this expedition is ',
        'lost.$B$BSeradus and Kargan will answer your call during an assault, but each can fight only ',
        'once. Call on neither, and this victory will belong to your raid alone.'
    ), 1.0
);

DELETE FROM `npc_text` WHERE `ID` = 68028;
INSERT INTO `npc_text` (`ID`, `text0_0`, `Probability0`) VALUES
(
    68028, CONCAT(
        'The Legion taught my people to open doors to conquered worlds. Today, I hold this passage for ',
        'those who would defy them.$B$BAlliance or Horde, your banners matter little beyond it. Gather ',
        'your allies and help the expedition hold the Dark Portal.'
    ), 1.0
);

DELETE FROM `npc_text` WHERE `ID` = 68029;
INSERT INTO `npc_text` (`ID`, `text0_0`, `Probability0`) VALUES
(
    68029, CONCAT(
        'The fel wounds I carry are beyond our healers, but my oath still binds me to this ',
        'defense.$B$BCall, and I will join you for this assault. I can answer only once, and only one ',
        'of us can leave the reserve at a time. If you seek to claim the battle unaided, do not ask for',
        ' my strength.'
    ), 1.0
);

DELETE FROM `npc_text` WHERE `ID` = 68030;
INSERT INTO `npc_text` (`ID`, `text0_0`, `Probability0`) VALUES
(
    68030, CONCAT(
        'I have one last charge in me. No healer can give me another.$B$BCall me during an assault and ',
        'my axe will stand beside you until it ends. Seradus must remain in reserve while I fight. If ',
        'you want the glory of an unaided victory, win without either of us.'
    ), 1.0
);
