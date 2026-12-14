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

-- Dumping structure for table acore_world.module_string
DROP TABLE IF EXISTS `module_string`;
CREATE TABLE IF NOT EXISTS `module_string` (
  `module` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL COMMENT 'module dir name, eg mod-cfbg',
  `id` int unsigned NOT NULL,
  `string` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`module`,`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_world.module_string: ~80 rows (approximately)
DELETE FROM `module_string`;
INSERT INTO `module_string` (`module`, `id`, `string`) VALUES
	('mod-quest-loot-party', 1, 'This server is running the |cff4CFF00Quest Loot Party |rmodule.'),
	('mod-transmog', 1, 'Item successfully transmogrified.'),
	('mod-transmog', 2, 'Equipment slot is empty.'),
	('mod-transmog', 3, 'Invalid source item selected.'),
	('mod-transmog', 4, 'Source item does not exist.'),
	('mod-transmog', 5, 'Destination item does not exist.'),
	('mod-transmog', 6, 'Selected items are invalid.'),
	('mod-transmog', 7, 'You don\'t have enough money.'),
	('mod-transmog', 8, 'You don\'t have enough tokens.'),
	('mod-transmog', 9, 'All your transmogrifications were removed.'),
	('mod-transmog', 10, 'No transmogrification found.'),
	('mod-transmog', 11, 'Invalid name inserted.'),
	('mod-transmog', 12, 'Showing transmogrified items, relog to update the current area.'),
	('mod-transmog', 13, 'Hiding transmogrified items, relog to update the current area.'),
	('mod-transmog', 14, 'The selected item is not suitable for transmogrification.'),
	('mod-transmog', 15, 'The selected item cannot be used for transmogrification of the target player.'),
	('mod-transmog', 16, 'Performing transmog appearance sync...'),
	('mod-transmog', 17, 'Appearance sync complete.'),
	('mod-transmog', 18, 'The transmog NPC will now display available appearances as a vendor interface, allowing preview. \nDISCLAIMER: If you have too many appearances, some will not be displayed due to a client limitation. In that case, disable this option.'),
	('mod-transmog', 19, 'The transmog NPC will now display available appearances as gossip list.'),
	('mod-transmog', 20, 'How does transmogrification work?'),
	('mod-transmog', 21, 'Manage sets'),
	('mod-transmog', 22, 'Remove all transmogrifications'),
	('mod-transmog', 23, 'Remove transmogrifications from all equipped items?'),
	('mod-transmog', 24, 'Update menu'),
	('mod-transmog', 25, 'How do sets work?'),
	('mod-transmog', 26, 'Save set'),
	('mod-transmog', 27, 'Back...'),
	('mod-transmog', 28, 'Use this set'),
	('mod-transmog', 29, 'Using this set for transmogrify will bind transmogrified items to you and make them non-refundable and non-tradeable.\nDo you wish to continue?\n\n'),
	('mod-transmog', 30, 'Delete set'),
	('mod-transmog', 31, 'Are you sure you want to delete '),
	('mod-transmog', 32, 'Insert set name'),
	('mod-transmog', 33, 'Search...'),
	('mod-transmog', 34, 'Searching for: '),
	('mod-transmog', 35, 'Search for what item?'),
	('mod-transmog', 36, 'You are hiding the item in this slot.\nDo you wish to continue?\n\n'),
	('mod-transmog', 37, 'Hide Slot'),
	('mod-transmog', 38, 'Remove transmogrification from the slot?'),
	('mod-transmog', 39, 'Using this item for transmogrify will bind it to you and make it non-refundable and non-tradeable.\nDo you wish to continue?\n\n'),
	('mod-transmog', 40, 'Previous Page'),
	('mod-transmog', 41, 'Next Page'),
	('mod-transmog', 42, 'has been added to your appearance collection.'),
	('mod-transmog', 43, '|cFF4DB3FFSet bonuses won\'t appear in the item tooltip while transmogrified, but they are still fully active.\nTo stop seeing this notice, type |cFFFFFFFF.transmog disclaimer off|cFF4DB3FF.|r'),
	('mod-transmog', 44, 'Set bonus disclaimer enabled.'),
	('mod-transmog', 45, 'Set bonus disclaimer disabled.'),
	('mod-transmog', 46, '=== Transmog Diagnostic ==='),
	('mod-transmog', 47, 'Destination  : {}'),
	('mod-transmog', 48, 'Source       : {}'),
	('mod-transmog', 49, 'Player       : {}'),
	('mod-transmog', 50, 'Player \'{}\' not found'),
	('mod-transmog', 51, '--- Pair Checks ---'),
	('mod-transmog', 52, '--- Item: {} ---'),
	('mod-transmog', 53, '--- Collection ---'),
	('mod-transmog', 54, '=== RESULT: CAN transmog ==='),
	('mod-transmog', 55, '=== RESULT: CANNOT transmog ==='),
	('mod-transmog', 56, 'Same item ID â€” cannot transmog an item onto itself'),
	('mod-transmog', 57, 'Identical display ID â€” appearance already matches'),
	('mod-transmog', 58, 'Item class mismatch â€” both must be armor or both must be weapon'),
	('mod-transmog', 59, 'Destination inventory type is forbidden (bag/relic/ring/trinket/ammo/quiver)'),
	('mod-transmog', 60, 'Source inventory type is forbidden (bag/relic/ring/trinket/ammo/quiver)'),
	('mod-transmog', 61, 'Ranged weapon type mismatch â€” cannot mix ranged and melee'),
	('mod-transmog', 62, 'Subclass mismatch â€” not allowed'),
	('mod-transmog', 63, 'Inventory type mismatch â€” not allowed'),
	('mod-transmog', 64, 'Whitelisted â€” all requirement checks are bypassed'),
	('mod-transmog', 65, 'Item class must be armor or weapon'),
	('mod-transmog', 66, 'Blacklisted â€” cannot be used for transmogrification'),
	('mod-transmog', 67, 'Quality not allowed by server config'),
	('mod-transmog', 68, 'Fishing pole â€” not allowed (AllowFishingPoles disabled)'),
	('mod-transmog', 69, 'Required event/holiday is not active'),
	('mod-transmog', 70, 'All item stats are zero â€” cannot be used for transmogrification'),
	('mod-transmog', 71, 'Missing proficiency (skill: {}) â€” not allowed by config'),
	('mod-transmog', 72, 'Faction restriction not met'),
	('mod-transmog', 73, 'Class requirement not met'),
	('mod-transmog', 74, 'Race requirement not met'),
	('mod-transmog', 75, 'Required skill {} at rank {} â€” not met (have: {})'),
	('mod-transmog', 76, 'Level requirement not met (need: {}, have: {})'),
	('mod-transmog', 77, 'Required spell {} is not known'),
	('mod-transmog', 78, 'Collection system disabled'),
	('mod-transmog', 79, 'Appearance is NOT in player\'s collection'),
	('mod-transmog', 80, 'All checks passed');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
