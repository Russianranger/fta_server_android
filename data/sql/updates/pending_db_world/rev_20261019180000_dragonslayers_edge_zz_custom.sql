-- Dragonslayer's Edge: existing red Valarjar hidden-artifact appearance, with native PHYS.
-- Cosmetic two-handed axe; Item.dbc entry 900960 uses existing display 158092.
DELETE FROM `item_template` WHERE `entry` = 900960;
INSERT INTO `item_template` (
    `entry`, `class`, `subclass`, `SoundOverrideSubclass`, `name`, `displayid`, `Quality`,
    `BuyCount`, `InventoryType`, `AllowableClass`, `AllowableRace`, `ItemLevel`, `RequiredLevel`,
    `stackable`, `dmg_min1`, `dmg_max1`, `delay`, `Material`, `sheath`, `VerifiedBuild`
) VALUES (
    900960, 2, 1, -1, 'Dragonslayer''s Edge', 158092, 6,
    1, 17, -1, -1, 1, 0,
    1, 1, 2, 2600, 1, 1, 12340
);
