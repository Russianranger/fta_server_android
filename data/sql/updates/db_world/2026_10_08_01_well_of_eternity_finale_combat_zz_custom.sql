-- Well of Eternity: dress Malfurion through the installed native Night Elf player pipeline.
-- Equipment values below are ItemDisplayInfo IDs, as required by mod-dress-npc.
START TRANSACTION;

DELETE FROM `creature_template_model` WHERE `CreatureID` = 939008;
INSERT INTO `creature_template_model`
(`CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`, `Probability`, `VerifiedBuild`) VALUES
(939008, 0, 55, 1, 1, 12340);

DELETE FROM `mod_dress_npc_outfit` WHERE `entry` = 939008;
INSERT INTO `mod_dress_npc_outfit`
(`entry`, `race`, `gender`, `skin`, `face`, `hair`, `haircolor`, `facialhair`,
 `head`, `shoulders`, `body`, `chest`, `waist`, `legs`, `feet`, `wrists`, `hands`, `back`, `tabard`) VALUES
(939008, 4, 0, 2, 1, 2, 1, 2, 32790, 30546, 0, 30536, 30541, 30540, 30542, 30548, 33066, 0, 0);

-- Finale Illidan needs ordinary melee damage. Preserve his existing finite health pool.
UPDATE `creature_template` SET `DamageModifier` = 3 WHERE `entry` = 939006;

COMMIT;
