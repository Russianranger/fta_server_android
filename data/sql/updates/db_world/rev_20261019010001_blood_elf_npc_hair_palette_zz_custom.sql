-- Blood Elf NPCBots use the normal 20-color bank (zero-based 0..19).
-- Normalize outliers on every recipient installation; preserve already valid bot appearances.
UPDATE `creature_template_npcbot_appearance` AS `appearance`
INNER JOIN `creature_template_npcbot_extras` AS `extras` ON `extras`.`entry` = `appearance`.`entry`
SET `appearance`.`haircolor` = FLOOR(RAND() * 20) WHERE `extras`.`race` = 10 AND `appearance`.`haircolor` > 19;

-- DressNPCs and the core outfit loader store their own hair byte independently of NPCBots.
SELECT IF(EXISTS (
    SELECT 1 FROM `information_schema`.`tables`
    WHERE `table_schema` = DATABASE() AND `table_name` = 'mod_dress_npc_outfit'
), 'UPDATE `mod_dress_npc_outfit` SET `haircolor` = FLOOR(RAND() * 20) WHERE `race` = 10 AND `haircolor` > 19',
   'DO 0') INTO @blood_elf_dress_update;
PREPARE blood_elf_dress_update FROM @blood_elf_dress_update;
EXECUTE blood_elf_dress_update;
DEALLOCATE PREPARE blood_elf_dress_update;

UPDATE `creature_template_outfits`
SET `haircolor` = FLOOR(RAND() * 20) WHERE `race` = 10 AND `haircolor` > 19;
