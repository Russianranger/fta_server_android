-- Brewfest revelers celebrate in both factions' cities; faction 775 is Horde-friendly.
-- Friendly faction 35 keeps the emote and sampler SmartAI interactions intact.
UPDATE `creature_template` SET `faction` = 35 WHERE `entry` = 24484;
