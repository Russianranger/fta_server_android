-- Spread the 11 approved early class abilities through levels 20-50; keep the toolkit available by 60.
-- Apply after the Seed and Warlock progression updates, with matching DBCs and a rebuilt worldserver.

DELETE FROM `trainer_spell` WHERE `SpellId` IN (601300, 601301, 601307, 601308, 601309, 601310);
DELETE FROM `trainer_spell` WHERE `SpellId` IN (601315, 601316, 601317, 601318, 601319, 601324);
DELETE FROM `trainer_spell` WHERE `SpellId` IN (601325, 601331, 601332, 601333, 601360, 601361);
DELETE FROM `trainer_spell` WHERE `SpellId` IN (601362, 601366, 601367, 601372, 601373, 601374);
DELETE FROM `trainer_spell` WHERE `SpellId` IN (601375, 601380, 601381, 601382, 601384, 601385);
DELETE FROM `trainer_spell` WHERE `SpellId` IN (601391, 601392, 601393, 601400, 601401, 601402);
DELETE FROM `trainer_spell` WHERE `SpellId` IN (601403, 601408, 601409, 601410, 601411, 601412);
DELETE FROM `trainer_spell` WHERE `SpellId` IN (601431, 601432, 601433, 601435, 601436);

-- Commanding Shout: the existing level-20 spell becomes rank one.
UPDATE `trainer_spell` SET `ReqLevel` = 20, `ReqAbility1` = 0, `ReqAbility2` = 0, `ReqAbility3` = 0
WHERE `SpellId` = 601302;
DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601300, 601302);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601300, 601301, 601302, 601303, 601304, 601305);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601306, 469, 47439, 47440);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601302, 601302, 1),
(601302, 601303, 2),
(601302, 601304, 3),
(601302, 601305, 4),
(601302, 601306, 5),
(601302, 469, 6),
(601302, 47439, 7),
(601302, 47440, 8);

-- Mind Sear: the existing level-40 spell becomes rank one.
UPDATE `trainer_spell` SET `ReqLevel` = 40, `ReqAbility1` = 0, `ReqAbility2` = 0, `ReqAbility3` = 0
WHERE `SpellId` = 601311;
DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601307, 601311);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601307, 601308, 601309, 601310, 601311, 601312);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601313, 601314, 48045, 53023);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601311, 601311, 1),
(601311, 601312, 2),
(601311, 601313, 3),
(601311, 601314, 4),
(601311, 48045, 5),
(601311, 53023, 6);
DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601400, 601404);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601400, 601401, 601402, 601403, 601404, 601405);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601406, 601407, 49821, 53022);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601404, 601404, 1),
(601404, 601405, 2),
(601404, 601406, 3),
(601404, 601407, 4),
(601404, 49821, 5),
(601404, 53022, 6);

-- Divine Hymn: the existing level-50 spell becomes rank one.
UPDATE `trainer_spell` SET `ReqLevel` = 50, `ReqAbility1` = 0, `ReqAbility2` = 0, `ReqAbility3` = 0
WHERE `SpellId` = 601320;
DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601315, 601320);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601315, 601316, 601317, 601318, 601319, 601320);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (64843, 601321, 601322);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601320, 601320, 1),
(601320, 64843, 2),
(601320, 601321, 3),
(601320, 601322, 4);
DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601408, 601413);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601408, 601409, 601410, 601411, 601412, 601413);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (64844, 601414, 601415);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601413, 601413, 1),
(601413, 64844, 2),
(601413, 601414, 3),
(601413, 601415, 4);

-- Prayer of Mending: the existing level-20 spell becomes rank one.
UPDATE `trainer_spell` SET `ReqLevel` = 20, `ReqAbility1` = 0, `ReqAbility2` = 0, `ReqAbility3` = 0
WHERE `SpellId` = 601386;
DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601384, 601386);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601384, 601385, 601386, 601387, 601388, 601389);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601390, 33076, 48112, 48113);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601386, 601386, 1),
(601386, 601387, 2),
(601386, 601388, 3),
(601386, 601389, 4),
(601386, 601390, 5),
(601386, 33076, 6),
(601386, 48112, 7),
(601386, 48113, 8);
DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601435, 601437);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601435, 601436, 601437, 601438, 601439, 601440);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601441, 41635, 48110, 48111);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601437, 601437, 1),
(601437, 601438, 2),
(601437, 601439, 3),
(601437, 601440, 4),
(601437, 601441, 5),
(601437, 41635, 6),
(601437, 48110, 7),
(601437, 48111, 8);

-- Shadow Word: Death: the existing level-30 spell becomes rank one.
UPDATE `trainer_spell` SET `ReqLevel` = 30, `ReqAbility1` = 0, `ReqAbility2` = 0, `ReqAbility3` = 0
WHERE `SpellId` = 601394;
DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601391, 601394);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601391, 601392, 601393, 601394, 601395, 601396);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (32379, 32996, 48157, 48158);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601394, 601394, 1),
(601394, 601395, 2),
(601394, 601396, 3),
(601394, 32379, 4),
(601394, 32996, 5),
(601394, 48157, 6),
(601394, 48158, 7);

-- Lava Burst: the existing level-20 spell becomes rank one.
UPDATE `trainer_spell` SET `ReqLevel` = 20, `ReqAbility1` = 0, `ReqAbility2` = 0, `ReqAbility3` = 0
WHERE `SpellId` = 601326;
DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601324, 601326);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601324, 601325, 601326, 601327, 601328, 601329);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601330, 51505, 60043);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601326, 601326, 1),
(601326, 601327, 2),
(601326, 601328, 3),
(601326, 601329, 4),
(601326, 601330, 5),
(601326, 51505, 6),
(601326, 60043, 7);

-- Arcane Blast: the existing level-30 spell becomes rank one.
UPDATE `trainer_spell` SET `ReqLevel` = 30, `ReqAbility1` = 0, `ReqAbility2` = 0, `ReqAbility3` = 0
WHERE `SpellId` = 601334;
DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601331, 601334);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601331, 601332, 601333, 601334, 601335, 601336);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (30451, 42894, 42896, 42897);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601334, 601334, 1),
(601334, 601335, 2),
(601334, 601336, 3),
(601334, 30451, 4),
(601334, 42894, 5),
(601334, 42896, 6),
(601334, 42897, 7);

-- Lifebloom: the existing level-30 spell becomes rank one.
UPDATE `trainer_spell` SET `ReqLevel` = 30, `ReqAbility1` = 0, `ReqAbility2` = 0, `ReqAbility3` = 0
WHERE `SpellId` = 601363;
DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601360, 601363);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601360, 601361, 601362, 601363, 601364, 601365);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (33763, 48450, 48451);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601363, 601363, 1),
(601363, 601364, 2),
(601363, 601365, 3),
(601363, 33763, 4),
(601363, 48450, 5),
(601363, 48451, 6);

-- Lacerate: the existing level-20 spell becomes rank one.
UPDATE `trainer_spell` SET `ReqLevel` = 20, `ReqAbility1` = 0, `ReqAbility2` = 0, `ReqAbility3` = 0
WHERE `SpellId` = 601368;
DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601366, 601368);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601366, 601367, 601368, 601369, 601370, 601371);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (33745, 48567, 48568);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601368, 601368, 1),
(601368, 601369, 2),
(601368, 601370, 3),
(601368, 601371, 4),
(601368, 33745, 5),
(601368, 48567, 6),
(601368, 48568, 7);

-- Nourish: the existing level-40 spell becomes rank one.
UPDATE `trainer_spell` SET `ReqLevel` = 40, `ReqAbility1` = 0, `ReqAbility2` = 0, `ReqAbility3` = 0
WHERE `SpellId` = 601376;
DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601372, 601376);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601372, 601373, 601374, 601375, 601376, 601377);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601378, 601379, 50464);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601376, 601376, 1),
(601376, 601377, 2),
(601376, 601378, 3),
(601376, 601379, 4),
(601376, 50464, 5);

-- Volley: the existing level-30 spell becomes rank one.
UPDATE `trainer_spell` SET `ReqLevel` = 30, `ReqAbility1` = 0, `ReqAbility2` = 0, `ReqAbility3` = 0
WHERE `SpellId` = 601383;
DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601380, 601383);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601380, 601381, 601382, 601383, 1510, 14294);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (14295, 27022, 58431, 58434);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601383, 601383, 1),
(601383, 1510, 2),
(601383, 14294, 3),
(601383, 14295, 4),
(601383, 27022, 5),
(601383, 58431, 6),
(601383, 58434, 7);
DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601431, 601434);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601431, 601432, 601433, 601434, 42243, 42244);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (42245, 42234, 58432, 58433);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601434, 601434, 1),
(601434, 42243, 2),
(601434, 42244, 3),
(601434, 42245, 4),
(601434, 42234, 5),
(601434, 58432, 6),
(601434, 58433, 7);

-- Move whole-chain script bindings.
DELETE FROM `spell_script_names` WHERE `spell_id` IN (601300, 601301, 601307, 601308, 601309, 601310);
DELETE FROM `spell_script_names` WHERE `spell_id` IN (601315, 601316, 601317, 601318, 601319, 601324);
DELETE FROM `spell_script_names` WHERE `spell_id` IN (601325, 601331, 601332, 601333, 601360, 601361);
DELETE FROM `spell_script_names` WHERE `spell_id` IN (601362, 601366, 601367, 601372, 601373, 601374);
DELETE FROM `spell_script_names` WHERE `spell_id` IN (601375, 601380, 601381, 601382, 601384, 601385);
DELETE FROM `spell_script_names` WHERE `spell_id` IN (601391, 601392, 601393, 601400, 601401, 601402);
DELETE FROM `spell_script_names` WHERE `spell_id` IN (601403, 601408, 601409, 601410, 601411, 601412);
DELETE FROM `spell_script_names` WHERE `spell_id` IN (601431, 601432, 601433, 601435, 601436, -601300);
DELETE FROM `spell_script_names` WHERE `spell_id` IN (-601301, -601307, -601308, -601309, -601310, -601315);
DELETE FROM `spell_script_names` WHERE `spell_id` IN (-601316, -601317, -601318, -601319, -601324, -601325);
DELETE FROM `spell_script_names` WHERE `spell_id` IN (-601331, -601332, -601333, -601360, -601361, -601362);
DELETE FROM `spell_script_names` WHERE `spell_id` IN (-601366, -601367, -601372, -601373, -601374, -601375);
DELETE FROM `spell_script_names` WHERE `spell_id` IN (-601380, -601381, -601382, -601384, -601385, -601391);
DELETE FROM `spell_script_names` WHERE `spell_id` IN (-601392, -601393, -601400, -601401, -601402, -601403);
DELETE FROM `spell_script_names` WHERE `spell_id` IN (-601408, -601409, -601410, -601411, -601412, -601431);
DELETE FROM `spell_script_names` WHERE `spell_id` IN (-601432, -601433, -601435, -601436);
DELETE FROM `spell_script_names` WHERE `spell_id` = -601434 AND `ScriptName` = 'spell_hun_volley_trigger';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(-601434, 'spell_hun_volley_trigger');
DELETE FROM `spell_script_names` WHERE `spell_id` = -601413 AND `ScriptName` = 'spell_pri_divine_hymn';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(-601413, 'spell_pri_divine_hymn');
DELETE FROM `spell_script_names` WHERE `spell_id` = -601404 AND `ScriptName` = 'spell_pri_mind_sear';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(-601404, 'spell_pri_mind_sear');
DELETE FROM `spell_script_names` WHERE `spell_id` = -601394 AND `ScriptName` = 'spell_pri_shadow_word_death';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(-601394, 'spell_pri_shadow_word_death');
DELETE FROM `spell_script_names` WHERE `spell_id` = -601376 AND `ScriptName` = 'spell_dru_nourish';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(-601376, 'spell_dru_nourish');
DELETE FROM `spell_script_names` WHERE `spell_id` = -601363 AND `ScriptName` = 'spell_dru_lifebloom';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(-601363, 'spell_dru_lifebloom');
DELETE FROM `spell_script_names` WHERE `spell_id` = -601334 AND `ScriptName` = 'spell_mage_arcane_blast';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(-601334, 'spell_mage_arcane_blast');
DELETE FROM `spell_script_names` WHERE `spell_id` = -601326 AND `ScriptName` = 'spell_sha_lava_burst_execute_bonus';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(-601326, 'spell_sha_lava_burst_execute_bonus');

-- Preserve both Prayer of Mending proc definitions.
DELETE FROM `spell_proc` WHERE `SpellId` IN (-601435, -601437);
INSERT INTO `spell_proc` (`SpellId`, `SchoolMask`, `SpellFamilyName`, `SpellFamilyMask0`, `SpellFamilyMask1`,
`SpellFamilyMask2`, `ProcFlags`, `SpellTypeMask`, `SpellPhaseMask`, `HitMask`, `AttributesMask`,
`DisableEffectsMask`, `ProcsPerMinute`, `Chance`, `Cooldown`, `Charges`) VALUES
(-601437, 0, 0, 0, 0, 0, 0, 1, 0, 0, 2, 0, 0, 0, 0, 0);
DELETE FROM `spell_proc` WHERE `SpellId` IN (-601384, -601386);
INSERT INTO `spell_proc` (`SpellId`, `SchoolMask`, `SpellFamilyName`, `SpellFamilyMask0`, `SpellFamilyMask1`,
`SpellFamilyMask2`, `ProcFlags`, `SpellTypeMask`, `SpellPhaseMask`, `HitMask`, `AttributesMask`,
`DisableEffectsMask`, `ProcsPerMinute`, `Chance`, `Cooldown`, `Charges`) VALUES
(-601386, 0, 0, 0, 0, 0, 664232, 1, 0, 0, 0, 0, 0, 0, 0, 0);

-- Move fallback coefficients without changing their values.
DELETE FROM `spell_bonus_data` WHERE `entry` IN (601300, 601301, 601307, 601308, 601309, 601310);
DELETE FROM `spell_bonus_data` WHERE `entry` IN (601315, 601316, 601317, 601318, 601319, 601324);
DELETE FROM `spell_bonus_data` WHERE `entry` IN (601325, 601331, 601332, 601333, 601360, 601361);
DELETE FROM `spell_bonus_data` WHERE `entry` IN (601362, 601366, 601367, 601372, 601373, 601374);
DELETE FROM `spell_bonus_data` WHERE `entry` IN (601375, 601380, 601381, 601382, 601384, 601385);
DELETE FROM `spell_bonus_data` WHERE `entry` IN (601391, 601392, 601393, 601400, 601401, 601402);
DELETE FROM `spell_bonus_data` WHERE `entry` IN (601403, 601408, 601409, 601410, 601411, 601412);
DELETE FROM `spell_bonus_data` WHERE `entry` IN (601431, 601432, 601433, 601435, 601436);
DELETE FROM `spell_bonus_data` WHERE `entry` = 601326;
INSERT INTO `spell_bonus_data` (`entry`, `direct_bonus`, `dot_bonus`, `ap_bonus`, `ap_dot_bonus`, `comments`) VALUES
(601326, 0.571, 0, 0, 0, 'Shaman - Lava Burst');
DELETE FROM `spell_bonus_data` WHERE `entry` = 601334;
INSERT INTO `spell_bonus_data` (`entry`, `direct_bonus`, `dot_bonus`, `ap_bonus`, `ap_dot_bonus`, `comments`) VALUES
(601334, 0.714, 0, 0, 0, 'Mage - Arcane Blast');
DELETE FROM `spell_bonus_data` WHERE `entry` = 601363;
INSERT INTO `spell_bonus_data` (`entry`, `direct_bonus`, `dot_bonus`, `ap_bonus`, `ap_dot_bonus`, `comments`) VALUES
(601363, 0, 0.09518, 0, 0, 'Druid - Lifebloom HOT');
DELETE FROM `spell_bonus_data` WHERE `entry` = 601368;
INSERT INTO `spell_bonus_data` (`entry`, `direct_bonus`, `dot_bonus`, `ap_bonus`, `ap_dot_bonus`, `comments`) VALUES
(601368, 0, 0, 0, 0.01, 'Druid - Lacerate');
DELETE FROM `spell_bonus_data` WHERE `entry` = 601376;
INSERT INTO `spell_bonus_data` (`entry`, `direct_bonus`, `dot_bonus`, `ap_bonus`, `ap_dot_bonus`, `comments`) VALUES
(601376, 0.672, 0, 0, 0, 'Druid - Nourish');
DELETE FROM `spell_bonus_data` WHERE `entry` = 601394;
INSERT INTO `spell_bonus_data` (`entry`, `direct_bonus`, `dot_bonus`, `ap_bonus`, `ap_dot_bonus`, `comments`) VALUES
(601394, 0.4286, 0, 0, 0, 'Priest - Shadow Word: Death');
DELETE FROM `spell_bonus_data` WHERE `entry` = 601404;
INSERT INTO `spell_bonus_data` (`entry`, `direct_bonus`, `dot_bonus`, `ap_bonus`, `ap_dot_bonus`, `comments`) VALUES
(601404, 0.2857, 0, 0, 0, 'Priest - Mind Sear Trigger');
DELETE FROM `spell_bonus_data` WHERE `entry` = 601413;
INSERT INTO `spell_bonus_data` (`entry`, `direct_bonus`, `dot_bonus`, `ap_bonus`, `ap_dot_bonus`, `comments`) VALUES
(601413, 0.5362, 0, 0, 0, 'Priest - Divine Hymn');
DELETE FROM `spell_bonus_data` WHERE `entry` = 601434;
INSERT INTO `spell_bonus_data` (`entry`, `direct_bonus`, `dot_bonus`, `ap_bonus`, `ap_dot_bonus`, `comments`) VALUES
(601434, 0, 0, 0.0837, 0, 'Hunter - Volley');

-- Preserve retained Lacerate threat and Divine Hymn attributes; discard obsolete rows.
DELETE FROM `spell_threat` WHERE `entry` IN (601366, 601367);
DELETE FROM `spell_custom_attr` WHERE `spell_id` IN (601408, 601409, 601410, 601411, 601412);

-- Groups require first ranks. Keep Commanding Shout in its existing group.
DELETE FROM `spell_group` WHERE `id` = 1091 AND `spell_id` IN (601300, 601302);
INSERT INTO `spell_group` (`id`, `spell_id`) VALUES
(1091, 601302);

-- Remove retired-ID override, script, and starter residue.
DELETE FROM `spell_dbc` WHERE `ID` IN (601300, 601301, 601307, 601308, 601309, 601310);
DELETE FROM `spell_dbc` WHERE `ID` IN (601315, 601316, 601317, 601318, 601319, 601324);
DELETE FROM `spell_dbc` WHERE `ID` IN (601325, 601331, 601332, 601333, 601360, 601361);
DELETE FROM `spell_dbc` WHERE `ID` IN (601362, 601366, 601367, 601372, 601373, 601374);
DELETE FROM `spell_dbc` WHERE `ID` IN (601375, 601380, 601381, 601382, 601384, 601385);
DELETE FROM `spell_dbc` WHERE `ID` IN (601391, 601392, 601393, 601400, 601401, 601402);
DELETE FROM `spell_dbc` WHERE `ID` IN (601403, 601408, 601409, 601410, 601411, 601412);
DELETE FROM `spell_dbc` WHERE `ID` IN (601431, 601432, 601433, 601435, 601436);
DELETE FROM `spell_scripts` WHERE `id` IN (601300, 601301, 601307, 601308, 601309, 601310);
DELETE FROM `spell_scripts` WHERE `id` IN (601315, 601316, 601317, 601318, 601319, 601324);
DELETE FROM `spell_scripts` WHERE `id` IN (601325, 601331, 601332, 601333, 601360, 601361);
DELETE FROM `spell_scripts` WHERE `id` IN (601362, 601366, 601367, 601372, 601373, 601374);
DELETE FROM `spell_scripts` WHERE `id` IN (601375, 601380, 601381, 601382, 601384, 601385);
DELETE FROM `spell_scripts` WHERE `id` IN (601391, 601392, 601393, 601400, 601401, 601402);
DELETE FROM `spell_scripts` WHERE `id` IN (601403, 601408, 601409, 601410, 601411, 601412);
DELETE FROM `spell_scripts` WHERE `id` IN (601431, 601432, 601433, 601435, 601436);
DELETE FROM `playercreateinfo_spell_custom` WHERE `Spell` IN (601300, 601301, 601307, 601308, 601309, 601310);
DELETE FROM `playercreateinfo_spell_custom` WHERE `Spell` IN (601315, 601316, 601317, 601318, 601319, 601324);
DELETE FROM `playercreateinfo_spell_custom` WHERE `Spell` IN (601325, 601331, 601332, 601333, 601360, 601361);
DELETE FROM `playercreateinfo_spell_custom` WHERE `Spell` IN (601362, 601366, 601367, 601372, 601373, 601374);
DELETE FROM `playercreateinfo_spell_custom` WHERE `Spell` IN (601375, 601380, 601381, 601382, 601384, 601385);
DELETE FROM `playercreateinfo_spell_custom` WHERE `Spell` IN (601391, 601392, 601393, 601400, 601401, 601402);
DELETE FROM `playercreateinfo_spell_custom` WHERE `Spell` IN (601403, 601408, 601409, 601410, 601411, 601412);
DELETE FROM `playercreateinfo_spell_custom` WHERE `Spell` IN (601431, 601432, 601433, 601435, 601436);
