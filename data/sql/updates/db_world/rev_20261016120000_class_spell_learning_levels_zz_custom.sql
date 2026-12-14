-- Restore the first three Bear Swipe ranks and align trainers with existing custom spell unlocks.
-- Preserve prices, prerequisites, later ranks, Cat Swipe, progression books, portals and teleports.
-- Spell.dbc owns Bear Swipe levels; no spell_dbc overrides are introduced.

-- Swipe (Bear), ranks 1-3: undo the earlier shared level-40 gate.
UPDATE `trainer_spell` SET `ReqLevel` = 16
WHERE `TrainerId` = 33 AND `SpellId` = 779 AND `ReqLevel` = 40;
UPDATE `trainer_spell` SET `ReqLevel` = 24
WHERE `TrainerId` = 33 AND `SpellId` = 780 AND `ReqLevel` = 40;
UPDATE `trainer_spell` SET `ReqLevel` = 34
WHERE `TrainerId` = 33 AND `SpellId` = 769 AND `ReqLevel` = 40;

-- Mage spells already unlock at these levels in the maintained server and client DBCs.
UPDATE `trainer_spell` SET `ReqLevel` = 45
WHERE `TrainerId` = 16 AND `SpellId` = 30482 AND `ReqLevel` = 62;
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 16 AND `SpellId` = 66 AND `ReqLevel` = 68;

-- Both faction versions retain their current level-60 spell definitions.
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 14 AND `SpellId` = 2825 AND `ReqLevel` = 70;
UPDATE `trainer_spell` SET `ReqLevel` = 60
WHERE `TrainerId` = 14 AND `SpellId` = 32182 AND `ReqLevel` = 70;
