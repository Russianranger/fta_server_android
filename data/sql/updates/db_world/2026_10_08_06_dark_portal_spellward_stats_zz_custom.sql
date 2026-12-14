-- Dark Portal: match Emberwatch Spellward's caster stats to the installed Talisman of Nightbane (28603).
-- Retain Dragonheart Flameshield's armor/block. Other equipment and all four trinkets remain unchanged.
UPDATE `item_template` SET `stat_value2` = 19, `stat_value3` = 40, `stat_value4` = 17
WHERE `entry` = 901148 AND `stat_type2` = 5 AND `stat_type3` = 45 AND `stat_type4` = 32;
