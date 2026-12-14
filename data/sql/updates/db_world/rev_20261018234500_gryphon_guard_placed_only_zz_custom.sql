-- Let the placed Gryphon Rider Guard chase while retaining its existing 120-second respawn.
UPDATE `creature_template_movement` SET `Rooted` = 0 WHERE `CreatureId` = 15241;

-- Disable only the four Alliance sensors that summon Gryphon Rider Guard replacements.
-- Keep their invisible placements and leave other factions' air-force defenses unchanged.
UPDATE `creature_template` SET `AIName` = 'NullCreatureAI', `ScriptName` = ''
WHERE `entry` IN (2614, 21996, 21999, 22003) AND `ScriptName` = 'npc_air_force_bots';
