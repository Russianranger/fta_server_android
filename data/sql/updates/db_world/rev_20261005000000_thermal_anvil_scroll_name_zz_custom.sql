-- Thermal Anvil tooltip correction. Engineering requirements remain enforced by data, script, and loot condition.
UPDATE `gameobject_template` SET `name` = 'Thermal Anvil Schematic' WHERE `entry` = 900502;
UPDATE `item_template` SET `description` = '' WHERE `entry` = 811501;
