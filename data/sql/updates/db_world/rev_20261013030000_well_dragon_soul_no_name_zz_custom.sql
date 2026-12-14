-- The Dragon Soul is a dedicated scene prop; its existing hide-name flags did not suppress the visible label.
-- U+00A0 supplies a non-empty blank name. Hex notation keeps invisible characters out of this migration.
UPDATE `creature_template` SET `name` = 0xC2A0, `subname` = NULL,
    `type_flags` = `type_flags` | 1074790400
WHERE `entry` = 939027;

-- Keep localized creature queries equally nameless without adding or removing locale rows.
UPDATE `creature_template_locale` SET `Name` = 0xC2A0, `Title` = ''
WHERE `entry` = 939027;
