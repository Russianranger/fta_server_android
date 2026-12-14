-- The image uses the existing cosmetic carrier flags and Azshara's existing display.
-- Split voice: original sound 26015 / vo_woe_azshara_event_02.ogg.
-- Prepare Vial is supplied by Spell.dbc; no new spell_dbc override is required.

REPLACE INTO `creature_template` (`entry`, `difficulty_entry_1`, `difficulty_entry_2`, `difficulty_entry_3`,
    `KillCredit1`, `KillCredit2`, `name`, `subname`, `IconName`, `gossip_menu_id`, `minlevel`, `maxlevel`, `exp`,
    `faction`, `npcflag`, `speed_walk`, `speed_run`, `speed_swim`, `speed_flight`, `detection_range`, `rank`,
    `dmgschool`, `DamageModifier`, `BaseAttackTime`, `RangeAttackTime`, `BaseVariance`, `RangeVariance`,
    `unit_class`, `unit_flags`, `unit_flags2`, `dynamicflags`, `family`, `type`, `type_flags`, `lootid`,
    `pickpocketloot`, `skinloot`, `PetSpellDataId`, `VehicleId`, `mingold`, `maxgold`, `AIName`, `MovementType`,
    `HoverHeight`, `HealthModifier`, `ManaModifier`, `ArmorModifier`, `ExperienceModifier`, `RacialLeader`,
    `movementId`, `RegenHealth`, `CreatureImmunitiesId`, `flags_extra`, `ScriptName`, `VerifiedBuild`) VALUES
(939043, 0, 0, 0, 0, 0, 'Image of Queen Azshara', '', NULL, 0, 73, 73, 0, 14, 0, 1.0, 1.14286, 1.0, 1.0, 20.0, 0, 0,
    1.0, 0, 0, 1.0, 1.0, 1, 33555202, 0, 0, 0, 10, 1048576, 0, 0, 0, 0, 0, 0, 0, '', 0, 0.0, 1.0, 1.0, 1.0, 1.0, 0,
    0, 1, 0, 0, 'npc_fta_azshara_image', 12340);
DELETE FROM `creature_template_model` WHERE `CreatureID` = 939043;
INSERT INTO `creature_template_model` (`CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`, `Probability`,
    `VerifiedBuild`) VALUES
(939043, 0, 939001, 1.0, 1.0, 12340);
DELETE FROM `creature_text` WHERE `CreatureID` = 939002 AND `GroupID` = 9;
INSERT INTO `creature_text` (`CreatureID`, `GroupID`, `ID`, `Text`, `Type`, `Language`, `Probability`, `Emote`,
    `Duration`, `Sound`, `BroadcastTextId`, `TextRange`, `comment`) VALUES
(939002, 9, 0, 'Such insolence. My temper grows short.', 14, 0, 100.0, 0, 0, 26015, 0, 3,
    'FTA WoE original Azshara split phase announcement');
