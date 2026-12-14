-- --------------------------------------------------------
-- Host:                         127.0.0.1
-- Server version:               8.4.2 - MySQL Community Server - GPL
-- Server OS:                    Win64
-- HeidiSQL Version:             12.17.0.7270
-- --------------------------------------------------------

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET NAMES utf8 */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

-- Dumping structure for trigger acore_world.trg_ct_spellshim_bi
DROP TRIGGER IF EXISTS `trg_ct_spellshim_bi`;
SET @OLDTMP_SQL_MODE=@@SQL_MODE, SQL_MODE='ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
DELIMITER //
CREATE TRIGGER `trg_ct_spellshim_bi` BEFORE INSERT ON `creature_template_spell_editor_shim` FOR EACH ROW BEGIN
  -- 1) Upsert base creature_template row (your schema supports these columns)
  INSERT INTO `creature_template` (`entry`, `name`, `subname`, `IconName`, `faction`)
  VALUES (NEW.`entry`, NEW.`name`, NULLIF(NEW.`subname`, ''), NULLIF(NEW.`IconName`, ''), NEW.`faction`)
  ON DUPLICATE KEY UPDATE
    `name`    = VALUES(`name`),
    `subname` = VALUES(`subname`),
    `IconName`= VALUES(`IconName`),
    `faction` = VALUES(`faction`);

  -- 2) Upsert model mapping (puts display id into Idx=0)
  INSERT INTO `creature_template_model`
    (`CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`, `Probability`)
  VALUES
    (NEW.`entry`, 0, NEW.`modelid1`, 1.0, 1.0)
  ON DUPLICATE KEY UPDATE
    `CreatureDisplayID` = VALUES(`CreatureDisplayID`),
    `DisplayScale`      = VALUES(`DisplayScale`),
    `Probability`       = VALUES(`Probability`);
END//
DELIMITER ;
SET SQL_MODE=@OLDTMP_SQL_MODE;

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
