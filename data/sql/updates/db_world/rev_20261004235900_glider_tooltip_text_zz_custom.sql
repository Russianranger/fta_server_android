-- Player-facing glider flavor and schematic text. No item mechanics are changed.
UPDATE `item_template` SET `description` = 'Folding wings packed into a battered metal frame.'
WHERE `entry` = 109076 AND `spellid_1` = 126389;

UPDATE `item_template` SET `description` = 'Sturdy arcanite struts support a broad pair of runecloth wings.'
WHERE `entry` = 981310 AND `spellid_1` = 126389;

UPDATE `item_template` SET `description` = 'Netherweave sails stretched taut over an adamantite frame.'
WHERE `entry` = 981311 AND `spellid_1` = 126389;

UPDATE `item_template` SET `description` = 'Frostweave wings reinforced with titansteel bracing.'
WHERE `entry` = 981312 AND `spellid_1` = 126389;

UPDATE `item_template` SET `description` = 'Teaches you how to make an Ironwing Glider.'
WHERE `entry` = 981313 AND `spellid_2` = 126424;

UPDATE `item_template` SET `description` = 'Teaches you how to make a Felweave Glider.'
WHERE `entry` = 981314 AND `spellid_2` = 126425;

UPDATE `item_template` SET `description` = 'Teaches you how to make a Frostwind Glider.'
WHERE `entry` = 981315 AND `spellid_2` = 126426;
