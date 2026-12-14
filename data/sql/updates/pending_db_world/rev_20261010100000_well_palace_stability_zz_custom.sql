-- Current audited baseline: all three magi have HealthModifier 43.554 and DamageModifier 5.
-- Absolute values make reapplying the migration safe. DamageModifier controls melee, not spell base points.
UPDATE `creature_template` SET `HealthModifier` = 87.108, `DamageModifier` = 6
WHERE `entry` IN (939021, 939022, 939023);

-- Props/projectiles remain visible, but cannot draw a floating unit name or nameplate.
-- CREATURE_TYPE_FLAG_NO_NAME_PLATE | CREATURE_TYPE_FLAG_DO_NOT_RENDER_OBJECT_NAME.
UPDATE `creature_template` SET `type_flags` = `type_flags` | 1074790400
WHERE `entry` IN (939027, 939036);

-- Private native Arcane Bomb appearance; the shared display 950094 remains untouched.
UPDATE `creature_template_model` SET `CreatureDisplayID` = 939142
WHERE `CreatureID` = 939036 AND `Idx` = 0;
DELETE FROM `creature_model_info` WHERE `DisplayID` = 939142;
INSERT INTO `creature_model_info` (`DisplayID`, `BoundingRadius`, `CombatReach`, `Gender`, `DisplayID_Other_Gender`)
SELECT 939142, `BoundingRadius`, `CombatReach`, `Gender`, 0
FROM `creature_model_info` WHERE `DisplayID` = 950094;

-- These eight spell_dbc rows already existed before this repair. Update them to match Spell.dbc.
-- The two new splash spells 939144/939145 exist only in Spell.dbc; do not insert duplicate overrides.
UPDATE `spell_dbc` SET `EffectBasePoints_1` = 1679 WHERE `ID` IN (939117, 939118);
UPDATE `spell_dbc` SET `EffectBasePoints_1` = 4499 WHERE `ID` IN (939119, 939120);
UPDATE `spell_dbc` SET `EffectBasePoints_1` = 2999 WHERE `ID` = 939121;
UPDATE `spell_dbc` SET `EffectBasePoints_1` = 3299 WHERE `ID` = 939122;
UPDATE `spell_dbc` SET `EffectBasePoints_1` = 6749, `SpellVisualID_1` = 939142 WHERE `ID` = 939123;
UPDATE `spell_dbc` SET `EffectBasePoints_1` = 1919 WHERE `ID` = 939132;
