-- Well of Eternity: TBC+ level-70 ten-player raid. From the Ashes custom content, 2026-10-01.
-- Owned: creature 939000-939032, GO 939000-939002, items 939200-939211, spawns 9390000-9390999.
-- Reference loot 939200-939202; updates existing game_tele 2027 only when its name/map match.
-- Authentic coordinates/dialogue: CPP TDB434.22011 and ShatterCore Well of Eternity source.
-- HP uses live TBC class/level base statistics. Loot retains verified native TBC item budgets.
-- Client prerequisite: matching private creature displays, sounds and impact spells in Patch-I/patch-ZA.
START TRANSACTION;

UPDATE `game_tele` SET `position_x` = 3238.55, `position_y` = -4998.39, `position_z` = 194.093,
  `orientation` = 2.35619 WHERE `id` = 2027 AND `name` = 'WellOfEternityRaid' AND `map` = 939;

DELETE FROM `creature_template` WHERE `entry` BETWEEN 939000 AND 939016 OR `entry` BETWEEN 939020 AND 939032;
INSERT INTO `creature_template` (
  `entry`, `name`, `subname`, `minlevel`, `maxlevel`, `exp`, `faction`, `npcflag`, `rank`, `unit_class`, `type`,
  `speed_walk`, `speed_run`, `BaseAttackTime`, `RangeAttackTime`, `DamageModifier`, `HealthModifier`,
  `ManaModifier`, `ArmorModifier`, `ExperienceModifier`, `RegenHealth`, `lootid`, `mingold`, `maxgold`,
  `CreatureImmunitiesId`, `flags_extra`, `AIName`, `ScriptName`, `VerifiedBuild`
) VALUES
(
  939000, 'Nozdormu', 'Well of Eternity', 73, 73, 1, 35, 1, 0, 1, 7, 1, 1.14286, 2000, 2000, 0, 131.78703216, 1, 1,
  0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_raid_story', 12340
),
(
  939001, 'Peroth''arn', 'Well of Eternity', 73, 73, 1, 14, 0, 3, 1, 3, 1, 1.14286, 2000, 2000, 12.5, 224.03795467,
  1, 1, 0, 1, 939001, 250000, 400000, -362, 1, '', 'boss_fta_perotharn', 12340
),
(
  939002, 'Queen Azshara', 'Well of Eternity', 73, 73, 1, 14, 0, 3, 8, 7, 1, 1.14286, 2000, 2000, 0, 282.43268688,
  8, 1, 0, 1, 0, 0, 0, -362, 1, '', 'boss_fta_azshara', 12340
),
(
  939003, 'Mannoroth', 'Well of Eternity', 73, 73, 1, 14, 0, 3, 1, 3, 1, 1.14286, 2000, 2000, 16, 421.7185029, 1, 1,
  0, 1, 0, 0, 0, -362, 1, '', 'boss_fta_mannoroth', 12340
),
(
  939004, 'Captain Varo''then', 'Well of Eternity', 73, 73, 1, 14, 0, 1, 1, 7, 1, 1.14286, 2000, 2000, 9.2,
  85.6615709, 1, 1, 0, 1, 0, 0, 0, -362, 0, '', 'npc_fta_varothen', 12340
),
(
  939005, 'Illidan Stormrage', 'Well of Eternity', 73, 73, 1, 35, 1, 0, 1, 7, 1, 1.14286, 2000, 2000, 0,
  131.78703216, 1, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_raid_story', 12340
),
(
  939006, 'Illidan Stormrage', 'Well of Eternity', 73, 73, 1, 35, 1, 0, 1, 7, 1, 1.14286, 2000, 2000, 0,
  131.78703216, 1, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_raid_story', 12340
),
(
  939007, 'Tyrande Whisperwind', 'Well of Eternity', 73, 73, 1, 35, 1, 0, 1, 7, 1, 1.14286, 2000, 2000, 0,
  131.78703216, 1, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_raid_story', 12340
),
(
  939008, 'Malfurion Stormrage', 'Well of Eternity', 73, 73, 1, 35, 1, 0, 1, 7, 1, 1.14286, 2000, 2000, 0,
  131.78703216, 1, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_raid_story', 12340
),
(
  939009, 'Chromie', 'Well of Eternity', 70, 70, 1, 35, 1, 0, 1, 7, 1, 1.14286, 2000, 2000, 0, 143.14342972, 1, 1,
  0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_raid_story', 12340
),
(
  939010, 'Legion Portal Focus', 'Well of Eternity', 70, 70, 1, 35, 1, 0, 1, 10, 1, 1.14286, 2000, 2000, 0,
  143.14342972, 1, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_portal_focus', 12340
),
(
  939011, 'Legion Vanguard', 'Well of Eternity', 71, 71, 1, 14, 0, 1, 1, 3, 1, 1.14286, 2000, 2000, 5.5, 9.05166411,
  1, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_legion_soldier', 12340
),
(
  939012, 'Corrupted Highborne Arcanist', 'Well of Eternity', 71, 71, 1, 14, 0, 1, 8, 7, 1, 1.14286, 2000, 2000, 3,
  8.95166103, 8, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_legion_soldier', 12340
),
(
  939013, 'Dreadlord Defender', 'Well of Eternity', 72, 72, 1, 14, 0, 1, 1, 3, 1, 1.14286, 2000, 2000, 6,
  11.51761518, 1, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_legion_soldier', 12340
),
(
  939014, 'Doomguard Annihilator', 'Well of Eternity', 71, 71, 1, 14, 0, 1, 1, 3, 1, 1.14286, 2000, 2000, 5.5,
  9.05166411, 1, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_legion_soldier', 12340
),
(
  939015, 'Voracious Felhound', 'Well of Eternity', 70, 70, 1, 14, 0, 1, 1, 3, 1, 1.14286, 2000, 2000, 4,
  5.01002004, 1, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_legion_soldier', 12340
),
(
  939016, 'Abyssal Doombringer', 'Well of Eternity', 72, 72, 1, 14, 0, 1, 1, 3, 1, 1.14286, 2000, 2000, 8,
  27.100271, 1, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_legion_soldier', 12340
),
(
  939020, 'Eye of Peroth''arn', 'Well of Eternity', 70, 70, 1, 14, 0, 1, 8, 3, 1, 1.14286, 2000, 2000, 0, 8.1799591,
  8, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_hunting_eye', 12340
),
(
  939021, 'Enchanted Magus of Flame', 'Well of Eternity', 72, 72, 1, 14, 0, 1, 8, 7, 1, 1.14286, 2000, 2000, 5,
  34.84320557, 8, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_enchanted_magus', 12340
),
(
  939022, 'Enchanted Magus of Frost', 'Well of Eternity', 72, 72, 1, 14, 0, 1, 8, 7, 1, 1.14286, 2000, 2000, 5,
  34.84320557, 8, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_enchanted_magus', 12340
),
(
  939023, 'Enchanted Magus of Eternity', 'Well of Eternity', 72, 72, 1, 14, 0, 1, 8, 7, 1, 1.14286, 2000, 2000, 5,
  34.84320557, 8, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_enchanted_magus', 12340
),
(
  939024, 'Royal Focus', 'Well of Eternity', 70, 70, 1, 14, 0, 0, 1, 10, 1, 1.14286, 2000, 2000, 0, 4.29430289, 1,
  1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_royal_focus', 12340
),
(
  939025, 'Varo''then''s Magical Blade', 'Well of Eternity', 70, 70, 1, 35, 1, 0, 1, 10, 1, 1.14286, 2000, 2000, 0,
  14.31434297, 1, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_magical_blade', 12340
),
(
  939026, 'Legion Riftguard', 'Well of Eternity', 71, 71, 1, 14, 0, 1, 1, 3, 1, 1.14286, 2000, 2000, 5.5,
  9.05166411, 1, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_finale_demon', 12340
),
(
  939027, 'The Dragon Soul', 'Well of Eternity', 73, 73, 1, 35, 0, 0, 1, 10, 1, 1.14286, 2000, 2000, 0,
  131.78703216, 1, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_raid_ally', 12340
),
(
  939028, 'Neltharion', 'Well of Eternity', 73, 73, 1, 35, 0, 0, 1, 2, 1, 1.14286, 2000, 2000, 0, 131.78703216, 1,
  1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_raid_ally', 12340
),
(
  939029, 'Alexstrasza', 'Well of Eternity', 73, 73, 1, 35, 0, 0, 1, 2, 1, 1.14286, 2000, 2000, 0, 131.78703216, 1,
  1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_raid_ally', 12340
),
(
  939030, 'Ysera', 'Well of Eternity', 73, 73, 1, 35, 0, 0, 1, 2, 1, 1.14286, 2000, 2000, 0, 131.78703216, 1, 1, 0,
  1, 0, 0, 0, 0, 0, '', 'npc_fta_raid_ally', 12340
),
(
  939031, 'Soridormi', 'Well of Eternity', 73, 73, 1, 35, 0, 0, 1, 2, 1, 1.14286, 2000, 2000, 0, 131.78703216, 1, 1,
  0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_raid_ally', 12340
),
(
  939032, 'Whispers of the Old Gods', 'Well of Eternity', 73, 73, 1, 35, 0, 0, 1, 10, 1, 1.14286, 2000, 2000, 0,
  131.78703216, 1, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_raid_ally', 12340
);

DELETE FROM `creature_template_model` WHERE `CreatureID` BETWEEN 939000 AND 939016;
DELETE FROM `creature_template_model` WHERE `CreatureID` BETWEEN 939020 AND 939032;
INSERT INTO `creature_template_model` (
  `CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`, `Probability`, `VerifiedBuild`
) VALUES
(
  939000, 0, 939018, 1, 1, 12340
),
(
  939001, 0, 939000, 1, 1, 12340
),
(
  939002, 0, 939001, 1, 1, 12340
),
(
  939003, 0, 939005, 1, 1, 12340
),
(
  939004, 0, 939007, 1, 1, 12340
),
(
  939005, 0, 939002, 1, 1, 12340
),
(
  939006, 0, 939002, 1, 1, 12340
),
(
  939007, 0, 939003, 1, 1, 12340
),
(
  939008, 0, 939004, 1, 1, 12340
),
(
  939009, 0, 10008, 1, 1, 12340
),
(
  939010, 0, 22669, 1, 1, 12340
),
(
  939011, 0, 939011, 1, 1, 12340
),
(
  939012, 0, 939022, 1, 1, 12340
),
(
  939013, 0, 939015, 1, 1, 12340
),
(
  939014, 0, 939013, 1, 1, 12340
),
(
  939015, 0, 16313, 1, 1, 12340
),
(
  939016, 0, 939014, 1, 1, 12340
),
(
  939020, 0, 14430, 1, 1, 12340
),
(
  939021, 0, 939020, 1, 1, 12340
),
(
  939022, 0, 939021, 1, 1, 12340
),
(
  939023, 0, 939022, 1, 1, 12340
),
(
  939024, 0, 22669, 1, 1, 12340
),
(
  939025, 0, 939025, 1, 1, 12340
),
(
  939026, 0, 939010, 1, 1, 12340
),
(
  939027, 0, 939006, 1, 1, 12340
),
(
  939028, 0, 11380, 1, 1, 12340
),
(
  939029, 0, 27569, 1, 1, 12340
),
(
  939030, 0, 24808, 1, 1, 12340
),
(
  939031, 0, 939016, 1, 1, 12340
),
(
  939032, 0, 11686, 1, 1, 12340
);

DELETE FROM `creature_model_info` WHERE `DisplayID` IN (939008, 939018, 939020, 939021, 939022, 939005, 939006);
DELETE FROM `creature_model_info` WHERE `DisplayID` IN (939012, 939016, 939007, 939014, 939004, 939000, 939002);
DELETE FROM `creature_model_info` WHERE `DisplayID` IN (939025, 939015, 939013, 939001, 939010, 939003, 939011);
INSERT INTO `creature_model_info` (
  `DisplayID`, `BoundingRadius`, `CombatReach`, `Gender`, `DisplayID_Other_Gender`, `VerifiedBuild`
) VALUES
(
  939008, 1.12832, 1.4, 0, 0, 12340
),
(
  939018, 0.4596, 1.8, 0, 0, 12340
),
(
  939020, 0.5057, 1.95, 0, 0, 12340
),
(
  939021, 0.5057, 1.95, 0, 0, 12340
),
(
  939022, 0.5057, 1.95, 0, 0, 12340
),
(
  939005, 5, 15, 0, 0, 12340
),
(
  939006, 0, 0, 2, 0, 12340
),
(
  939012, 4, 4.8, 2, 0, 12340
),
(
  939016, 2, 20, 2, 0, 12340
),
(
  939007, 0.8558, 3.3, 0, 0, 12340
),
(
  939014, 3.5, 17.5, 2, 0, 12340
),
(
  939004, 0.5446, 2.1, 0, 0, 12340
),
(
  939000, 2.8, 5, 0, 0, 12340
),
(
  939002, 0.75, 6, 0, 0, 12340
),
(
  939025, 0, 0, 2, 0, 12340
),
(
  939015, 0.465, 1.5, 0, 0, 12340
),
(
  939013, 2, 2.4, 2, 0, 12340
),
(
  939001, 0.62, 2, 1, 0, 12340
),
(
  939010, 3.5, 7, 2, 0, 12340
),
(
  939003, 0.434, 1.4, 1, 0, 12340
),
(
  939011, 3.5, 7, 2, 0, 12340
);

DELETE FROM `creature_template_addon` WHERE `entry` BETWEEN 939000 AND 939016 OR `entry` BETWEEN 939020 AND 939032;

DELETE FROM `creature_equip_template` WHERE `CreatureID` IN (939004, 939005, 939006);
INSERT INTO `creature_equip_template` (
  `CreatureID`, `ID`, `ItemID1`, `ItemID2`, `ItemID3`, `VerifiedBuild`
) VALUES
(
  939004, 1, 29993, 0, 0, 12340
),
(
  939005, 1, 32837, 32838, 0, 12340
),
(
  939006, 1, 32837, 32838, 0, 12340
);

DELETE FROM `instance_template` WHERE `map` = 939;
INSERT INTO `instance_template` (
  `map`, `parent`, `script`, `allowMount`
) VALUES
(
  939, 0, 'instance_fta_well_of_eternity', 0
);

DELETE FROM `npc_text` WHERE `ID` = 939000;
INSERT INTO `npc_text` (
  `ID`, `text0_0`, `text0_1`, `Probability0`, `VerifiedBuild`
) VALUES
(
  939000,
  CONCAT(
    'The timeways converge upon the last hours of the Well of Eternity. Gather your r',
    'aid and choose your next step.'
  ),
  CONCAT(
    'The timeways converge upon the last hours of the Well of Eternity. Gather your r',
    'aid and choose your next step.'
  ),
  1, 12340
);

DELETE FROM `creature` WHERE `map` = 939 AND `guid` BETWEEN 9390000 AND 9390999 AND `id` BETWEEN 939000 AND 939032;
INSERT INTO `creature` (
  `guid`, `id`, `map`, `zoneId`, `areaId`, `spawnMask`, `phaseMask`, `equipment_id`, `position_x`, `position_y`,
  `position_z`, `orientation`, `spawntimesecs`, `wander_distance`, `curhealth`, `curmana`, `MovementType`,
  `VerifiedBuild`, `Comment`
) VALUES
(
  9390000, 939000, 939, 0, 0, 1, 1, 0, 3237.0, -5003.0, 194.093, 2.35619, 604800, 0, 1000000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390001, 939001, 939, 0, 0, 1, 1, 0, 3335.07, -4891.54, 181.16, 5.2883, 604800, 0, 1700000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390002, 939002, 939, 0, 0, 1, 1, 0, 3459.46, -5239.58, 230.658, 4.55531, 604800, 0, 1500000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390003, 939003, 939, 0, 0, 1, 1, 0, 3353.07, -5736.21, 17.8132, 1.53589, 604800, 0, 3200000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390004, 939005, 939, 0, 0, 1, 1, 1, 3244.0, -4990.0, 194.093, 2.35619, 604800, 0, 1000000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390005, 939006, 939, 0, 0, 1, 1, 1, 3125.57, -5551.72, 18.1208, 0.10472, 604800, 0, 1000000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390006, 939007, 939, 0, 0, 1, 1, 0, 3119.22, -5568.16, 19.3681, 5.63741, 604800, 0, 1000000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390007, 939008, 939, 0, 0, 1, 1, 0, 3125.55, -5557.31, 18.0941, 0.349066, 604800, 0, 1000000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390008, 939009, 939, 0, 0, 1, 1, 0, 3355.97, -5743.55, 15.242, 3.21141, 604800, 0, 1000000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390009, 939010, 939, 0, 0, 1, 1, 0, 3290.06, -4990.85, 181.157, 0.15708, 604800, 0, 1000000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390010, 939010, 939, 0, 0, 1, 1, 0, 3448.94, -4883.71, 181.128, 2.79253, 604800, 0, 1000000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390011, 939010, 939, 0, 0, 1, 1, 0, 3478.31, -4851.18, 193.777, 1.20428, 604800, 0, 1000000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390012, 939027, 939, 0, 0, 1, 1, 0, 3488.0, -5201.0, 234.0, 0, 604800, 0, 1000000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390013, 939028, 939, 0, 0, 1, 1, 0, 3520.0, -5208.0, 230.0, 3.14, 604800, 0, 1000000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390014, 939029, 939, 0, 0, 1, 1, 0, 3505.0, -5174.0, 230.0, 4.0, 604800, 0, 1000000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390015, 939030, 939, 0, 0, 1, 1, 0, 3470.0, -5168.0, 230.0, 5.0, 604800, 0, 1000000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390016, 939031, 939, 0, 0, 1, 1, 0, 3452.0, -5186.0, 230.0, 0, 604800, 0, 1000000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390017, 939032, 939, 0, 0, 1, 1, 0, 3488.0, -5201.0, 234.0, 0, 604800, 0, 1000000, 0, 0, 12340,
  'FTA Well of Eternity narrative actor'
),
(
  9390018, 939013, 939, 0, 0, 1, 1, 0, 3205.73, -4946.15, 189.608, 2.67035, 604800, 0, 85000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390019, 939013, 939, 0, 0, 1, 1, 0, 3197.79, -4950.24, 189.608, 1.51844, 604800, 0, 85000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390020, 939012, 939, 0, 0, 1, 1, 0, 3198.97, -4942.58, 189.608, 2.25148, 604800, 0, 45000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390021, 939013, 939, 0, 0, 1, 1, 0, 3286.04, -4982.76, 181.16, 1.76278, 604800, 0, 85000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390022, 939012, 939, 0, 0, 1, 1, 0, 3293.68, -4986.12, 181.16, 4.31096, 604800, 0, 45000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390023, 939013, 939, 0, 0, 1, 1, 0, 3299.32, -4993.26, 181.16, 0.436332, 604800, 0, 85000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390024, 939012, 939, 0, 0, 1, 1, 0, 3444.1, -4886.3, 181.16, 0.733038, 604800, 0, 45000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390025, 939013, 939, 0, 0, 1, 1, 0, 3449.76, -4892.43, 181.16, 4.46804, 604800, 0, 85000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390026, 939013, 939, 0, 0, 1, 1, 0, 3441.77, -4877.5, 181.16, 3.14159, 604800, 0, 85000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390027, 939013, 939, 0, 0, 1, 1, 0, 3468.99, -4851.83, 194.215, 2.89725, 604800, 0, 85000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390028, 939012, 939, 0, 0, 1, 1, 0, 3474.92, -4845.97, 194.215, 5.44543, 604800, 0, 45000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390029, 939013, 939, 0, 0, 1, 1, 0, 3483.64, -4843.35, 194.215, 1.5708, 604800, 0, 85000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390030, 939011, 939, 0, 0, 1, 1, 0, 3460.27, -5080.96, 213.648, 2.14675, 604800, 0, 65000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390031, 939011, 939, 0, 0, 1, 1, 0, 3454.3, -5084.91, 213.68, 2.14675, 604800, 0, 65000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390032, 939012, 939, 0, 0, 1, 1, 0, 3518.79, -5039.04, 213.68, 0.114981, 604800, 0, 45000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390033, 939012, 939, 0, 0, 1, 1, 0, 3522.75, -5040.73, 213.902, 4.662, 604800, 0, 45000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390034, 939012, 939, 0, 0, 1, 1, 0, 3520.57, -5043.59, 213.72, 1.02041, 604800, 0, 45000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390035, 939011, 939, 0, 0, 1, 1, 0, 3536.25, -5201.64, 236.372, 0.567957, 604800, 0, 65000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390036, 939011, 939, 0, 0, 1, 1, 0, 3533.57, -5197.41, 236.37, 0.566734, 604800, 0, 65000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390037, 939014, 939, 0, 0, 1, 1, 0, 3215.21, -5580.36, 12.2709, 4.20346, 604800, 0, 65000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390038, 939014, 939, 0, 0, 1, 1, 0, 3203.23, -5596.89, 14.6802, 4.56716, 604800, 0, 65000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
),
(
  9390039, 939014, 939, 0, 0, 1, 1, 0, 3196.29, -5657.21, 18.1539, 3.46926, 604800, 0, 65000, 0, 0, 12340,
  'FTA Well of Eternity Legion pack'
);

DELETE FROM `gameobject_template` WHERE `entry` IN (939000, 939001, 939002);
INSERT INTO `gameobject_template` (
  `entry`, `type`, `displayId`, `name`, `size`, `Data0`, `Data1`, `Data3`, `Data11`, `Data13`, `Data15`,
  `ScriptName`, `VerifiedBuild`
) VALUES
(
  939000, 2, 7095, 'Timeway Conduit', 1, 0, 0, 0, 0, 0, 0, 'go_fta_timeway', 12340
),
(
  939001, 3, 5744, 'Royal Cache of the Highborne', 1.2, 0, 939001, 1, 1, 1, 1, '', 12340
),
(
  939002, 3, 8628, 'Cache of the Ancient Aspects', 1.2, 0, 939002, 1, 1, 1, 1, '', 12340
);

DELETE FROM `gameobject_template_addon` WHERE `entry` IN (939000, 939001, 939002);
INSERT INTO `gameobject_template_addon` (
  `entry`, `faction`, `flags`, `mingold`, `maxgold`
) VALUES
(
  939000, 0, 0, 0, 0
),
(
  939001, 0, 18, 250000, 400000
),
(
  939002, 0, 18, 400000, 650000
);

DELETE FROM `gameobject` WHERE `map` = 939 AND `guid` BETWEEN 9390100 AND 9390105 AND `id` IN (939000, 939001, 939002);
INSERT INTO `gameobject` (
  `guid`, `id`, `map`, `zoneId`, `areaId`, `spawnMask`, `phaseMask`, `position_x`, `position_y`, `position_z`,
  `orientation`, `rotation0`, `rotation1`, `rotation2`, `rotation3`, `spawntimesecs`, `animprogress`, `state`,
  `VerifiedBuild`, `Comment`
) VALUES
(
  9390100, 939000, 939, 0, 0, 1, 1, 3242.5, -4998.0, 194.093, 0, 0, 0, 0.0, 1.0, 604800, 255, 1, 12340,
  'FTA Well of Eternity checkpoint or weekly cache'
),
(
  9390101, 939000, 939, 0, 0, 1, 1, 3324.0, -4885.0, 181.16, 0, 0, 0, 0.0, 1.0, 604800, 255, 1, 12340,
  'FTA Well of Eternity checkpoint or weekly cache'
),
(
  9390102, 939000, 939, 0, 0, 1, 1, 3487.29, -5194.99, 229.949, 0, 0, 0, 0.0, 1.0, 604800, 255, 1, 12340,
  'FTA Well of Eternity checkpoint or weekly cache'
),
(
  9390103, 939000, 939, 0, 0, 1, 1, 3062.66, -5561.66, 18.125, 0, 0, 0, 0.0, 1.0, 604800, 255, 1, 12340,
  'FTA Well of Eternity checkpoint or weekly cache'
),
(
  9390104, 939001, 939, 0, 0, 1, 1, 3455.0, -5250.0, 230.0, 0, 0, 0, 0.0, 1.0, 604800, 255, 1, 12340,
  'FTA Well of Eternity checkpoint or weekly cache'
),
(
  9390105, 939002, 939, 0, 0, 1, 1, 3352.0, -5744.0, 15.3, 0, 0, 0, 0.0, 1.0, 604800, 255, 1, 12340,
  'FTA Well of Eternity checkpoint or weekly cache'
);

DELETE FROM `creature_text` WHERE `CreatureID` IN (939000, 939001, 939002, 939003, 939004, 939005, 939006);
DELETE FROM `creature_text` WHERE `CreatureID` IN (939007, 939008, 939009, 939021, 939022, 939023, 939025);
DELETE FROM `creature_text` WHERE `CreatureID` IN (939028, 939029, 939030, 939032);
INSERT INTO `creature_text` (
  `CreatureID`, `GroupID`, `ID`, `Text`, `Type`, `Language`, `Probability`, `Emote`, `Duration`, `Sound`,
  `BroadcastTextId`, `TextRange`, `comment`
) VALUES
(
  939000, 0, 0,
  CONCAT(
    'I see you''ve arrived. This is the eve of the sundering, when the collapse of the',
    ' Well of Eternity fractured the continents of the world.'
  ),
  14, 0, 100, 0, 0, 25961, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939000, 1, 0, 'Here, we will snatch up the Dragon Soul before it is lost to the mists of time.', 14, 0, 100, 0, 0,
  25962, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939000, 2, 0, 'The Dragon Soul is safe once again. Quickly, into the time portal, before this world sunders!', 14,
  0, 100, 0, 0, 25960, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939000, 3, 0,
  CONCAT(
    'But first, you must bring down the protective wards of Azshara''s Highborne lacke',
    'ys. You will find them within the palace. I will scout on ahead.'
  ),
  14, 0, 100, 0, 0, 25963, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939000, 4, 0, 'Good luck, heroes!', 14, 0, 100, 0, 0, 25964, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939001, 0, 0, 'He is near, lurking in the shadows... I can sense it.', 12, 0, 100, 0, 0, 26118, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939001, 1, 0, 'You, Felguard.  Hold this area.', 12, 0, 100, 0, 0, 26120, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939001, 2, 0, 'The rest of you, secure the courtyard.', 12, 0, 100, 0, 0, 26121, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939001, 3, 0, 'Who shut down the portals? Clever little worms.', 12, 0, 100, 0, 0, 26127, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939001, 4, 0, 'None will reach the palace without besting Peroth''arn, first of fel-touched!', 12, 0, 100, 0, 0,
  26128, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939001, 5, 0, 'No mortal may stand before me and live!', 12, 0, 100, 0, 0, 26112, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939001, 6, 0, 'Your essence... is MINE.', 12, 0, 100, 0, 0, 26132, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939001, 7, 0, 'The shadows serve ME, now...', 12, 0, 100, 0, 0, 26133, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939001, 8, 0, '%s vanishes into the shadows!', 41, 0, 100, 0, 0, 0, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939001, 9, 0, 'Cower in hiding, heh.', 12, 0, 100, 0, 0, 26126, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939001, 10, 0, 'I can see you.', 12, 0, 100, 0, 0, 26122, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939001, 11, 0, '%s ambushes his helpless prey!', 41, 0, 100, 0, 0, 0, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939001, 12, 0, 'ENOUGH! It is time to end this game!', 12, 0, 100, 0, 0, 26117, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939001, 13, 0, 'Nooooo... how can this be?', 12, 0, 100, 0, 0, 26113, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939002, 0, 0, 'Ah, welcome. You are here to join us in the coming celebration? No? A pity.', 14, 0, 100, 274, 0,
  26013, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939002, 1, 0, 'I have no time for such diversions. Keepers of Eternity, will you stand for your queen?', 14, 0,
  100, 274, 0, 26027, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939002, 2, 0, 'Still these strangers would oppose your queen''s will. Who will stop them?', 14, 0, 100, 1, 0,
  26028, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939002, 2, 1, 'I beseech of you, my beloved subjects: Put an end to these miscreants.', 14, 0, 100, 5, 0, 26029,
  0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939002, 3, 0, 'Serve Azshara, puppets, and rejoice.', 14, 0, 100, 273, 0, 26026, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939002, 4, 0, 'Azshara gathers the will of the court! Destroy the royal focus before her decree is complete!', 41,
  0, 100, 0, 0, 0, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939002, 5, 0, 'Bold of you, to strike a queen. A lesser monarch might be enraged.', 14, 0, 100, 5, 0, 26014, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939002, 6, 0, 'Enough! As much as I adore playing hostess, I have more pressing matters to attend to.', 14, 0,
  100, 5, 0, 26017, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939002, 7, 0, 'Riders, to me!', 14, 0, 100, 25, 0, 26018, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939002, 8, 0, 'My noble Varo''then, do return and dispose of this murderous band.', 12, 0, 100, 25, 0, 26019, 0,
  3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939003, 0, 0, 'Varo''then, see that I am not disrupted by this rabble!', 14, 0, 100, 0, 0, 26480, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939003, 1, 0, 'Come Stormrage, and I will show you what happens to those that betray the lord of the Legion!', 14,
  0, 100, 0, 0, 26478, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939003, 2, 0, '%s begins to cast Fel Firestorm!', 41, 0, 100, 0, 0, 0, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939003, 3, 0, '[Demonic] Amanare maev il azgalada zila ashj ashj zila enkil!', 14, 0, 100, 0, 0, 26488, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939003, 4, 0, 'Rrraaaghhh!!', 14, 0, 100, 0, 0, 26482, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939003, 5, 0,
  CONCAT(
    'Lord Sargeras, I will not fail you! Sweep your molten fist through this world, s',
    'o that it may be reborn in flames and darkness!'
  ),
  14, 0, 100, 0, 0, 26481, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939003, 6, 0, 'Felguard pour forth from the demon portal!', 41, 0, 100, 0, 0, 0, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939003, 7, 0,
  CONCAT(
    'Yes...yes! I can feel his burning eyes upon me, he is close...so close! And then',
    ' your world will be unmade, your lives as nothing!'
  ),
  14, 0, 100, 0, 0, 26484, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939003, 8, 0, 'Infernals rain from the sky!', 41, 0, 100, 0, 0, 0, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939003, 9, 0,
  CONCAT(
    'No...no! This victory will not be ripped from my grasp! I will not return to him',
    ' in failure! I will not be torn from this pitiful world! No...NOOOOOOOO!!!'
  ),
  14, 0, 100, 0, 0, 26479, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939004, 0, 0, 'Highguard, to arms! For your queen! For Azshara!', 14, 0, 100, 0, 0, 26137, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939004, 1, 0, 'For you, Azshara.', 12, 0, 100, 0, 0, 26134, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939004, 2, 0, 'Light of lights...I have failed you. I am sorry...my Azshara...', 12, 0, 100, 0, 0, 26135, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 0, 0, 'Over here, in the shadows.', 12, 0, 100, 0, 0, 26076, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 1, 0, 'I think we stand a better chance fighting alongside one another.', 12, 0, 100, 0, 0, 26525, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 2, 0, 'We now hide in shadows, hidden from our enemies.', 12, 0, 100, 0, 0, 26054, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 3, 0, 'Come with me if you''d like to live long enough to see me save this world!', 12, 0, 100, 0, 0,
  26065, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 4, 0, 'I''ve seen a single Guardian Demon slaughter a hundred elves.  Tread lightly.', 12, 0, 100, 0, 0,
  26068, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 5, 0, 'I will hold them back so we can get past. Be ready.', 12, 0, 100, 0, 0, 26063, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 6, 0, 'My magic is fading. I''m going through!', 12, 0, 100, 0, 0, 26064, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 7, 0, 'Attack. I don''t like to be kept waiting.', 12, 0, 100, 0, 0, 26081, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 8, 0, 'Death to the Legion!', 12, 0, 100, 0, 0, 26056, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 9, 0, 'Destroy the portal energy focus!', 12, 0, 100, 0, 0, 26105, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 10, 0, 'We''re leaving. Stay close.', 12, 0, 100, 0, 0, 26055, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 11, 0, 'They come endlessly from the palace.', 12, 0, 100, 0, 0, 26069, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 12, 0, 'I''ll let you have the first kill.  Don''t make me regret that.', 12, 0, 100, 0, 0, 26082, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 13, 0, 'Smash the crystal. We need to move.', 12, 0, 100, 0, 0, 26104, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 14, 0, 'The stench of sulfur and brimstone... These portals are as foul as the demons themselves.', 12, 0,
  100, 0, 0, 26070, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 15, 0, 'Cut this one down from the shadows.', 12, 0, 100, 0, 0, 26071, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 16, 0, 'Let us shut down this final portal and finish this.', 12, 0, 100, 0, 0, 26072, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 17, 0, 'Destroy the crystal so we can move on.', 12, 0, 100, 0, 0, 26103, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 18, 0, 'The demons should all be leaving. We will be at the palace in no time.', 12, 0, 100, 0, 0, 26073,
  0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 19, 0, 'The demons are no longer pouring from the palace. We can move ahead.', 12, 0, 100, 0, 0, 26074, 0,
  3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 20, 0, 'Too easy.', 12, 0, 100, 0, 0, 26075, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 21, 0, 'Another demon, ready to be slaughtered.', 12, 0, 100, 0, 0, 26050, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 22, 0, 'Nothing will stop me. Not even you, demon.', 12, 0, 100, 0, 0, 26049, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 23, 0, 'Your magic is pathetic. Let me show you mine.', 12, 0, 100, 0, 0, 26053, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 24, 0, 'Return to the shadows!', 12, 0, 100, 0, 0, 26048, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 25, 0, 'My strength returns.', 12, 0, 100, 0, 0, 26102, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 26, 0, 'The hunter became the prey.', 12, 0, 100, 0, 0, 26051, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 27, 0, 'You did well, but for now I must continue alone.  Good hunting.', 12, 0, 100, 0, 0, 26052, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939005, 28, 0, 'Waiting to attack...', 12, 0, 100, 0, 0, 26100, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 0, 0, 'Can you close the portal, brother?', 12, 0, 100, 0, 0, 26084, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 1, 0, 'Very well, we shall break it for you.', 12, 0, 100, 0, 0, 26086, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 2, 0, 'Let them come.', 12, 0, 100, 0, 0, 26085, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 3, 0, 'Weak, pitiful creatures. Hardly worthy of being called a legion.', 12, 0, 100, 0, 0, 26088, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 4, 0, 'Oh this will be fun...', 12, 0, 100, 0, 0, 26089, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 5, 0, 'Wait, I have an idea.', 12, 0, 100, 0, 0, 26090, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 6, 0, 'What our people could not.', 12, 0, 100, 0, 0, 26091, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 7, 0, '%s splashes the Waters of Eternity over himself!', 41, 0, 100, 0, 0, 0, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 8, 0, 'Yes...YES. I can feel the raw power of the Well of Eternity! It is time to end this charade!', 12,
  0, 100, 0, 0, 26092, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 9, 0,
  CONCAT(
    'They are not where they appear to be!  Strike in an area, it is the only way to ',
    'uncover the real one!'
  ),
  12, 0, 100, 0, 0, 26093, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 10, 0, 'Handle Varo''then. Mannoroth is mine.', 12, 0, 100, 0, 0, 26094, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 11, 0, 'The sword has pierced his infernal armor! Strike him down!', 14, 0, 100, 0, 0, 26095, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 12, 0, 'A massive demonic portal opens nearby!', 41, 0, 100, 0, 0, 0, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 13, 0,
  CONCAT(
    'He is still connected to the Well somehow! Focus your attacks on Mannoroth, we m',
    'ust disrupt his concentration!'
  ),
  14, 0, 100, 0, 0, 26099, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 14, 0, 'The artifact!', 14, 0, 100, 0, 0, 26059, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 15, 0, 'Brother. A timely arrival...', 12, 0, 100, 0, 0, 26060, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 16, 0,
  CONCAT(
    'Aye. It''s been twisted and turned by too many spells. The fuss we - especially y',
    'ou - made with the portal was too much! The same spell that sent the Burning Leg',
    'ion back into their foul realm now works on the well! It''s devouring itself and ',
    'taking its surroundings with it! Fascinating, isn''t it?'
  ),
  12, 0, 100, 0, 0, 26061, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939006, 17, 0,
  CONCAT(
    'If you''ve a way out of here, we should probably use it! I''ve tried casting mysel',
    'f and Tyrande out of here, but the well is too much in flux!'
  ),
  12, 0, 100, 0, 0, 26062, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 0, 0, 'He knows what we attempt. We have not much time, the forest crawls with his demons.', 12, 0, 100,
  0, 0, 25993, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 1, 0, 'Mother moon, guide us through this darkness.', 12, 0, 100, 0, 0, 25994, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 2, 0, 'Illidan, what is in that vial? What are you doing?', 12, 0, 100, 0, 0, 25995, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 3, 0, 'I cannot strike them!  What is this demon magic?', 12, 0, 100, 0, 0, 25996, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 4, 0, 'I will handle the demons. Elune, guide my arrows!', 12, 0, 100, 0, 0, 25997, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 5, 0, 'Light of Elune, save me!', 14, 0, 100, 0, 0, 25998, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 6, 0, 'Tyrande is overwhelmed! Use the Blessing of Elune to drive the demons back!', 41, 0, 100, 0, 0, 0,
  0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 7, 0, 'Tyrande can hold her own once again!', 41, 0, 100, 0, 0, 0, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 8, 0, 'I will hold them back for now!', 14, 0, 100, 0, 0, 25999, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 9, 0,
  CONCAT(
    'Illidan, I am out of arrows! Moon goddess, protect us from the darkness, that we',
    ' may see your light again another night!'
  ),
  12, 0, 100, 0, 0, 26000, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 10, 0, 'Tyrande is imbued with the shining light of the Moon Goddess!', 41, 0, 100, 0, 0, 0, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 11, 0, 'There are too many of them!', 14, 0, 100, 22, 0, 26004, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 12, 0, 'Tyrande collapses!  The Light of Elune winks out!', 41, 0, 100, 0, 0, 0, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 13, 0, 'Malfurion, he has done it! The portal is collapsing!', 12, 0, 100, 0, 0, 26003, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 14, 0, 'Malfurion...', 12, 0, 100, 0, 0, 25989, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 15, 0, 'By the very edge...', 12, 0, 100, 1, 0, 25990, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939007, 16, 0,
  CONCAT(
    'I do not know who you are, but I thank you. Without your aid, our world would be',
    '...I do not wish to think about it. Moon goddess light your path.'
  ),
  12, 0, 100, 1, 0, 25991, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939008, 0, 0, 'It is being maintained by the will of a powerful demon...Mannoroth.', 12, 0, 100, 0, 0, 26494, 0,
  3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939008, 1, 0, 'I cannot break his will alone...', 12, 0, 100, 0, 0, 26495, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939008, 2, 0,
  CONCAT(
    'The Dragon Soul''s link to the portal has been broken!  The Soul plummets downwar',
    'ds towards the Well!'
  ),
  41, 0, 100, 0, 0, 0, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939008, 3, 0, 'Hush, Tyrande. Where is Illidan?', 12, 0, 100, 1, 0, 26490, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939008, 4, 0, 'Illidan! The well is out of control!', 14, 0, 100, 22, 0, 26491, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939008, 5, 0,
  CONCAT(
    'Not if we''re caught up in it! Why weren''t you running? What have you been doing ',
    'with your hand in the Well?'
  ),
  12, 0, 100, 6, 0, 26492, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939008, 6, 0, 'This way!', 14, 0, 100, 22, 0, 26493, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939009, 0, 0, 'Did I miss anything? Oh WOW!', 12, 0, 100, 0, 0, 0, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939009, 1, 0, 'We''ve gathered up some items from this time period. I hope this helps!', 12, 0, 100, 0, 0, 0, 0,
  3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939021, 0, 0, 'I pray that the Light of a Thousand Moons will grant me this honor.', 14, 0, 100, 0, 0, 26042, 0,
  3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939021, 1, 0, 'Yes, Light of Lights! My life is yours!', 14, 0, 100, 0, 0, 26513, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939021, 2, 0, 'The Flower of Life calls upon me. I WILL NOT fail you, my Queen.', 14, 0, 100, 0, 0, 26047, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939022, 0, 0, 'I pray that the Light of a Thousand Moons will grant me this honor.', 14, 0, 100, 0, 0, 26042, 0,
  3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939022, 1, 0, 'Yes, Light of Lights! My life is yours!', 14, 0, 100, 0, 0, 26513, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939022, 2, 0, 'The Flower of Life calls upon me. I WILL NOT fail you, my Queen.', 14, 0, 100, 0, 0, 26047, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939023, 0, 0, 'I pray that the Light of a Thousand Moons will grant me this honor.', 14, 0, 100, 0, 0, 26042, 0,
  3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939023, 1, 0, 'Yes, Light of Lights! My life is yours!', 14, 0, 100, 0, 0, 26513, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939023, 2, 0, 'The Flower of Life calls upon me. I WILL NOT fail you, my Queen.', 14, 0, 100, 0, 0, 26047, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939025, 0, 0, 'Varo''then''s magical sword falls to the ground!', 41, 0, 100, 0, 0, 0, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939028, 0, 0, 'How DARE you touch my creation?! It is mine...mine...MINE!', 14, 0, 100, 0, 0, 26107, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939028, 1, 0, 'IT IS MINE!!', 14, 0, 100, 0, 0, 26108, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939028, 2, 0, 'I WILL NOT BE DENIED!', 14, 0, 100, 0, 0, 26109, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939029, 0, 0,
  CONCAT(
    'Come sister, it is time to end this. We will cleanse the Dragon Soul of the Old ',
    'Gods'' dark influence!'
  ),
  14, 0, 100, 0, 0, 26508, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939029, 1, 0, 'Neltharion! What have you done? You have doomed us all to the madness of the Old Gods!', 14, 0,
  100, 0, 0, 26509, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939029, 2, 0, 'The power of the Soul is tearing him apart!', 14, 0, 100, 0, 0, 26510, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939030, 0, 0, 'It is too powerful!', 14, 0, 100, 0, 0, 26150, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939030, 1, 0, 'He is lost to us, sister. He is Neltharion no longer.', 14, 0, 100, 0, 0, 26151, 0, 3,
  'FTA WoE authentic Cataclysm dialogue'
),
(
  939032, 0, 0, 'Nooooo...away...', 14, 0, 100, 0, 0, 26110, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
),
(
  939032, 1, 0, 'AWAY!', 14, 0, 100, 0, 0, 26111, 0, 3, 'FTA WoE authentic Cataclysm dialogue'
);

DELETE FROM `item_template` WHERE `entry` BETWEEN 939200 AND 939211;
INSERT INTO `item_template` (
  `entry`, `class`, `subclass`, `SoundOverrideSubclass`, `name`, `displayid`, `Quality`, `Flags`, `FlagsExtra`,
  `BuyCount`, `BuyPrice`, `SellPrice`, `InventoryType`, `AllowableClass`, `AllowableRace`, `ItemLevel`,
  `RequiredLevel`, `RequiredSkill`, `RequiredSkillRank`, `requiredspell`, `requiredhonorrank`, `RequiredCityRank`,
  `RequiredReputationFaction`, `RequiredReputationRank`, `maxcount`, `stackable`, `ContainerSlots`, `stat_type1`,
  `stat_value1`, `stat_type2`, `stat_value2`, `stat_type3`, `stat_value3`, `stat_type4`, `stat_value4`,
  `stat_type5`, `stat_value5`, `stat_type6`, `stat_value6`, `stat_type7`, `stat_value7`, `stat_type8`,
  `stat_value8`, `stat_type9`, `stat_value9`, `stat_type10`, `stat_value10`, `ScalingStatDistribution`,
  `ScalingStatValue`, `dmg_min1`, `dmg_max1`, `dmg_type1`, `dmg_min2`, `dmg_max2`, `dmg_type2`, `armor`, `holy_res`,
  `fire_res`, `nature_res`, `frost_res`, `shadow_res`, `arcane_res`, `delay`, `ammo_type`, `RangedModRange`,
  `spellid_1`, `spelltrigger_1`, `spellcharges_1`, `spellppmRate_1`, `spellcooldown_1`, `spellcategory_1`,
  `spellcategorycooldown_1`, `spellid_2`, `spelltrigger_2`, `spellcharges_2`, `spellppmRate_2`, `spellcooldown_2`,
  `spellcategory_2`, `spellcategorycooldown_2`, `spellid_3`, `spelltrigger_3`, `spellcharges_3`, `spellppmRate_3`,
  `spellcooldown_3`, `spellcategory_3`, `spellcategorycooldown_3`, `spellid_4`, `spelltrigger_4`, `spellcharges_4`,
  `spellppmRate_4`, `spellcooldown_4`, `spellcategory_4`, `spellcategorycooldown_4`, `spellid_5`, `spelltrigger_5`,
  `spellcharges_5`, `spellppmRate_5`, `spellcooldown_5`, `spellcategory_5`, `spellcategorycooldown_5`, `bonding`,
  `description`, `PageText`, `LanguageID`, `PageMaterial`, `startquest`, `lockid`, `Material`, `sheath`,
  `RandomProperty`, `RandomSuffix`, `block`, `itemset`, `MaxDurability`, `area`, `Map`, `BagFamily`,
  `TotemCategory`, `socketColor_1`, `socketContent_1`, `socketColor_2`, `socketContent_2`, `socketColor_3`,
  `socketContent_3`, `socketBonus`, `GemProperties`, `RequiredDisenchantSkill`, `ArmorDamageModifier`, `duration`,
  `ItemLimitCategory`, `HolidayId`, `ScriptName`, `DisenchantID`, `FoodType`, `minMoneyLoot`, `maxMoneyLoot`,
  `flagsCustom`, `VerifiedBuild`
) VALUES
(
  939200, 2, 7, -1, 'Runeblade of the First Betrayer', 45232, 4, 0, 0, 1, 695408, 139081, 13, -1, -1, 141, 70, 0, 0,
  0, 0, 0, 0, 0, 0, 1, 0, 7, 34, 12, 21, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 112, 209, 0, 0, 0, 0,
  308, 0, 0, 0, 0, 0, 0, 1600, 0, 0, 0, 1, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0,
  0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 1, 'Recovered from the last hours of the Well of Eternity.', 0, 0, 0, 0, 0,
  1, 1, 0, 0, 0, 0, 105, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340
),
(
  939201, 2, 2, -1, 'Courtyard Sentinel''s Longbow', 43834, 4, 4096, 0, 1, 539425, 107885, 15, -1, -1, 141, 70, 0,
  0, 0, 0, 0, 0, 0, 0, 1, 0, 7, 17, 32, 17, 38, 38, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 217, 327, 0, 0,
  0, 0, 0, 0, 0, 0, 0, 0, 0, 3000, 2, 100, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0,
  0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 1, 'Recovered from the last hours of the Well of Eternity.', 0, 0, 0, 0,
  0, 2, 0, 0, 0, 0, 0, 90, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340
),
(
  939202, 2, 4, -1, 'Moonlit Scepter of the Resistance', 47438, 4, 528384, 0, 1, 727011, 145402, 21, -1, -1, 141,
  70, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 5, 20, 7, 28, 45, 260, 43, 14, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 20.9,
  135.9, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1900, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0,
  -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 1, 'Recovered from the last hours of the Well of Eternity.', 0,
  0, 0, 0, 0, 1, 3, 0, 0, 0, 0, 105, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 300, -59, 0, 0, 0, '', 67, 0, 0, 0, 0,
  12340
),
(
  939203, 4, 0, -1, 'Chronicle of the Fallen Court', 45211, 4, 0, 0, 1, 1015299, 203059, 23, -1, -1, 141, 70, 0, 0,
  0, 0, 0, 0, 0, 0, 1, 0, 7, 16, 32, 23, 31, 17, 5, 12, 45, 42, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
  0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0,
  -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 1, 'Recovered from the last hours of the Well of Eternity.', 0, 0, 0, 0, 0, 3,
  0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340
),
(
  939204, 4, 4, -1, 'Breastplate of the Unbowed', 45658, 4, 4096, 0, 1, 0, 0, 5, -1, -1, 146, 70, 0, 0, 0, 0, 0, 0,
  0, 0, 1, 0, 14, 28, 4, 37, 7, 71, 12, 37, 15, 23, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1825, 0,
  0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, -1, 0, -1, 0, 1, 0, 0, -1, 0, -1, 0, 1, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0,
  -1, 0, 0, 0, 0, -1, 0, -1, 1, 'Recovered from the last hours of the Well of Eternity.', 0, 0, 0, 0, 0, 1, 0, 0, 0,
  0, 0, 165, 0, 0, 0, 0, 2, 0, 2, 0, 4, 0, 2868, 0, 300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340
),
(
  939205, 4, 1, -1, 'Vestments of the Last Highborne', 45119, 4, 4096, 0, 1, 0, 0, 20, -1, -1, 146, 70, 0, 0, 0, 0,
  0, 0, 0, 0, 1, 0, 7, 36, 5, 39, 6, 31, 32, 17, 31, 9, 45, 85, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 244,
  0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, -1, 0, -1, 0, 1, 0, 0, -1, 0, -1, 0, 1, 0, 0, -1, 0,
  -1, 0, 0, 0, 0, -1, 0, -1, 1, 'Recovered from the last hours of the Well of Eternity.', 0, 0, 0, 0, 0, 7, 0, 0, 0,
  0, 0, 100, 0, 0, 0, 0, 4, 0, 4, 0, 8, 0, 2889, 0, 300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340
),
(
  939206, 4, 3, -1, 'Raiment of Elune''s Vigil', 45668, 4, 4096, 0, 1, 0, 0, 20, -1, -1, 146, 70, 0, 0, 0, 0, 0, 0,
  0, 0, 1, 0, 7, 48, 5, 32, 45, 84, 43, 18, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1022, 0, 0,
  0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0,
  0, 0, -1, 0, -1, 1, 'Recovered from the last hours of the Well of Eternity.', 0, 0, 0, 0, 0, 5, 0, 0, 0, 0, 0,
  140, 0, 0, 0, 0, 8, 0, 8, 0, 4, 0, 2865, 0, 300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340
),
(
  939207, 4, 2, -1, 'Shadowwalker''s Hauberk', 45425, 4, 4096, 0, 1, 0, 0, 5, -1, -1, 146, 70, 0, 0, 0, 0, 0, 0, 0,
  0, 1, 0, 3, 44, 7, 55, 32, 27, 31, 14, 38, 91, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 459, 0, 0, 0,
  0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, -1, 0, -1, 0, 1, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0,
  0, 0, -1, 0, -1, 1, 'Recovered from the last hours of the Well of Eternity.', 0, 0, 0, 0, 0, 8, 0, 0, 0, 0, 0,
  120, 0, 0, 0, 0, 4, 0, 4, 0, 8, 0, 2936, 0, 300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340
),
(
  939208, 2, 8, -1, 'Varo''then''s Oathblade', 45776, 4, 0, 0, 1, 978692, 195738, 17, -1, -1, 151, 70, 0, 0, 0, 0,
  0, 0, 0, 0, 1, 0, 4, 82, 7, 49, 44, 52, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 386, 580, 0, 0, 0, 0, 0,
  0, 0, 0, 0, 0, 0, 3500, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1,
  0, -1, 0, 0, 0, 0, -1, 0, -1, 1, 'Recovered from the last hours of the Well of Eternity.', 0, 0, 0, 0, 0, 1, 1, 0,
  0, 0, 0, 120, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340
),
(
  939209, 4, 6, -1, 'Aegis of the Shattered Portal', 45653, 4, 0, 0, 1, 472692, 94538, 14, -1, -1, 151, 70, 0, 0, 0,
  0, 0, 0, 0, 0, 1, 0, 7, 62, 12, 29, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 6336,
  0, 0, 0, 0, 0, 0, 0, 0, 0, 40407, 1, 0, 0, -1, 0, -1, 0, 1, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0,
  -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 1, 'Recovered from the last hours of the Well of Eternity.', 0, 0, 0, 0, 0, 6,
  4, 0, 0, 174, 0, 120, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 300, 0, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340
),
(
  939210, 2, 4, -1, 'Tyrande''s Starlit Spire', 45365, 4, 0, 0, 1, 716358, 143271, 21, -1, -1, 151, 70, 0, 0, 0, 0,
  0, 0, 0, 0, 1, 0, 7, 22, 5, 15, 45, 300, 43, 8, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 16.36, 131.36, 0, 0, 0,
  0, 0, 0, 0, 0, 0, 0, 0, 1800, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 40971, 1, 0, 0, -1, 0, -1, 0, 0, 0,
  0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 1, 'Recovered from the last hours of the Well of Eternity.', 0, 0, 0, 0, 0,
  1, 3, 0, 0, 0, 0, 105, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 300, -64.8, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340
),
(
  939211, 2, 10, -1, 'Branch of the Ancient Well', 45161, 4, 0, 0, 1, 919743, 183948, 17, -1, -1, 151, 70, 0, 0, 0,
  0, 0, 0, 0, 0, 1, 0, 7, 70, 5, 47, 32, 40, 36, 61, 45, 289, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 145.64, 322.64, 0,
  0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3200, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, 0,
  0, 0, -1, 0, -1, 0, 0, 0, 0, -1, 0, -1, 1, 'Recovered from the last hours of the Well of Eternity.', 0, 0, 0, 0,
  0, 2, 2, 0, 0, 0, 0, 120, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 300, -64.8, 0, 0, 0, '', 67, 0, 0, 0, 0, 12340
);

DELETE FROM `reference_loot_template` WHERE `Entry` BETWEEN 939200 AND 939202;
INSERT INTO `reference_loot_template` (
  `Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`, `MinCount`, `MaxCount`, `Comment`
) VALUES
(
  939200, 939200, 0, 0, 0, 1, 1, 1, 1, 'FTA WoE equal-chance raid reward pool'
),
(
  939200, 939201, 0, 0, 0, 1, 1, 1, 1, 'FTA WoE equal-chance raid reward pool'
),
(
  939200, 939202, 0, 0, 0, 1, 1, 1, 1, 'FTA WoE equal-chance raid reward pool'
),
(
  939200, 939203, 0, 0, 0, 1, 1, 1, 1, 'FTA WoE equal-chance raid reward pool'
),
(
  939201, 939204, 0, 0, 0, 1, 1, 1, 1, 'FTA WoE equal-chance raid reward pool'
),
(
  939201, 939205, 0, 0, 0, 1, 1, 1, 1, 'FTA WoE equal-chance raid reward pool'
),
(
  939201, 939206, 0, 0, 0, 1, 1, 1, 1, 'FTA WoE equal-chance raid reward pool'
),
(
  939201, 939207, 0, 0, 0, 1, 1, 1, 1, 'FTA WoE equal-chance raid reward pool'
),
(
  939202, 939208, 0, 0, 0, 1, 1, 1, 1, 'FTA WoE equal-chance raid reward pool'
),
(
  939202, 939209, 0, 0, 0, 1, 1, 1, 1, 'FTA WoE equal-chance raid reward pool'
),
(
  939202, 939210, 0, 0, 0, 1, 1, 1, 1, 'FTA WoE equal-chance raid reward pool'
),
(
  939202, 939211, 0, 0, 0, 1, 1, 1, 1, 'FTA WoE equal-chance raid reward pool'
);

DELETE FROM `creature_loot_template` WHERE `Entry` = 939001;
INSERT INTO `creature_loot_template` (
  `Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`, `MinCount`, `MaxCount`, `Comment`
) VALUES
(
  939001, 1, 939200, 100, 0, 1, 0, 2, 2, 'FTA WoE two guaranteed raid rewards'
),
(
  939001, 2, 939200, 25, 0, 1, 0, 1, 1, 'FTA WoE optional third raid reward'
);

DELETE FROM `gameobject_loot_template` WHERE `Entry` IN (939001, 939002);
INSERT INTO `gameobject_loot_template` (
  `Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`, `MinCount`, `MaxCount`, `Comment`
) VALUES
(
  939001, 1, 939201, 100, 0, 1, 0, 2, 2, 'FTA WoE two guaranteed raid rewards'
),
(
  939001, 2, 939201, 25, 0, 1, 0, 1, 1, 'FTA WoE optional third raid reward'
),
(
  939002, 1, 939202, 100, 0, 1, 0, 2, 2, 'FTA WoE two guaranteed raid rewards'
),
(
  939002, 2, 939202, 25, 0, 1, 0, 1, 1, 'FTA WoE optional third raid reward'
);

COMMIT;
