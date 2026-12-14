-- Matching Legionbreaker protection-artifact pair, cosmetic and unrestricted.
-- Legion build 26972: appearance set 245, base tint modifier 29, existing native displays.
DELETE FROM `item_template` WHERE `entry` IN (900961, 900962);
INSERT INTO `item_template` (
    `entry`, `class`, `subclass`, `SoundOverrideSubclass`, `name`, `displayid`, `Quality`,
    `BuyCount`, `InventoryType`, `AllowableClass`, `AllowableRace`, `ItemLevel`, `RequiredLevel`,
    `stackable`, `dmg_min1`, `dmg_max1`, `delay`, `Material`, `sheath`, `VerifiedBuild`
) VALUES (
    900961, 2, 4, -1, 'Legionbreaker - Scaleshard', 155488, 6,
    1, 13, -1, -1, 1, 0, 1, 1, 2, 2400, 1, 1, 12340
), (
    900962, 4, 6, -1, 'Legionbreaker - Scale of the Earth-Warder', 157903, 6,
    1, 14, -1, -1, 1, 0, 1, 0, 0, 0, 1, 4, 12340
);
