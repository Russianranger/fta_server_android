-- Database spawns with RegenHealth=0 load creature.curhealth verbatim, including zero.
-- Let both garrisons initialize at their scaled maximum health/mana. Their existing
-- npc_dark_portal_siege_garrison constructor and Reset disable regeneration after loading.
-- Saved casualties, injuries during a fight, medical supplies and ambient wounded NPCs are unchanged.
UPDATE `creature_template` SET `RegenHealth` = 1
WHERE `entry` IN (68010,68011,68012,68013,68014,68015,68016,68017,
                 68110,68111,68112,68113,68114,68115,68116,68117)
AND `ScriptName` = 'npc_dark_portal_siege_garrison';
