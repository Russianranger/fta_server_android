-- AQ scepter components stored as normal/conditional loot bypass the quest-drop module hook.
-- Use native ITEM_FLAG_MULTI_DROP so each eligible party/raid member has their own corpse copy.
-- Preserve the Agent of Nozdormu / quest conditions, drop chances, stack sizes and all other flags.
-- This native AQ progression rule remains active independently of QuestParty.Enable.
UPDATE `item_template` SET `Flags` = `Flags` | 2048 WHERE `entry` IN (
20384, -- Silithid Carapace Fragment
21024, -- Chimaerok Tenderloin (also retains its normal cooking-material use)
21103, 21104, 21105, 21106, 21107, 21108, 21109, 21110 -- Draconic for Dummies chapters I-VIII
);
