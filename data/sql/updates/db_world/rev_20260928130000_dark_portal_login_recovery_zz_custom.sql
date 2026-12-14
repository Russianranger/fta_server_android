-- Battle for the Dark Portal: keep login recovery near the Dark Portal, not the player's hearth bind.
-- Server-only recovery metadata; no client AreaTrigger rows, so normal entry remains Vaelira's gossip.
-- GetMapEntranceTrigger uses the inbound record when a saved instance has expired.
-- GetGoBackTrigger uses the outbound record when the player cannot rejoin the instance.
DELETE FROM `areatrigger_teleport` WHERE `ID` IN (61000, 61001);
DELETE FROM `areatrigger` WHERE `entry` IN (61000, 61001);
INSERT INTO `areatrigger` (`entry`, `map`, `x`, `y`, `z`, `radius`, `length`, `width`, `height`, `orientation`) VALUES
(61000, 530, -264.77, 964.45, 84.36, 0, 0, 0, 0, 1.57),
(61001, 901, -249.0, 1021.0, 54.32, 0, 0, 0, 0, 1.57);
INSERT INTO `areatrigger_teleport`
(`ID`, `Name`, `target_map`, `target_position_x`, `target_position_y`, `target_position_z`, `target_orientation`) VALUES
(61000, 'Battle for the Dark Portal - saved instance entrance recovery', 901, -249.0, 1021.0, 54.32, 1.57),
(61001, 'Battle for the Dark Portal - Hellfire Dark Portal graveyard exit', 530, -249.765, 1023.32, 54.3254, 1.57);

-- Existing neutral graveyard 1041 is directly below Vaelira, available to both factions without Sunwell progression.
DELETE FROM `graveyard_zone` WHERE `ID` = 1041 AND `GhostZone` = 5100;
INSERT INTO `graveyard_zone` (`ID`, `GhostZone`, `Faction`, `Comment`) VALUES
(1041, 5100, 0, 'Battle for the Dark Portal - Hellfire Peninsula, Dark Portal graveyard');
