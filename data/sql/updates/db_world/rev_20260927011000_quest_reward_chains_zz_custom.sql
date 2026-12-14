-- All-role reputation ring upgrades and repeat boss-head turn-ins.
-- Requires the quest-aware all-choice reward hooks in the matching worldserver build.
-- Preserve reputation gates, previous-quest gates, branch exclusions and the original old-ring cost.
-- Existing single-role characters can upgrade normally; the selected path awards every role at that tier.
-- Old unconsumed role rings remain in inventory; this migration does not delete player possessions.

-- Brood of Nozdormu tier 1.
UPDATE `quest_template` SET
    `RewardItem1` = 0,
    `RewardAmount1` = 0,
    `RewardChoiceItemID1` = 21196,
    `RewardChoiceItemQuantity1` = 1,
    `RewardChoiceItemID2` = 21201,
    `RewardChoiceItemQuantity2` = 1,
    `RewardChoiceItemID3` = 21206,
    `RewardChoiceItemQuantity3` = 1,
    `RewardChoiceItemID4` = 0,
    `RewardChoiceItemQuantity4` = 0,
    `RewardChoiceItemID5` = 0,
    `RewardChoiceItemQuantity5` = 0,
    `RewardChoiceItemID6` = 0,
    `RewardChoiceItemQuantity6` = 0
WHERE `ID` IN (8747, 8752, 8757)
AND `RewardItem1` IN (0, 21196, 21201, 21206);

-- Brood of Nozdormu tier 2.
UPDATE `quest_template` SET
    `RewardItem1` = 0,
    `RewardAmount1` = 0,
    `RewardChoiceItemID1` = 21197,
    `RewardChoiceItemQuantity1` = 1,
    `RewardChoiceItemID2` = 21202,
    `RewardChoiceItemQuantity2` = 1,
    `RewardChoiceItemID3` = 21207,
    `RewardChoiceItemQuantity3` = 1,
    `RewardChoiceItemID4` = 0,
    `RewardChoiceItemQuantity4` = 0,
    `RewardChoiceItemID5` = 0,
    `RewardChoiceItemQuantity5` = 0,
    `RewardChoiceItemID6` = 0,
    `RewardChoiceItemQuantity6` = 0
WHERE `ID` IN (8748, 8753, 8758)
AND `RewardItem1` IN (0, 21197, 21202, 21207);

-- Brood of Nozdormu tier 3.
UPDATE `quest_template` SET
    `RewardItem1` = 0,
    `RewardAmount1` = 0,
    `RewardChoiceItemID1` = 21198,
    `RewardChoiceItemQuantity1` = 1,
    `RewardChoiceItemID2` = 21203,
    `RewardChoiceItemQuantity2` = 1,
    `RewardChoiceItemID3` = 21208,
    `RewardChoiceItemQuantity3` = 1,
    `RewardChoiceItemID4` = 0,
    `RewardChoiceItemQuantity4` = 0,
    `RewardChoiceItemID5` = 0,
    `RewardChoiceItemQuantity5` = 0,
    `RewardChoiceItemID6` = 0,
    `RewardChoiceItemQuantity6` = 0
WHERE `ID` IN (8749, 8754, 8759)
AND `RewardItem1` IN (0, 21198, 21203, 21208);

-- Brood of Nozdormu tier 4.
UPDATE `quest_template` SET
    `RewardItem1` = 0,
    `RewardAmount1` = 0,
    `RewardChoiceItemID1` = 21199,
    `RewardChoiceItemQuantity1` = 1,
    `RewardChoiceItemID2` = 21204,
    `RewardChoiceItemQuantity2` = 1,
    `RewardChoiceItemID3` = 21209,
    `RewardChoiceItemQuantity3` = 1,
    `RewardChoiceItemID4` = 0,
    `RewardChoiceItemQuantity4` = 0,
    `RewardChoiceItemID5` = 0,
    `RewardChoiceItemQuantity5` = 0,
    `RewardChoiceItemID6` = 0,
    `RewardChoiceItemQuantity6` = 0
WHERE `ID` IN (8750, 8755, 8760)
AND `RewardItem1` IN (0, 21199, 21204, 21209);

-- Brood of Nozdormu tier 5.
UPDATE `quest_template` SET
    `RewardItem1` = 0,
    `RewardAmount1` = 0,
    `RewardChoiceItemID1` = 21200,
    `RewardChoiceItemQuantity1` = 1,
    `RewardChoiceItemID2` = 21205,
    `RewardChoiceItemQuantity2` = 1,
    `RewardChoiceItemID3` = 21210,
    `RewardChoiceItemQuantity3` = 1,
    `RewardChoiceItemID4` = 0,
    `RewardChoiceItemQuantity4` = 0,
    `RewardChoiceItemID5` = 0,
    `RewardChoiceItemQuantity5` = 0,
    `RewardChoiceItemID6` = 0,
    `RewardChoiceItemQuantity6` = 0
WHERE `ID` IN (8751, 8756, 8761)
AND `RewardItem1` IN (0, 21200, 21205, 21210);

-- Violet Eye friendly.
UPDATE `quest_template` SET
    `RewardItem1` = 0,
    `RewardAmount1` = 0,
    `RewardChoiceItemID1` = 29284,
    `RewardChoiceItemQuantity1` = 1,
    `RewardChoiceItemID2` = 29288,
    `RewardChoiceItemQuantity2` = 1,
    `RewardChoiceItemID3` = 29280,
    `RewardChoiceItemQuantity3` = 1,
    `RewardChoiceItemID4` = 29276,
    `RewardChoiceItemQuantity4` = 1,
    `RewardChoiceItemID5` = 0,
    `RewardChoiceItemQuantity5` = 0,
    `RewardChoiceItemID6` = 0,
    `RewardChoiceItemQuantity6` = 0
WHERE `ID` IN (10729, 10730, 10731, 10732)
AND `RewardItem1` IN (0, 29284, 29288, 29280, 29276);

-- Violet Eye honored.
UPDATE `quest_template` SET
    `RewardItem1` = 0,
    `RewardAmount1` = 0,
    `RewardChoiceItemID1` = 29285,
    `RewardChoiceItemQuantity1` = 1,
    `RewardChoiceItemID2` = 29289,
    `RewardChoiceItemQuantity2` = 1,
    `RewardChoiceItemID3` = 29281,
    `RewardChoiceItemQuantity3` = 1,
    `RewardChoiceItemID4` = 29277,
    `RewardChoiceItemQuantity4` = 1,
    `RewardChoiceItemID5` = 0,
    `RewardChoiceItemQuantity5` = 0,
    `RewardChoiceItemID6` = 0,
    `RewardChoiceItemQuantity6` = 0
WHERE `ID` IN (10733, 10734, 10735, 10736)
AND `RewardItem1` IN (0, 29285, 29289, 29281, 29277);

-- Violet Eye revered.
UPDATE `quest_template` SET
    `RewardItem1` = 0,
    `RewardAmount1` = 0,
    `RewardChoiceItemID1` = 29286,
    `RewardChoiceItemQuantity1` = 1,
    `RewardChoiceItemID2` = 29291,
    `RewardChoiceItemQuantity2` = 1,
    `RewardChoiceItemID3` = 29282,
    `RewardChoiceItemQuantity3` = 1,
    `RewardChoiceItemID4` = 29278,
    `RewardChoiceItemQuantity4` = 1,
    `RewardChoiceItemID5` = 0,
    `RewardChoiceItemQuantity5` = 0,
    `RewardChoiceItemID6` = 0,
    `RewardChoiceItemQuantity6` = 0
WHERE `ID` IN (10738, 10739, 10740, 10741)
AND `RewardItem1` IN (0, 29286, 29291, 29282, 29278);

-- Violet Eye exalted.
UPDATE `quest_template` SET
    `RewardItem1` = 0,
    `RewardAmount1` = 0,
    `RewardChoiceItemID1` = 29287,
    `RewardChoiceItemQuantity1` = 1,
    `RewardChoiceItemID2` = 29290,
    `RewardChoiceItemQuantity2` = 1,
    `RewardChoiceItemID3` = 29283,
    `RewardChoiceItemQuantity3` = 1,
    `RewardChoiceItemID4` = 29279,
    `RewardChoiceItemQuantity4` = 1,
    `RewardChoiceItemID5` = 0,
    `RewardChoiceItemQuantity5` = 0,
    `RewardChoiceItemID6` = 0,
    `RewardChoiceItemQuantity6` = 0
WHERE `ID` IN (10725, 10726, 10727, 10728)
AND `RewardItem1` IN (0, 29287, 29290, 29283, 29279);

-- Ashen Verdict honored.
UPDATE `quest_template` SET
    `RewardItem1` = 0,
    `RewardAmount1` = 0,
    `RewardChoiceItemID1` = 50384,
    `RewardChoiceItemQuantity1` = 1,
    `RewardChoiceItemID2` = 50386,
    `RewardChoiceItemQuantity2` = 1,
    `RewardChoiceItemID3` = 50387,
    `RewardChoiceItemQuantity3` = 1,
    `RewardChoiceItemID4` = 50388,
    `RewardChoiceItemQuantity4` = 1,
    `RewardChoiceItemID5` = 52570,
    `RewardChoiceItemQuantity5` = 1,
    `RewardChoiceItemID6` = 0,
    `RewardChoiceItemQuantity6` = 0
WHERE `ID` IN (24825, 24826, 24827, 24828, 25239)
AND `RewardItem1` IN (0, 50384, 50386, 50387, 50388, 52570);

-- Ashen Verdict revered.
UPDATE `quest_template` SET
    `RewardItem1` = 0,
    `RewardAmount1` = 0,
    `RewardChoiceItemID1` = 50397,
    `RewardChoiceItemQuantity1` = 1,
    `RewardChoiceItemID2` = 50399,
    `RewardChoiceItemQuantity2` = 1,
    `RewardChoiceItemID3` = 50401,
    `RewardChoiceItemQuantity3` = 1,
    `RewardChoiceItemID4` = 50403,
    `RewardChoiceItemQuantity4` = 1,
    `RewardChoiceItemID5` = 52571,
    `RewardChoiceItemQuantity5` = 1,
    `RewardChoiceItemID6` = 0,
    `RewardChoiceItemQuantity6` = 0
WHERE `ID` IN (24823, 24830, 24832, 24834, 25240)
AND `RewardItem1` IN (0, 50397, 50399, 50401, 50403, 52571);

-- Ashen Verdict exalted.
UPDATE `quest_template` SET
    `RewardItem1` = 0,
    `RewardAmount1` = 0,
    `RewardChoiceItemID1` = 50398,
    `RewardChoiceItemQuantity1` = 1,
    `RewardChoiceItemID2` = 50400,
    `RewardChoiceItemQuantity2` = 1,
    `RewardChoiceItemID3` = 50402,
    `RewardChoiceItemQuantity3` = 1,
    `RewardChoiceItemID4` = 50404,
    `RewardChoiceItemQuantity4` = 1,
    `RewardChoiceItemID5` = 52572,
    `RewardChoiceItemQuantity5` = 1,
    `RewardChoiceItemID6` = 0,
    `RewardChoiceItemQuantity6` = 0
WHERE `ID` IN (24829, 24831, 24833, 24835, 25242)
AND `RewardItem1` IN (0, 50398, 50400, 50402, 50404, 52572);

-- Introductory quests still consume the first head and retain their original story/reputation rewards.
-- The final reward quests become repeatable; the server charges a new faction-correct head after the first claim.
-- Do not set the introductory quests repeatable: the final quest handles later heads directly.
UPDATE `quest_template_addon` SET `SpecialFlags` = `SpecialFlags` | 1
WHERE `ID` IN (7491, 7496, 7782, 7784);

-- Completed starter quests otherwise hide future head drops (LootItem::AllowedForPlayer).
-- Preserve MaxCount = 1 and every other item flag; inventory uniqueness checks still apply.
UPDATE `item_template` SET `flagsCustom` = `flagsCustom` | 2
WHERE `entry` IN (18422, 18423, 19002, 19003);
