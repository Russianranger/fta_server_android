-- Require completed encounters and a confirmed permanent bind before opening the owned raid caches.
UPDATE `gameobject_template` SET `ScriptName` = 'go_fta_raid_cache' WHERE `entry` IN (939001, 939002);
