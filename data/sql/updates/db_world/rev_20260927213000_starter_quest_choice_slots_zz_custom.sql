-- Pack the 96 custom starting-zone quest choices into contiguous slots.
-- The offer-reward packet sends only the first N choice slots. V1/V2 put custom
-- items in slots 5/6 even when slots 1-4 were empty, hiding them at turn-in.
-- Preserve original choices and mandatory rewards. Only touch the known starter
-- quests when their two custom item IDs still occupy slots 5/6.
-- Existing completed quests are not replayed or re-awarded by this migration.

-- 0 existing choice slot(s).
UPDATE `quest_template` SET
    `RewardChoiceItemID1` = `RewardChoiceItemID5`,
    `RewardChoiceItemQuantity1` = `RewardChoiceItemQuantity5`,
    `RewardChoiceItemID2` = `RewardChoiceItemID6`,
    `RewardChoiceItemQuantity2` = `RewardChoiceItemQuantity6`,
    `RewardChoiceItemID5` = 0,
    `RewardChoiceItemQuantity5` = 0,
    `RewardChoiceItemID6` = 0,
    `RewardChoiceItemQuantity6` = 0
WHERE `ID` IN (
    16, 47, 60, 61, 62, 84, 85, 86, 106, 107, 111, 308,
    310, 311, 313, 317, 318, 319, 320, 358, 361, 365, 366, 367,
    374, 375, 400, 403, 404, 405, 407, 475, 476, 488, 489, 743,
    745, 746, 748, 749, 751, 754, 756, 761, 767, 771, 772, 784,
    785, 786, 791, 815, 817, 818, 823, 825, 830, 831, 918, 919,
    922, 929, 932, 997, 2158, 2159, 2160, 2161, 2438, 5481, 5482, 5541,
    8325, 8326, 8327, 8329, 8346, 8547, 9313, 9314, 9452, 9453, 9454, 9455,
    9456, 9463, 9473, 9506, 9512, 9616, 10068, 10069, 10070, 10071, 10072, 10073
)
  AND `RewardChoiceItemID1` = 0 AND `RewardChoiceItemID2` = 0 AND `RewardChoiceItemID3` = 0 AND `RewardChoiceItemID4` = 0
  AND `RewardChoiceItemID5` BETWEEN 360000 AND 360190
  AND MOD(`RewardChoiceItemID5`, 2) = 0
  AND `RewardChoiceItemID6` = `RewardChoiceItemID5` + 1
  AND `RewardChoiceItemQuantity5` = 1 AND `RewardChoiceItemQuantity6` = 1;

-- 1 existing choice slot(s).
UPDATE `quest_template` SET
    `RewardChoiceItemID2` = `RewardChoiceItemID5`,
    `RewardChoiceItemQuantity2` = `RewardChoiceItemQuantity5`,
    `RewardChoiceItemID3` = `RewardChoiceItemID6`,
    `RewardChoiceItemQuantity3` = `RewardChoiceItemQuantity6`,
    `RewardChoiceItemID5` = 0,
    `RewardChoiceItemQuantity5` = 0,
    `RewardChoiceItemID6` = 0,
    `RewardChoiceItemQuantity6` = 0
WHERE `ID` IN (
    16, 47, 60, 61, 62, 84, 85, 86, 106, 107, 111, 308,
    310, 311, 313, 317, 318, 319, 320, 358, 361, 365, 366, 367,
    374, 375, 400, 403, 404, 405, 407, 475, 476, 488, 489, 743,
    745, 746, 748, 749, 751, 754, 756, 761, 767, 771, 772, 784,
    785, 786, 791, 815, 817, 818, 823, 825, 830, 831, 918, 919,
    922, 929, 932, 997, 2158, 2159, 2160, 2161, 2438, 5481, 5482, 5541,
    8325, 8326, 8327, 8329, 8346, 8547, 9313, 9314, 9452, 9453, 9454, 9455,
    9456, 9463, 9473, 9506, 9512, 9616, 10068, 10069, 10070, 10071, 10072, 10073
)
  AND `RewardChoiceItemID1` <> 0 AND `RewardChoiceItemID2` = 0 AND `RewardChoiceItemID3` = 0 AND `RewardChoiceItemID4` = 0
  AND `RewardChoiceItemID5` BETWEEN 360000 AND 360190
  AND MOD(`RewardChoiceItemID5`, 2) = 0
  AND `RewardChoiceItemID6` = `RewardChoiceItemID5` + 1
  AND `RewardChoiceItemQuantity5` = 1 AND `RewardChoiceItemQuantity6` = 1;

-- 2 existing choice slot(s).
UPDATE `quest_template` SET
    `RewardChoiceItemID3` = `RewardChoiceItemID5`,
    `RewardChoiceItemQuantity3` = `RewardChoiceItemQuantity5`,
    `RewardChoiceItemID4` = `RewardChoiceItemID6`,
    `RewardChoiceItemQuantity4` = `RewardChoiceItemQuantity6`,
    `RewardChoiceItemID5` = 0,
    `RewardChoiceItemQuantity5` = 0,
    `RewardChoiceItemID6` = 0,
    `RewardChoiceItemQuantity6` = 0
WHERE `ID` IN (
    16, 47, 60, 61, 62, 84, 85, 86, 106, 107, 111, 308,
    310, 311, 313, 317, 318, 319, 320, 358, 361, 365, 366, 367,
    374, 375, 400, 403, 404, 405, 407, 475, 476, 488, 489, 743,
    745, 746, 748, 749, 751, 754, 756, 761, 767, 771, 772, 784,
    785, 786, 791, 815, 817, 818, 823, 825, 830, 831, 918, 919,
    922, 929, 932, 997, 2158, 2159, 2160, 2161, 2438, 5481, 5482, 5541,
    8325, 8326, 8327, 8329, 8346, 8547, 9313, 9314, 9452, 9453, 9454, 9455,
    9456, 9463, 9473, 9506, 9512, 9616, 10068, 10069, 10070, 10071, 10072, 10073
)
  AND `RewardChoiceItemID1` <> 0 AND `RewardChoiceItemID2` <> 0 AND `RewardChoiceItemID3` = 0 AND `RewardChoiceItemID4` = 0
  AND `RewardChoiceItemID5` BETWEEN 360000 AND 360190
  AND MOD(`RewardChoiceItemID5`, 2) = 0
  AND `RewardChoiceItemID6` = `RewardChoiceItemID5` + 1
  AND `RewardChoiceItemQuantity5` = 1 AND `RewardChoiceItemQuantity6` = 1;

-- 3 existing choice slot(s).
UPDATE `quest_template` SET
    `RewardChoiceItemID4` = `RewardChoiceItemID5`,
    `RewardChoiceItemQuantity4` = `RewardChoiceItemQuantity5`,
    `RewardChoiceItemID5` = `RewardChoiceItemID6`,
    `RewardChoiceItemQuantity5` = `RewardChoiceItemQuantity6`,
    `RewardChoiceItemID6` = 0,
    `RewardChoiceItemQuantity6` = 0
WHERE `ID` IN (
    16, 47, 60, 61, 62, 84, 85, 86, 106, 107, 111, 308,
    310, 311, 313, 317, 318, 319, 320, 358, 361, 365, 366, 367,
    374, 375, 400, 403, 404, 405, 407, 475, 476, 488, 489, 743,
    745, 746, 748, 749, 751, 754, 756, 761, 767, 771, 772, 784,
    785, 786, 791, 815, 817, 818, 823, 825, 830, 831, 918, 919,
    922, 929, 932, 997, 2158, 2159, 2160, 2161, 2438, 5481, 5482, 5541,
    8325, 8326, 8327, 8329, 8346, 8547, 9313, 9314, 9452, 9453, 9454, 9455,
    9456, 9463, 9473, 9506, 9512, 9616, 10068, 10069, 10070, 10071, 10072, 10073
)
  AND `RewardChoiceItemID1` <> 0 AND `RewardChoiceItemID2` <> 0 AND `RewardChoiceItemID3` <> 0 AND `RewardChoiceItemID4` = 0
  AND `RewardChoiceItemID5` BETWEEN 360000 AND 360190
  AND MOD(`RewardChoiceItemID5`, 2) = 0
  AND `RewardChoiceItemID6` = `RewardChoiceItemID5` + 1
  AND `RewardChoiceItemQuantity5` = 1 AND `RewardChoiceItemQuantity6` = 1;
