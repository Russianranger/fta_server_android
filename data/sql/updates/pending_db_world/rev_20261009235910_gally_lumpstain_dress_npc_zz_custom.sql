-- Gally Lumpstain: female Goblin prisoner in Brown Linen Pants and the Tabard of the Argent Dawn.
-- Dress NPC gear fields use item display IDs: item 4343 -> 12388; item 22999 -> 35396.
-- The module supplies the female model and mirror-image flag; retain her existing quest AI and spawn.
DELETE FROM `mod_dress_npc_outfit` WHERE `entry` = 49356;
INSERT INTO `mod_dress_npc_outfit`
(`entry`, `race`, `gender`, `skin`, `face`, `hair`, `haircolor`, `facialhair`,
 `head`, `shoulders`, `body`, `chest`, `waist`, `legs`, `feet`, `wrists`, `hands`, `back`, `tabard`)
VALUES
(49356, 9, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 12388, 0, 0, 0, 0, 35396);
