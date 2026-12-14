-- Player power-up appearances only. Preserve every neutral buff mechanic and pickup-feedback spell.
-- Requires matched client Spell/SpellVisual/SpellVisualKit and server DBC mirrors. No C++ build is needed.
-- State kits have no CharProc, animations, sound, screen shake, missiles, damage or spellbook grants.

UPDATE `spell_dbc` SET `SpellVisualID_1` = 975400 WHERE `ID` = 975100;
UPDATE `spell_dbc` SET `SpellVisualID_1` = 975401 WHERE `ID` = 975101;
UPDATE `spell_dbc` SET `SpellVisualID_1` = 975402 WHERE `ID` = 975102;
UPDATE `spell_dbc` SET `SpellVisualID_1` = 975403 WHERE `ID` = 975103;
UPDATE `spell_dbc` SET `SpellVisualID_1` = 975404 WHERE `ID` = 975104;
UPDATE `spell_dbc` SET `SpellVisualID_1` = 975405 WHERE `ID` = 975105;
UPDATE `spell_dbc` SET `SpellVisualID_1` = 975406 WHERE `ID` = 975106;
UPDATE `spell_dbc` SET `SpellVisualID_1` = 975407 WHERE `ID` = 975107;

DELETE FROM `spellvisual_dbc` WHERE `ID` IN (975400,975401,975402,975403,975404,975405,975406,975407);
INSERT INTO `spellvisual_dbc` (
    `ID`, `PrecastKit`, `CastKit`, `ImpactKit`, `StateKit`, `StateDoneKit`, `ChannelKit`, `HasMissile`,
    `MissileModel`, `MissilePathType`, `MissileDestinationAttachment`, `MissileSound`, `AnimEventSoundID`, `Flags`,
    `CasterImpactKit`, `TargetImpactKit`, `MissileAttachment`, `MissileFollowGroundHeight`,
    `MissileFollowGroundDropSpeed`, `MissileFollowGroundApproach`, `MissileFollowGroundFlags`, `MissileMotion`,
    `MissileTargetingKit`, `InstantAreaKit`, `ImpactAreaKit`, `PersistentAreaKit`, `MissileCastOffsetX`,
    `MissileCastOffsetY`, `MissileCastOffsetZ`, `MissileImpactOffsetX`, `MissileImpactOffsetY`,
    `MissileImpactOffsetZ`
) VALUES
(975400, 0, 0, 0, 975500, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0),
(975401, 0, 0, 0, 975501, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0),
(975402, 0, 0, 0, 975502, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0),
(975403, 0, 0, 0, 975503, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0),
(975404, 0, 0, 0, 975504, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0),
(975405, 0, 0, 0, 975505, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0),
(975406, 0, 0, 975506, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0),
(975407, 0, 0, 0, 975507, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0);
