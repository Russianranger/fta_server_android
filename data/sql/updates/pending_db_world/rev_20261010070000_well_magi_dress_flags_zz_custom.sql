-- Keep the dress-NPC request flag in the three summoned magi's persistent templates as well as the module.
-- The existing outfits and player display models are retained. No spell_dbc rows are inserted or changed.
UPDATE `creature_template` SET `unit_flags2` = `unit_flags2` | 16 WHERE `entry` IN (939021, 939022, 939023);
