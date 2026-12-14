# Gravehook airborne casting and Earthquake boulder correction

Gravehook's shared caster check rejected both UNIT_STATE_JUMPING and MOVEMENTFLAG_FALLING.
Both the initial throw (979613) and impact-triggered chain pull (979615) now explicitly allow
those states. Class, taxi, mount and vehicle restrictions remain. Native charge preflight still
checks roots, range, line of sight and path validity on both casts. Its 8-35-yard initial range,
30-second cooldown, low arc, approach-side landing and immunity-sensitive one-second stun remain.
Gorefiend's Grasp keeps its existing caster restrictions. Shared movement code is unchanged;
the spline starts from the actual airborne position and follows the freshly validated path.

The previous Earthquake change correctly replaced the hand particles, but missed two extra
SpellVisualKitModelAttach children of precast kit 950014. Rows 950000 and 950001 attach the ported
Lava Burst precast base and static boulder at offsets (2, 0, 2), with effect scales 1 and 2.
Removing those two attachments removes the oversized object between the hands. The smaller
Nature preparation and Rockbiter release hand effects from the prior revision are retained.

The live database rank chain confirms all five player ranks (883258-883262) use visual 983258.
Both legacy Earthquake variants (883256/883257) also use precast kit 950014. The three visuals
and seven spells are the kit's only users. NPC encounter Earthquakes are unaffected.
Every other attachment record and the original string block remain byte-exact. Spell, visual,
kit and effect tables, sound, textures, alpha and the ground model are unchanged. No SQL migration
or live database edit is needed. WarcraftXL and Wow.exe are unchanged.

The regression fixture runs the actual production callbacks and fails on the original airborne
check. It covers both throw and pull while jumping/falling, a jump after throwing, path retention,
the low arc, stun dispatch, mount/taxi/vehicle/class/LoS rejection and unchanged Grasp behavior.
The existing control fixture also checks protected targets and friendly/self/hostile Grasp anchors.
Build receipts capture every compiled input, including ignored custom scripts. Deployment checks
verify each candidate, every unrelated compressed MPQ block, all source/data/binary copies and
the restarted server. These checks do not establish in-game movement or rendering acceptance.

Fresh-client checks: Gravehook during ascent/descent and after jumping during the weapon flight;
blocked LoS, rooted caster and invalid paths; the 8-yard minimum and 35-yard maximum; Earthquake
ranks 1-5 through the full cast and ground duration. The boulder should be absent during casting,
the modest hand particles visible and the existing ground effect unchanged.

Files: `src/server/scripts/Custom/dk_control.cpp` and `apps/gravehook-airborne/`.
Payload: `DBFilesClient\SpellVisualKitModelAttach.dbc` in each maintained Patch-I, the corresponding
three server DBC folders, rebuilt worldserver and updated source mirrors. Evidence is retained in
`G:\WoW Stuff\Tools-master\DK_Gravehook_Earthquake_20261009` and the matching folder below
`G:\Codex_Workspace\DeploymentArtifacts`. No full MPQ backups are created.

Visual audit lesson: inspect both direct kit effects and every SpellVisualKitModelAttach child;
changing LeftHandEffect/RightHandEffect alone does not remove separately attached casting models.
