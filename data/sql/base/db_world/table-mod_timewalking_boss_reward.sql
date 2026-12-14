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

-- Dumping structure for table acore_world.mod_timewalking_boss_reward
DROP TABLE IF EXISTS `mod_timewalking_boss_reward`;
CREATE TABLE IF NOT EXISTS `mod_timewalking_boss_reward` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  `map_id` mediumint unsigned NOT NULL DEFAULT '0' COMMENT '0 = any Timewalking map',
  `creature_entry` mediumint unsigned NOT NULL DEFAULT '0' COMMENT '0 = any dungeon/raid boss; nonzero = specific boss',
  `player_level` tinyint unsigned NOT NULL COMMENT '70 or 80',
  `item_entry` mediumint unsigned NOT NULL,
  `min_count` int unsigned NOT NULL DEFAULT '1',
  `max_count` int unsigned NOT NULL DEFAULT '1',
  `chance` float NOT NULL DEFAULT '100',
  `comment` varchar(120) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_mod_tw_reward_lookup` (`map_id`,`creature_entry`,`player_level`)
) ENGINE=InnoDB AUTO_INCREMENT=114 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Dumping data for table acore_world.mod_timewalking_boss_reward: ~113 rows (approximately)
DELETE FROM `mod_timewalking_boss_reward`;
INSERT INTO `mod_timewalking_boss_reward` (`id`, `enabled`, `map_id`, `creature_entry`, `player_level`, `item_entry`, `min_count`, `max_count`, `chance`, `comment`) VALUES
	(1, 1, 0, 0, 70, 29434, 1, 2, 100, 'Level 70 Timewalking boss bonus'),
	(2, 1, 0, 0, 80, 40752, 1, 2, 100, 'Level 80 Timewalking boss bonus'),
	(3, 1, 409, 0, 70, 29434, 1, 1, 100, 'Level 70 Timewalking MC Raid boss bonus'),
	(4, 1, 0, 0, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Lucky Coin bonus'),
	(5, 1, 0, 0, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Lucky Coin bonus'),
	(6, 1, 109, 5712, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Zolo bonus'),
	(7, 1, 109, 5712, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Zolo bonus'),
	(8, 1, 109, 5712, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Zolo Lucky Coin bonus'),
	(9, 1, 109, 5712, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Zolo Lucky Coin bonus'),
	(10, 1, 109, 5713, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Gasher bonus'),
	(11, 1, 109, 5713, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Gasher bonus'),
	(12, 1, 109, 5713, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Gasher Lucky Coin bonus'),
	(13, 1, 109, 5713, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Gasher Lucky Coin bonus'),
	(14, 1, 109, 5714, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Loro bonus'),
	(15, 1, 109, 5714, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Loro bonus'),
	(16, 1, 109, 5714, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Loro Lucky Coin bonus'),
	(17, 1, 109, 5714, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Loro Lucky Coin bonus'),
	(18, 1, 109, 5715, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Hukku bonus'),
	(19, 1, 109, 5715, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Hukku bonus'),
	(20, 1, 109, 5715, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Hukku Lucky Coin bonus'),
	(21, 1, 109, 5715, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Hukku Lucky Coin bonus'),
	(22, 1, 109, 5716, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Zul\'Lor bonus'),
	(23, 1, 109, 5716, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Zul\'Lor bonus'),
	(24, 1, 109, 5716, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Zul\'Lor Lucky Coin bonus'),
	(25, 1, 109, 5716, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Zul\'Lor Lucky Coin bonus'),
	(26, 1, 109, 5717, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Mijan bonus'),
	(27, 1, 109, 5717, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Mijan bonus'),
	(28, 1, 109, 5717, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Mijan Lucky Coin bonus'),
	(29, 1, 109, 5717, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Mijan Lucky Coin bonus'),
	(30, 1, 33, 14682, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Sever bonus'),
	(31, 1, 33, 14682, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Sever bonus'),
	(32, 1, 33, 14682, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Sever Lucky Coin bonus'),
	(33, 1, 33, 14682, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Sever Lucky Coin bonus'),
	(34, 1, 129, 14686, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Lady Falther\'ess bonus'),
	(35, 1, 129, 14686, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Lady Falther\'ess bonus'),
	(36, 1, 129, 14686, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Lady Falther\'ess Lucky Coin bonus'),
	(37, 1, 129, 14686, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Lady Falther\'ess Lucky Coin bonus'),
	(38, 1, 189, 14693, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Scorn bonus'),
	(39, 1, 189, 14693, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Scorn bonus'),
	(40, 1, 189, 14693, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Scorn Lucky Coin bonus'),
	(41, 1, 189, 14693, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Scorn Lucky Coin bonus'),
	(42, 1, 329, 14684, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Balzaphon bonus'),
	(43, 1, 329, 14684, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Balzaphon bonus'),
	(44, 1, 329, 14684, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Balzaphon Lucky Coin bonus'),
	(45, 1, 329, 14684, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Balzaphon Lucky Coin bonus'),
	(46, 1, 429, 14690, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Revanchion bonus'),
	(47, 1, 429, 14690, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Revanchion bonus'),
	(48, 1, 429, 14690, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Revanchion Lucky Coin bonus'),
	(49, 1, 429, 14690, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Revanchion Lucky Coin bonus'),
	(50, 1, 289, 14695, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Lord Blackwood bonus'),
	(51, 1, 289, 14695, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Lord Blackwood bonus'),
	(52, 1, 289, 14695, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Lord Blackwood Lucky Coin bonus'),
	(53, 1, 289, 14695, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Lord Blackwood Lucky Coin bonus'),
	(54, 1, 33, 614682, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Sever Lucky Coin bonus'),
	(55, 1, 33, 614682, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Sever Lucky Coin bonus'),
	(56, 1, 33, 614682, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Sever bonus'),
	(57, 1, 33, 614682, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Sever bonus'),
	(58, 1, 230, 9027, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Gorosh the Dervish bonus'),
	(59, 1, 230, 9027, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Gorosh the Dervish bonus'),
	(60, 1, 230, 9027, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Gorosh the Dervish Lucky Coin bonus'),
	(61, 1, 230, 9027, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Gorosh the Dervish Lucky Coin bonus'),
	(62, 1, 230, 9028, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Grizzle bonus'),
	(63, 1, 230, 9028, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Grizzle bonus'),
	(64, 1, 230, 9028, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Grizzle Lucky Coin bonus'),
	(65, 1, 230, 9028, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Grizzle Lucky Coin bonus'),
	(66, 1, 230, 9029, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Eviscerator bonus'),
	(67, 1, 230, 9029, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Eviscerator bonus'),
	(68, 1, 230, 9029, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Eviscerator Lucky Coin bonus'),
	(69, 1, 230, 9029, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Eviscerator Lucky Coin bonus'),
	(70, 1, 230, 9030, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Ok\'thor the Breaker bonus'),
	(71, 1, 230, 9030, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Ok\'thor the Breaker bonus'),
	(72, 1, 230, 9030, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Ok\'thor the Breaker Lucky Coin bonus'),
	(73, 1, 230, 9030, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Ok\'thor the Breaker Lucky Coin bonus'),
	(74, 1, 230, 9031, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Anub\'shiah bonus'),
	(75, 1, 230, 9031, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Anub\'shiah bonus'),
	(76, 1, 230, 9031, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Anub\'shiah Lucky Coin bonus'),
	(77, 1, 230, 9031, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Anub\'shiah Lucky Coin bonus'),
	(78, 1, 230, 9032, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Hedrum the Creeper bonus'),
	(79, 1, 230, 9032, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Hedrum the Creeper bonus'),
	(80, 1, 230, 9032, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Hedrum the Creeper Lucky Coin bonus'),
	(81, 1, 230, 9032, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Hedrum the Creeper Lucky Coin bonus'),
	(82, 1, 230, 16059, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Theldren bonus'),
	(83, 1, 230, 16059, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Theldren bonus'),
	(84, 1, 230, 16059, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Theldren Lucky Coin bonus'),
	(85, 1, 230, 16059, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Theldren Lucky Coin bonus'),
	(86, 1, 230, 9034, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Hate\'rel bonus'),
	(87, 1, 230, 9034, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Hate\'rel bonus'),
	(88, 1, 230, 9034, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Hate\'rel Lucky Coin bonus'),
	(89, 1, 230, 9034, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Hate\'rel Lucky Coin bonus'),
	(90, 1, 230, 9035, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Anger\'rel bonus'),
	(91, 1, 230, 9035, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Anger\'rel bonus'),
	(92, 1, 230, 9035, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Anger\'rel Lucky Coin bonus'),
	(93, 1, 230, 9035, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Anger\'rel Lucky Coin bonus'),
	(94, 1, 230, 9036, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Vile\'rel bonus'),
	(95, 1, 230, 9036, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Vile\'rel bonus'),
	(96, 1, 230, 9036, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Vile\'rel Lucky Coin bonus'),
	(97, 1, 230, 9036, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Vile\'rel Lucky Coin bonus'),
	(98, 1, 230, 9037, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Gloom\'rel bonus'),
	(99, 1, 230, 9037, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Gloom\'rel bonus'),
	(100, 1, 230, 9037, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Gloom\'rel Lucky Coin bonus'),
	(101, 1, 230, 9037, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Gloom\'rel Lucky Coin bonus'),
	(102, 1, 230, 9038, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Seeth\'rel bonus'),
	(103, 1, 230, 9038, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Seeth\'rel bonus'),
	(104, 1, 230, 9038, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Seeth\'rel Lucky Coin bonus'),
	(105, 1, 230, 9038, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Seeth\'rel Lucky Coin bonus'),
	(106, 1, 230, 9039, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Doom\'rel bonus'),
	(107, 1, 230, 9039, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Doom\'rel bonus'),
	(108, 1, 230, 9039, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Doom\'rel Lucky Coin bonus'),
	(109, 1, 230, 9039, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Doom\'rel Lucky Coin bonus'),
	(110, 1, 230, 9040, 70, 29434, 1, 2, 100, 'Level 70 Timewalking Dope\'rel bonus'),
	(111, 1, 230, 9040, 80, 40752, 1, 2, 100, 'Level 80 Timewalking Dope\'rel bonus'),
	(112, 1, 230, 9040, 70, 643641, 1, 1, 15, 'Level 70 Timewalking Dope\'rel Lucky Coin bonus'),
	(113, 1, 230, 9040, 80, 643641, 1, 1, 15, 'Level 80 Timewalking Dope\'rel Lucky Coin bonus');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
