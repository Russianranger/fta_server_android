-- Update required, pre-existing overrides only. New Warframe spells are supplied by Spell.dbc.

UPDATE `spell_dbc` SET `EffectBasePoints_1` = 32,
    `Description_Lang_enUS` = CONCAT(
        'You cause the earth at the target location to tremble and break, dealing $s',
        '1 Physical damage every 1 sec to enemies within 8 yards, with a 10% chance ',
        'to knock them down. Lasts 10 sec.')
WHERE `ID` = 883258;

UPDATE `spell_dbc` SET `EffectBasePoints_1` = 49,
    `Description_Lang_enUS` = CONCAT(
        'You cause the earth at the target location to tremble and break, dealing $s',
        '1 Physical damage every 1 sec to enemies within 8 yards, with a 10% chance ',
        'to knock them down. Lasts 10 sec.')
WHERE `ID` = 883259;

UPDATE `spell_dbc` SET `EffectBasePoints_1` = 82,
    `Description_Lang_enUS` = CONCAT(
        'You cause the earth at the target location to tremble and break, dealing $s',
        '1 Physical damage every 1 sec to enemies within 8 yards, with a 10% chance ',
        'to knock them down. Lasts 10 sec.')
WHERE `ID` = 883260;

UPDATE `spell_dbc` SET `EffectBasePoints_1` = 109,
    `Description_Lang_enUS` = CONCAT(
        'You cause the earth at the target location to tremble and break, dealing $s',
        '1 Physical damage every 1 sec to enemies within 8 yards, with a 10% chance ',
        'to knock them down. Lasts 10 sec.')
WHERE `ID` = 883261;

UPDATE `spell_dbc` SET `EffectBasePoints_1` = 142,
    `Description_Lang_enUS` = CONCAT(
        'You cause the earth at the target location to tremble and break, dealing $s',
        '1 Physical damage every 1 sec to enemies within 8 yards, with a 10% chance ',
        'to knock them down. Lasts 10 sec.')
WHERE `ID` = 883262;

UPDATE `spell_dbc` SET `EffectBasePoints_1` = 40,
    `EffectDieSides_1` = 8,
    `EffectRealPointsPerLevel_1` = 0.9350000023841858
WHERE `ID` = 979510;

UPDATE `spell_dbc` SET `EffectBasePoints_1` = 86,
    `EffectDieSides_1` = 13,
    `EffectRealPointsPerLevel_1` = 1.3600000143051147
WHERE `ID` = 979511;

UPDATE `spell_dbc` SET `EffectBasePoints_1` = 155,
    `EffectDieSides_1` = 22,
    `EffectRealPointsPerLevel_1` = 1.8700000047683716
WHERE `ID` = 979512;

UPDATE `spell_dbc` SET `EffectBasePoints_1` = 238,
    `EffectDieSides_1` = 31,
    `EffectRealPointsPerLevel_1` = 2.379999876022339
WHERE `ID` = 979513;

UPDATE `spell_dbc` SET `EffectBasePoints_1` = 336,
    `EffectDieSides_1` = 40,
    `EffectRealPointsPerLevel_1` = 2.890000104904175
WHERE `ID` = 979514;

UPDATE `spell_dbc` SET `EffectBasePoints_1` = 439,
    `EffectDieSides_1` = 52,
    `EffectRealPointsPerLevel_1` = 3.315000057220459
WHERE `ID` = 979515;

UPDATE `spell_dbc` SET `EffectBasePoints_1` = 617,
    `EffectDieSides_1` = 74,
    `EffectRealPointsPerLevel_1` = 3.825000047683716
WHERE `ID` = 979516;

UPDATE `spell_dbc` SET `EffectBasePoints_1` = 641,
    `EffectDieSides_1` = 76,
    `EffectRealPointsPerLevel_1` = 3.825000047683716
WHERE `ID` = 979517;

UPDATE `spell_dbc` SET `EffectBasePoints_1` = 758,
    `EffectDieSides_1` = 89,
    `EffectRealPointsPerLevel_1` = 3.825000047683716
WHERE `ID` = 979518;
