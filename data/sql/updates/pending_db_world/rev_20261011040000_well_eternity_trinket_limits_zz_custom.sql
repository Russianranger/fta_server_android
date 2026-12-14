-- Retain the native TBC donors' Unique-Equipped restriction and remove the copied vendor-refund flag.
-- Each trinket keeps its item-level 138 stats, native use effect, duration and cooldown.
UPDATE `item_template` SET `Flags` = (`Flags` & ~0x1000) | 0x80000
WHERE `entry` IN (939346,939347,939348,939349) AND `InventoryType` = 12;
