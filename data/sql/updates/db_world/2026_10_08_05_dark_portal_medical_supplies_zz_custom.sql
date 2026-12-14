-- Five total uses per saved expedition, delivered to the raid leader in one stack of five.
-- Matching Item.dbc/Spell.dbc 901401 and the controller's V6 save format are required.
DELETE FROM `item_template` WHERE `entry` = 901401;
INSERT INTO `item_template`
(`entry`, `class`, `subclass`, `name`, `displayid`, `Quality`, `Flags`, `ItemLevel`, `RequiredLevel`,
 `maxcount`, `stackable`, `spellid_1`, `spelltrigger_1`, `spellcharges_1`, `spellcooldown_1`,
 `spellcategorycooldown_1`, `bonding`, `description`, `Material`, `Map`, `ScriptName`, `VerifiedBuild`)
VALUES
(901401, 0, 0, 'Expedition Medical Supplies', 39455, 1, 8388608, 70, 70,
 5, 5, 901401, 0, -1, 180000, 0, 1,
 'Supplies entrusted to the expedition commander for the defense of the Dark Portal.',
 7, 901, 'item_dark_portal_medical_supplies', 12340);
