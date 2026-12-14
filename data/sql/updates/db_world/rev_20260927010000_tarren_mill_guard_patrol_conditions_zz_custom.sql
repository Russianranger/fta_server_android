-- Attach each Tarren Mill Guardsman patrol predicate to its DoAction event.
-- SmartAI uses SourceId for source_type and SourceGroup for event id + 1.
UPDATE `conditions` SET `SourceGroup` = 4, `SourceId` = 0
WHERE `SourceTypeOrReferenceId` = 22 AND `SourceGroup` = 0 AND `SourceEntry` = 18092 AND `SourceId` = 4
    AND `ElseGroup` = 0 AND `ConditionTypeOrReference` = 1 AND `ConditionTarget` = 1
    AND `ConditionValue1` = 22805 AND `ConditionValue2` = 0 AND `ConditionValue3` = 0
    AND `NegativeCondition` = 0;

UPDATE `conditions` SET `SourceGroup` = 6, `SourceId` = 0
WHERE `SourceTypeOrReferenceId` = 22 AND `SourceGroup` = 0 AND `SourceEntry` = 18092 AND `SourceId` = 6
    AND `ElseGroup` = 0 AND `ConditionTypeOrReference` = 1 AND `ConditionTarget` = 1
    AND `ConditionValue1` = 22805 AND `ConditionValue2` = 0 AND `ConditionValue3` = 0
    AND `NegativeCondition` = 1;
