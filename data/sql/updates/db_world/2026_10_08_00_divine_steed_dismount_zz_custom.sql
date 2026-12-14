-- Divine Steed ends when casting or attacking and uses the native Charger summon visual.
-- Publish the matching Spell.dbc row to all clients and servers, then restart worldserver.
-- CAST (0x4) and MELEE_ATTACK (0x1000) use the existing native interrupt paths.
UPDATE `spell_dbc` SET `AuraInterruptFlags` = `AuraInterruptFlags` | 0x00001004,
    `SpellVisualID_1` = 3339,
    `Description_Lang_enUS` = CONCAT(
        'Leap atop your Charger for 4 sec, increasing movement speed by 100%. ',
        'Usable indoors and in combat. Casting a spell or attacking ends the effect. ',
        '2 charges, with a 1 min recovery per charge.')
WHERE `ID` = 940304;
