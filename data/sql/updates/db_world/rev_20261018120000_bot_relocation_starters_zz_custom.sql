-- Add the existing relocation utilities only for Goblins (race 9) and Worgen (race 22).
DELETE FROM `playercreateinfo_spell_custom` WHERE `racemask` IN (256,2097152) AND `classmask`=0 AND `Spell`=300250;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(256, 0, 300250, 'Goblin - Bot Relocation Flare'),
(2097152, 0, 300250, 'Worgen - Bot Relocation Flare');
DELETE FROM `playercreateinfo_spell_custom` WHERE `racemask` IN (256,2097152) AND `classmask`=0 AND `Spell`=300301;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(256, 0, 300301, 'Goblin - Bot Relocation Flare: Melee'),
(2097152, 0, 300301, 'Worgen - Bot Relocation Flare: Melee');
DELETE FROM `playercreateinfo_spell_custom` WHERE `racemask` IN (256,2097152) AND `classmask`=0 AND `Spell`=300302;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(256, 0, 300302, 'Goblin - Bot Relocation Flare: Ranged'),
(2097152, 0, 300302, 'Worgen - Bot Relocation Flare: Ranged');
DELETE FROM `playercreateinfo_spell_custom` WHERE `racemask` IN (256,2097152) AND `classmask`=0 AND `Spell`=300320;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(256, 0, 300320, 'Goblin - Bot Relocation Flare: Tanks'),
(2097152, 0, 300320, 'Worgen - Bot Relocation Flare: Tanks');
DELETE FROM `playercreateinfo_spell_custom` WHERE `racemask` IN (256,2097152) AND `classmask`=0 AND `Spell`=300323;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(256, 0, 300323, 'Goblin - Bot Relocation Flare: Group 1'),
(2097152, 0, 300323, 'Worgen - Bot Relocation Flare: Group 1');
DELETE FROM `playercreateinfo_spell_custom` WHERE `racemask` IN (256,2097152) AND `classmask`=0 AND `Spell`=300324;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(256, 0, 300324, 'Goblin - Bot Relocation Flare: Group 2'),
(2097152, 0, 300324, 'Worgen - Bot Relocation Flare: Group 2');
DELETE FROM `playercreateinfo_spell_custom` WHERE `racemask` IN (256,2097152) AND `classmask`=0 AND `Spell`=300325;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(256, 0, 300325, 'Goblin - Bot Relocation Flare: Group 3'),
(2097152, 0, 300325, 'Worgen - Bot Relocation Flare: Group 3');
DELETE FROM `playercreateinfo_spell_custom` WHERE `racemask` IN (256,2097152) AND `classmask`=0 AND `Spell`=300326;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(256, 0, 300326, 'Goblin - Bot Relocation Flare: Group 4'),
(2097152, 0, 300326, 'Worgen - Bot Relocation Flare: Group 4');
DELETE FROM `playercreateinfo_spell_custom` WHERE `racemask` IN (256,2097152) AND `classmask`=0 AND `Spell`=300327;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(256, 0, 300327, 'Goblin - Bot Relocation Flare: Group 5'),
(2097152, 0, 300327, 'Worgen - Bot Relocation Flare: Group 5');
DELETE FROM `playercreateinfo_spell_custom` WHERE `racemask` IN (256,2097152) AND `classmask`=0 AND `Spell`=300328;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(256, 0, 300328, 'Goblin - Bot Relocation Flare: Group 6'),
(2097152, 0, 300328, 'Worgen - Bot Relocation Flare: Group 6');
DELETE FROM `playercreateinfo_spell_custom` WHERE `racemask` IN (256,2097152) AND `classmask`=0 AND `Spell`=300329;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(256, 0, 300329, 'Goblin - Bot Relocation Flare: Group 7'),
(2097152, 0, 300329, 'Worgen - Bot Relocation Flare: Group 7');
DELETE FROM `playercreateinfo_spell_custom` WHERE `racemask` IN (256,2097152) AND `classmask`=0 AND `Spell`=300330;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(256, 0, 300330, 'Goblin - Bot Relocation Flare: Group 8'),
(2097152, 0, 300330, 'Worgen - Bot Relocation Flare: Group 8');
