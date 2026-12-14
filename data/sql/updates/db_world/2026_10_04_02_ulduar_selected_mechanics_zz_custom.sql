-- Selected Ulduar mechanics adapted from AzerothCore #27610, #27265, #27711 and #27469.
-- Razorscale's script controls airborne movement. Disable general flight capability so her permanent-ground chase
-- does not follow a Wing Buffet victim into the air. Preserve all other movement settings and both difficulties.
UPDATE `creature_template_movement` SET `Flight` = 0 WHERE `CreatureId` IN (33186, 33724);

-- Spinning Up and the Laser Barrage channel follow the moving DB Target, not VX-001 itself.
-- Change only the existing entry-target conditions; preserve the MK II force-cast and unrelated restrictions.
UPDATE `conditions` SET `ConditionValue2` = 33576,
    `Comment` = 'Spinning Up / Laser Barrage (Mimiron) - EFFECT_0 targets Mimiron DB Target'
WHERE `SourceTypeOrReferenceId` = 13 AND `SourceGroup` = 1 AND `SourceEntry` IN (63414, 63274)
    AND `SourceId` = 0 AND `ElseGroup` = 0 AND `ConditionTypeOrReference` = 31 AND `ConditionTarget` = 0
    AND `ConditionValue1` = 3 AND `ConditionValue2` = 33651 AND `NegativeCondition` = 0;

-- The barrage hold is cast only by Leviathan MK II. Preserve any unrelated conditions on this spell.
DELETE FROM `conditions`
WHERE `SourceTypeOrReferenceId` = 17 AND `SourceGroup` = 0 AND `SourceEntry` = 66490 AND `SourceId` = 0
    AND `ElseGroup` = 0 AND `ConditionTypeOrReference` = 31 AND `ConditionTarget` = 0
    AND `ConditionValue1` = 3 AND `ConditionValue2` = 33432 AND `ConditionValue3` = 0 AND `NegativeCondition` = 0;
INSERT INTO `conditions` (`SourceTypeOrReferenceId`, `SourceGroup`, `SourceEntry`, `SourceId`, `ElseGroup`,
    `ConditionTypeOrReference`, `ConditionTarget`, `ConditionValue1`, `ConditionValue2`, `ConditionValue3`,
    `NegativeCondition`, `ErrorType`, `ErrorTextId`, `ScriptName`, `Comment`) VALUES
(17, 0, 66490, 0, 0, 31, 0, 3, 33432, 0, 0, 0, 0, '', 'Laser Barrage hold (66490) requires Leviathan MK II');

-- Burst Target already has IMMUNE_TO_NPC. TriggerAI keeps the aim point stationary instead of chasing the player.
UPDATE `creature_template` SET `flags_extra` = `flags_extra` | 128 WHERE `entry` = 34211;

-- Preserve all other custom attributes; removing CONE_LINE enables the existing 10-degree spell_cone row.
UPDATE `spell_custom_attr` SET `attributes` = `attributes` & ~4 WHERE `spell_id` = 63293;
