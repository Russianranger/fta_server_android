-- Lock 57 is the normal, zero-skill Opening interaction used by Battered and Solid Chests.
-- Lock 0 makes SPELL_EFFECT_OPEN_LOCK reject these wardrobes with SPELL_FAILED_BAD_TARGETS.
UPDATE `gameobject_template` SET `Data0` = 57 WHERE `type` = 3 AND `entry` IN (
    910950, 910951, 910952, 910953, 910954, 910955, 910956, 910957, 910958);
