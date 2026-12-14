-- Align ordinary class ability trainers to the lower existing spell unlock level.
-- User policy: retain the spaced custom spell progression and make training agree.
-- Passive skills, level-zero wrappers, riding and teleport/portal policies are outside this migration.

-- Heroic Strike Rank 9
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 1 AND `SpellId` = 25286 AND `ReqLevel` = 61;

-- Revenge Rank 6
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 1 AND `SpellId` = 25288 AND `ReqLevel` = 61;

-- Battle Shout Rank 7
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 1 AND `SpellId` = 25289 AND `ReqLevel` = 61;

-- Blessing of Wisdom Rank 6
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 3 AND `SpellId` = 25290 AND `ReqLevel` = 61;

-- Blessing of Might Rank 7
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 3 AND `SpellId` = 25291 AND `ReqLevel` = 61;

-- Holy Light Rank 9
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 3 AND `SpellId` = 25292 AND `ReqLevel` = 61;

-- Blessing of Wisdom Rank 6
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 4 AND `SpellId` = 25290 AND `ReqLevel` = 61;

-- Blessing of Might Rank 7
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 4 AND `SpellId` = 25291 AND `ReqLevel` = 61;

-- Holy Light Rank 9
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 4 AND `SpellId` = 25292 AND `ReqLevel` = 61;

-- Track Beasts
UPDATE `trainer_spell` SET `ReqLevel` = 1
WHERE `TrainerId` = 7 AND `SpellId` = 1494 AND `ReqLevel` = 2;

-- Aspect of the Cheetah
UPDATE `trainer_spell` SET `ReqLevel` = 16
WHERE `TrainerId` = 7 AND `SpellId` = 5118 AND `ReqLevel` = 20;

-- Tranquilizing Shot
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 7 AND `SpellId` = 19801 AND `ReqLevel` = 61;

-- Multi-Shot Rank 5
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 7 AND `SpellId` = 25294 AND `ReqLevel` = 61;

-- Serpent Sting Rank 9
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 7 AND `SpellId` = 25295 AND `ReqLevel` = 61;

-- Aspect of the Hawk Rank 7
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 7 AND `SpellId` = 25296 AND `ReqLevel` = 61;

-- Track Beasts
UPDATE `trainer_spell` SET `ReqLevel` = 1
WHERE `TrainerId` = 8 AND `SpellId` = 1494 AND `ReqLevel` = 2;

-- Backstab Rank 9
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 9 AND `SpellId` = 25300 AND `ReqLevel` = 61;

-- Feint Rank 5
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 9 AND `SpellId` = 25302 AND `ReqLevel` = 61;

-- Eviscerate Rank 9
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 9 AND `SpellId` = 31016 AND `ReqLevel` = 61;

-- Prayer of Fortitude Rank 1
UPDATE `trainer_spell` SET `ReqLevel` = 48
WHERE `TrainerId` = 11 AND `SpellId` = 21562 AND `ReqLevel` = 61;

-- Prayer of Fortitude Rank 2
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 11 AND `SpellId` = 21564 AND `ReqLevel` = 61;

-- Greater Heal Rank 5
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 11 AND `SpellId` = 25314 AND `ReqLevel` = 61;

-- Renew Rank 10
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 11 AND `SpellId` = 25315 AND `ReqLevel` = 61;

-- Prayer of Healing Rank 5
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 11 AND `SpellId` = 25316 AND `ReqLevel` = 61;

-- Prayer of Fortitude Rank 3
UPDATE `trainer_spell` SET `ReqLevel` = 70
WHERE `TrainerId` = 11 AND `SpellId` = 25392 AND `ReqLevel` = 71;

-- Prayer of Shadow Protection Rank 1
UPDATE `trainer_spell` SET `ReqLevel` = 56
WHERE `TrainerId` = 11 AND `SpellId` = 27683 AND `ReqLevel` = 61;

-- Prayer of Shadow Protection Rank 2
UPDATE `trainer_spell` SET `ReqLevel` = 70
WHERE `TrainerId` = 11 AND `SpellId` = 39374 AND `ReqLevel` = 71;

-- Ghost Wolf
UPDATE `trainer_spell` SET `ReqLevel` = 16
WHERE `TrainerId` = 14 AND `SpellId` = 2645 AND `ReqLevel` = 20;

-- Healing Wave Rank 10
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 14 AND `SpellId` = 25357 AND `ReqLevel` = 61;

-- Strength of Earth Totem Rank 5
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 14 AND `SpellId` = 25361 AND `ReqLevel` = 61;

-- Flame Shock Rank 6
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 14 AND `SpellId` = 29228 AND `ReqLevel` = 61;

-- Conjure Water Rank 7
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 16 AND `SpellId` = 10140 AND `ReqLevel` = 61;

-- Arcane Brilliance Rank 1
UPDATE `trainer_spell` SET `ReqLevel` = 56
WHERE `TrainerId` = 16 AND `SpellId` = 23028 AND `ReqLevel` = 61;

-- Frostbolt Rank 11
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 16 AND `SpellId` = 25304 AND `ReqLevel` = 61;

-- Fireball Rank 12
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 16 AND `SpellId` = 25306 AND `ReqLevel` = 62;

-- Arcane Missiles Rank 8
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 16 AND `SpellId` = 25345 AND `ReqLevel` = 61;

-- Conjure Water Rank 9
UPDATE `trainer_spell` SET `ReqLevel` = 70
WHERE `TrainerId` = 16 AND `SpellId` = 27090 AND `ReqLevel` = 71;

-- Arcane Brilliance Rank 2
UPDATE `trainer_spell` SET `ReqLevel` = 70
WHERE `TrainerId` = 16 AND `SpellId` = 27127 AND `ReqLevel` = 71;

-- Frost Ward Rank 5
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 16 AND `SpellId` = 28609 AND `ReqLevel` = 61;

-- Conjure Food Rank 7
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 16 AND `SpellId` = 28612 AND `ReqLevel` = 61;

-- Conjure Food Rank 8
UPDATE `trainer_spell` SET `ReqLevel` = 70
WHERE `TrainerId` = 16 AND `SpellId` = 33717 AND `ReqLevel` = 71;

-- Immolate Rank 1
UPDATE `trainer_spell` SET `ReqLevel` = 1
WHERE `TrainerId` = 31 AND `SpellId` = 348 AND `ReqLevel` = 3;

-- Shadow Bolt Rank 10
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 31 AND `SpellId` = 25307 AND `ReqLevel` = 62;

-- Immolate Rank 8
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 31 AND `SpellId` = 25309 AND `ReqLevel` = 61;

-- Corruption Rank 7
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 31 AND `SpellId` = 25311 AND `ReqLevel` = 61;

-- Shadow Ward Rank 4
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 31 AND `SpellId` = 28610 AND `ReqLevel` = 61;

-- Immolate Rank 1
UPDATE `trainer_spell` SET `ReqLevel` = 1
WHERE `TrainerId` = 32 AND `SpellId` = 348 AND `ReqLevel` = 3;

-- Travel Form Shapeshift
UPDATE `trainer_spell` SET `ReqLevel` = 16
WHERE `TrainerId` = 33 AND `SpellId` = 783 AND `ReqLevel` = 30;

-- Gift of the Wild Rank 1
UPDATE `trainer_spell` SET `ReqLevel` = 50
WHERE `TrainerId` = 33 AND `SpellId` = 21849 AND `ReqLevel` = 61;

-- Gift of the Wild Rank 2
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 33 AND `SpellId` = 21850 AND `ReqLevel` = 61;

-- Healing Touch Rank 11
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 33 AND `SpellId` = 25297 AND `ReqLevel` = 61;

-- Starfire Rank 7
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 33 AND `SpellId` = 25298 AND `ReqLevel` = 61;

-- Rejuvenation Rank 11
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 33 AND `SpellId` = 25299 AND `ReqLevel` = 61;

-- Gift of the Wild Rank 3
UPDATE `trainer_spell` SET `ReqLevel` = 70
WHERE `TrainerId` = 33 AND `SpellId` = 26991 AND `ReqLevel` = 71;

-- Ferocious Bite Rank 5
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 33 AND `SpellId` = 31018 AND `ReqLevel` = 61;

-- Cower Rank 4
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 33 AND `SpellId` = 31709 AND `ReqLevel` = 61;
