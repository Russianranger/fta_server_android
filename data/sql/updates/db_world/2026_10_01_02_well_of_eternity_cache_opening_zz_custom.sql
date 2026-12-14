-- Use the stock raid-chest lock for ordinary Opening. Encounter flags and permanent-save checks still gate loot.
UPDATE `gameobject_template` SET `data0` = 57 WHERE `entry` IN (939001, 939002) AND `type` = 3;
