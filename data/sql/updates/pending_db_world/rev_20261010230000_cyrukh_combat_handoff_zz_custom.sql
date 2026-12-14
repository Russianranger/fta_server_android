-- Quest 10588: recover stalled movement only after Oronok's ready gossip starts the event.
-- Phase 1 = moving; phase 2 = combat handoff completed. Normal arrival cancels recovery.
-- Preserve the introduction, abilities, quest credit, ending and existing immunity flags.
START TRANSACTION;

DELETE FROM `smart_scripts` WHERE `entryorguid` = 21181 AND `source_type` = 0;
INSERT INTO `smart_scripts` (`entryorguid`, `source_type`, `id`, `link`, `event_type`, `event_phase_mask`, `event_chance`, `event_flags`, `event_param1`, `event_param2`, `event_param3`, `event_param4`, `event_param5`, `event_param6`, `action_type`, `action_param1`, `action_param2`, `action_param3`, `action_param4`, `action_param5`, `action_param6`, `target_type`, `target_param1`, `target_param2`, `target_param3`, `target_param4`, `target_x`, `target_y`, `target_z`, `target_o`, `comment`) VALUES
(21181, 0, 0, 0, 9, 0, 100, 512, 0, 0, 10000, 15000, 0, 20, 11, 18945, 2, 0, 0, 0, 0, 7, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Cyrukh the Firelord <The Dirge of Karabor> - On Range - Cast Knock-Away'),
(21181, 0, 1, 0, 0, 0, 100, 512, 3000, 5000, 5000, 11000, 0, 0, 11, 39429, 2, 0, 0, 0, 0, 5, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Cyrukh the Firelord <The Dirge of Karabor> - IC - Cast Fel Flamestrike'),
(21181, 0, 2, 0, 106, 0, 100, 512, 8000, 13000, 8000, 13000, 0, 20, 11, 39425, 2, 0, 0, 0, 0, 5, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Cyrukh the Firelord <The Dirge of Karabor> - On Range - Cast Trample'),
(21181, 0, 3, 0, 11, 0, 100, 512, 0, 0, 0, 0, 0, 0, 18, 768, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Cyrukh the Firelord <The Dirge of Karabor> - On Spawn - Set Unit Flags'),
(21181, 0, 4, 13, 38, 0, 100, 512, 1, 1, 0, 0, 0, 0, 53, 1, 21181, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Cyrukh the Firelord <The Dirge of Karabor> - On Data Set 1 1 - Start WP'),
(21181, 0, 5, 6, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 101, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Quest 10588 - 21181 - Combat handoff - Set home position'),
(21181, 0, 6, 7, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 19, 768, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Cyrukh the Firelord <The Dirge of Karabor> - On Reached WP1 - Set Unit Flags'),
(21181, 0, 7, 8, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 8, 2, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Cyrukh the Firelord <The Dirge of Karabor> - On Reached WP1 - Set Aggresive'),
(21181, 0, 8, 9, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 49, 0, 0, 0, 0, 0, 0, 19, 21685, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Cyrukh the Firelord <The Dirge of Karabor> - On Reached WP1 - Start Attack'),
(21181, 0, 9, 10, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 45, 2, 2, 0, 0, 0, 0, 19, 21686, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Cyrukh the Firelord <The Dirge of Karabor> - On Reached WP1 - Start Attack'),
(21181, 0, 10, 0, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 45, 2, 2, 0, 0, 0, 0, 19, 21687, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Cyrukh the Firelord <The Dirge of Karabor> - On Reached WP1 - Start Attack'),
(21181, 0, 11, 0, 1, 0, 100, 0, 0, 0, 15000, 30000, 0, 0, 1, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Cyrukh the Firelord <The Dirge of Karabor> - IC - Say'),
(21181, 0, 12, 0, 6, 0, 100, 512, 0, 0, 0, 0, 0, 0, 45, 1, 1, 0, 0, 0, 0, 19, 21024, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Cyrukh the Firelord <The Dirge of Karabor> - On Death - Set Data'),
(21181, 0, 13, 0, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 22, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 'Quest 10588 - 21181 - Escort started - Arm movement recovery'),
(21181, 0, 14, 5, 40, 1, 100, 512, 1, 21181, 0, 0, 0, 0, 22, 2, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 'Quest 10588 - 21181 - Destination reached - Disarm recovery and start combat'),
(21181, 0, 15, 16, 1, 1, 100, 512, 12000, 12000, 12000, 12000, 0, 0, 22, 2, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 'Quest 10588 - 21181 - Movement timeout - Disarm recovery'),
(21181, 0, 16, 5, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 55, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 'Quest 10588 - 21181 - Movement timeout - Stop escort and finish combat handoff');

DELETE FROM `smart_scripts` WHERE `entryorguid` = 21685 AND `source_type` = 0;
INSERT INTO `smart_scripts` (`entryorguid`, `source_type`, `id`, `link`, `event_type`, `event_phase_mask`, `event_chance`, `event_flags`, `event_param1`, `event_param2`, `event_param3`, `event_param4`, `event_param5`, `event_param6`, `action_type`, `action_param1`, `action_param2`, `action_param3`, `action_param4`, `action_param5`, `action_param6`, `target_type`, `target_param1`, `target_param2`, `target_param3`, `target_param4`, `target_x`, `target_y`, `target_z`, `target_o`, `comment`) VALUES
(21685, 0, 0, 0, 38, 0, 100, 512, 1, 1, 0, 0, 0, 0, 81, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - On Data Set 1 1 - Set NPC Flags Gossip'),
(21685, 0, 1, 2, 62, 0, 100, 512, 8350, 0, 0, 0, 0, 0, 64, 1, 0, 0, 0, 0, 0, 7, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - On Gossip Select - Store Targetlist'),
(21685, 0, 2, 3, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 81, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - On Gossip Select - Set NPC Flags None'),
(21685, 0, 3, 4, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 45, 1, 1, 0, 0, 0, 0, 19, 21686, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - On Gossip Select - Set Data'),
(21685, 0, 4, 5, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 45, 1, 1, 0, 0, 0, 0, 19, 21687, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - On Gossip Select - Set Data'),
(21685, 0, 5, 19, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 53, 1, 21685, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - On Gossip Select - Start WP'),
(21685, 0, 6, 7, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 101, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Quest 10588 - 21685 - Combat handoff - Set home position'),
(21685, 0, 7, 8, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 19, 768, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - On Reached WP12 - Set Unit Flags'),
(21685, 0, 8, 9, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 2, 495, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - On Reached WP12 - Set Faction'),
(21685, 0, 9, 10, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 8, 2, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - On Reached WP12 - Set Aggresive'),
(21685, 0, 10, 0, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 45, 1, 1, 0, 0, 0, 0, 19, 21181, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - On Reached WP12 - Set Data on Cyrukh the Firelord <The Dirge of Karabor>'),
(21685, 0, 11, 0, 0, 0, 100, 0, 0, 0, 8000, 11000, 0, 0, 11, 16006, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - IC - Cast Chain Lightning'),
(21685, 0, 12, 0, 0, 0, 100, 0, 0, 0, 6000, 8000, 0, 0, 11, 12548, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - IC - Cast Frost Shock'),
(21685, 0, 13, 0, 2, 0, 100, 0, 0, 40, 5000, 8000, 0, 0, 11, 12491, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - On Less than 40% HP - Cast Healing Wave'),
(21685, 0, 14, 0, 38, 0, 100, 0, 5, 5, 0, 0, 0, 0, 11, 12491, 0, 0, 0, 0, 0, 19, 21687, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - On Data Set - Cast Healing Wave'),
(21685, 0, 15, 0, 38, 0, 100, 512, 6, 6, 0, 0, 0, 0, 71, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - On Data Set 6 6 - Unequip weapon'),
(21685, 0, 17, 0, 7, 0, 100, 512, 0, 0, 0, 0, 0, 0, 53, 1, 2168500, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - On Evade - Start WP (Path 2)'),
(21685, 0, 18, 0, 40, 0, 100, 512, 1, 2168500, 0, 0, 0, 0, 66, 0, 0, 0, 0, 0, 0, 19, 21024, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 'Oronok Torn-heart - On Reached WP1 (Path 2) - Set Orientation'),
(21685, 0, 19, 0, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 22, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 'Quest 10588 - 21685 - Escort started - Arm movement recovery'),
(21685, 0, 20, 6, 40, 1, 100, 512, 12, 21685, 0, 0, 0, 0, 22, 2, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 'Quest 10588 - 21685 - Destination reached - Disarm recovery and start combat'),
(21685, 0, 21, 22, 1, 1, 100, 512, 30000, 30000, 30000, 30000, 0, 0, 22, 2, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 'Quest 10588 - 21685 - Movement timeout - Disarm recovery'),
(21685, 0, 22, 6, 61, 0, 100, 512, 0, 0, 0, 0, 0, 0, 55, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 'Quest 10588 - 21685 - Movement timeout - Stop escort and finish combat handoff');

COMMIT;
