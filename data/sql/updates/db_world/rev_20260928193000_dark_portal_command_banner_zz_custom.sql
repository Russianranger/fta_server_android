-- Drazkul's temporary command banner. The instance summons it; no permanent spawn is needed.
-- Native Fel Horde Banner display 6816 has an upright, clickable model in the Wrath client.
DELETE FROM `gameobject_template` WHERE `entry` = 68003;
INSERT INTO `gameobject_template`
(`entry`, `type`, `displayId`, `name`, `IconName`, `castBarCaption`, `unk1`, `size`, `AIName`, `ScriptName`) VALUES
(68003, 10, 6816, 'Fel Command Banner', 'Interact', 'Tear down the banner', '', 2.0, '', 'go_dark_portal_command_banner');
