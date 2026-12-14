-- Temporarily allow normal access through the lower Ironforge stairway gate.
-- Preserve its placement, size, ten-second close timer, and reusable key definition.
UPDATE `gameobject_template` SET `Data1` = 0 WHERE `entry` = 900950 AND `type` = 0;
UPDATE `gameobject_template_addon` SET `flags` = `flags` & ~2 WHERE `entry` = 900950;
