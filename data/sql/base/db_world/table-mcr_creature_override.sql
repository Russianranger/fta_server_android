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

-- Dumping structure for table acore_world.mcr_creature_override
DROP TABLE IF EXISTS `mcr_creature_override`;
CREATE TABLE IF NOT EXISTS `mcr_creature_override` (
  `entry` int unsigned NOT NULL,
  `hp_mult` float DEFAULT NULL,
  `damage_mult` float DEFAULT NULL,
  `spell_mult` float DEFAULT NULL,
  `notes` varchar(255) DEFAULT NULL COMMENT 'Freeform notes (not used by server logic)',
  PRIMARY KEY (`entry`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Dumping data for table acore_world.mcr_creature_override: ~53 rows (approximately)
DELETE FROM `mcr_creature_override`;
INSERT INTO `mcr_creature_override` (`entry`, `hp_mult`, `damage_mult`, `spell_mult`, `notes`) VALUES
	(15691, 2.1, 1.3, 1.3, 'Curator - Kara'),
	(16808, 1.75, 1, 1, 'Kargath Bladefist - N'),
	(17007, 2, 1.4, 1.4, 'Kara Moroes NPC'),
	(17256, 1.2, 1, 1, 'Hellfire Channeler - Magtheridon\'s Lair'),
	(17377, 4, 1.15, 1.18, 'Kelidan - Blood Furnace (H)'),
	(17380, 3.25, 1.15, 1.18, 'Broggok - Blood Furnace'),
	(17381, 3.5, 1.15, 1.15, 'The Maker - Blood Furnace'),
	(17398, 1, 1, 1, 'Nascent Fel Orcs - H'),
	(17454, 0.4, 0.7, 0.5, 'Burning Abyssal - Magtheridon\'s Lair'),
	(17711, 1.25, 1, 1, 'Doomwalker'),
	(17816, 1, 0.75, 0.75, 'Bogstrok - Slave Pens'),
	(17941, 3.25, 1.18, 1.18, 'Mennu - Slave Pens'),
	(17942, 2.4, 1.13, 1.14, 'Quagmirran - Slave Pens'),
	(17991, 2.5, 1.12, 1.12, 'Rokmar - Slave Pens'),
	(18044, 2.5, 1.15, 1.35, 'Rajis Fyashe (Q)'),
	(18179, 1, 0.5, 0.5, 'Corrupted Nova Totem - Slave Pens'),
	(18192, 0.33, 0.65, 0.65, 'Halaa Guard - H'),
	(18256, 0.33, 0.65, 0.65, 'Halaa Guard - A'),
	(18371, 4.8, 1.15, 1.35, 'Shirrak the Dead Watcher - N'),
	(18601, 3.75, 1.15, 1.18, 'Broggok - Blood Furnace (H)'),
	(18607, 4, 1.15, 1.18, 'Kelidan - Blood Furnace (H)'),
	(18612, 1, 1, 1, 'Nascent Fel Orcs - H'),
	(18621, 3.5, 1.15, 1.15, 'The Maker - Blood Furnace (H)'),
	(18728, 1.37, 1, 1, 'Doomlord Kazzak'),
	(18805, 1.77, 1.25, 1.25, 'High Astromancer Solaran'),
	(18829, 1, 1, 1, 'Hellfire Warder - Magtheridon\'s Lair'),
	(19872, 2, 1.4, 1.4, 'Kara Moroes NPC'),
	(19873, 2, 1.4, 1.4, 'Kara Moroes NPC'),
	(19874, 2, 1.4, 1.4, 'Kara Moroes NPC'),
	(19875, 2, 1.4, 1.4, 'Kara Moroes NPC'),
	(19876, 2, 1.4, 1.4, 'Kara Moroes NPC'),
	(19884, 1, 0.75, 0.75, 'Bogstrok  - Slave Pens'),
	(19893, 3.25, 1.18, 1.18, 'Mennu - Slave Pens (H)'),
	(19894, 2.4, 1.13, 1.14, 'Quagmirran - Slave Pens (H)'),
	(19895, 2.5, 1.12, 1.12, 'Rokmar - Slave Pens (H)'),
	(19899, 1, 0.5, 0.5, 'Corrupted Nova Totem - Slave Pens'),
	(20060, 1, 0.88, 0.85, 'Lord Sanguinar - TK'),
	(20062, 1, 0.88, 0.85, 'Grand Astromancer Capernian - TK'),
	(20063, 1, 0.88, 0.85, 'Master Engineer Telonicus - TK'),
	(20064, 1, 1, 1, 'Thaladred the Darkener - TK'),
	(20318, 4.8, 1.15, 1.35, 'Shirrak the Dead Watcher - H'),
	(20597, 1.75, 1, 1, 'Kargath Bladefist - H'),
	(20869, 0.5, 1, 0.7, 'Arcatraz Sentinel'),
	(21586, 0.5, 1, 0.7, 'Arcatraz Sentinel N'),
	(22917, 1.2, 0.9, 0.85, 'Illidan Stormrage'),
	(22997, 1, 0.93, 0.93, 'Illidan - Flame of Azzinoth'),
	(23375, 0.95, 0.9, 0.85, 'Illidan - Shadow Demon'),
	(23498, 1, 1.25, 1.25, 'Illidan - Parasitic Shadowfiend'),
	(24434, 0.5, 1, 0.7, 'Arcatraz Sentinel'),
	(25502, 1, 1, 0.95, 'Sunwell - Shield Orb'),
	(25772, 1, 1, 1, 'Void Sentinel - Sunwell'),
	(25824, 1, 1, 1, 'Void Spawn - Sunwell'),
	(25882, 1, 0.8, 0.95, 'Brutallus - Sunwell'),
	(33838, 0.33, 0.5, 0.5, 'Enslaved Fire Elemental - Slave Pens'),
	(351000, 1.15, 1.15, 1.12, 'Thaddius - Naxx 40'),
	(351018, 1.18, 1, 1, 'Sapphiron - Naxx 40'),
	(351020, 1.15, 1, 1.08, 'Loatheb - Naxx 40'),
	(351028, 1.2, 1, 1, 'Patchwerk - Naxx 40');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
