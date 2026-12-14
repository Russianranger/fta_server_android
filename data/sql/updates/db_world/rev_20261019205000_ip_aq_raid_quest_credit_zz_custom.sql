-- AQ war objectives must credit accepted quests for eligible members of a raid group.
UPDATE `quest_template` SET `QuestInfoID` = 62 WHERE `ID` IN (108744, 108745, 108746, 108747);

-- Remove only the obsolete exploration/event requirement; retain every other custom flag.
UPDATE `quest_template_addon` SET `SpecialFlags` = `SpecialFlags` & ~2
WHERE `ID` IN (108745, 108746, 108747);
