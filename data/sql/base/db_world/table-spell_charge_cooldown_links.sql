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

-- Dumping structure for table acore_world.spell_charge_cooldown_links
DROP TABLE IF EXISTS `spell_charge_cooldown_links`;
CREATE TABLE IF NOT EXISTS `spell_charge_cooldown_links` (
  `spell` int unsigned NOT NULL COMMENT 'Linked spell first-rank ID',
  `sharedSpell` int unsigned NOT NULL COMMENT 'Canonical first-rank ID in spell_charge_cooldowns',
  `comment` varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`spell`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Dumping data for table acore_world.spell_charge_cooldown_links: ~2 rows (approximately)
DELETE FROM `spell_charge_cooldown_links`;
INSERT INTO `spell_charge_cooldown_links` (`spell`, `sharedSpell`, `comment`) VALUES
	(2643, 19434, 'Multi-Shot shares the Aimed Shot pool; all ranks of both spells'),
	(16188, 16166, 'Shared Elemental Mastery / Nature\'s Swiftness charges');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
