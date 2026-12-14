# C'Thun and NPCBots

C'Thun's normal mouth-tentacle swallow can select nearby DPS-enabled NPCBots, including bots fighting
outside tentacles that have not built threat on C'Thun himself. Heal-only bots and bots explicitly held
stationary or inactive are excluded from bot selection. Player selection remains random as before.
No new command or database update is required.

After the grab animation, selected bots arrive on the stomach floor with their primary pet. They fight
the nearest living Flesh Tentacle, then the remaining one. Stomach targeting and positioning operate
independently of the player's follow distance and combat-positioning setting. Explicit stay/fullstop
orders still apply. Bots do not select attack or spell targets on the other floor.

When the second Flesh Tentacle dies, tracked swallowed bots still in the stomach are immediately
returned near C'Thun, together with their primary pets. Digestive Acid is removed.
Dead bots are moved without being resurrected. Reset and boss death also return bots. Delayed swallow
and acid tasks are cancelled when vulnerability begins, on reset, and on death. Players retain their
normal stomach exit mechanic.

Stomach geometry is limited to the deep room (Z between -120 and -50). Shallow negative-Z approach
corridors are outside it. Cleanup uses the encounter's swallowed GUIDs, never nearby map occupants.

## Validation after building and deploying

Source inspection and lint checks cannot verify movement with the server's loaded maps/vmaps/mmaps.
Test the following in game:

1. Reach phase two with melee, ranged, and pet DPS bots. Confirm a bot fighting an outside tentacle can
   be chosen by the mouth tentacle, lands on the stomach floor, and takes stacking Digestive Acid.
2. Keep the owner upstairs with a short follow distance; also test combat positioning disabled. Confirm
   swallowed bots move into attack range, kill one Flesh Tentacle, and move to the second.
3. Swallow the owner separately. Confirm bots upstairs stay upstairs and bots below continue fighting.
4. Kill the second Flesh Tentacle with multiple bots inside. Confirm all return immediately, their acid
   clears, their pets return, and the bots resume combat in the main chamber.
5. Kill the second tentacle during another mouth grab or during the two-second acid delay. Confirm no
   delayed teleport sends anyone downstairs during vulnerability and no acid is applied upstairs.
6. Repeat another stomach cycle. Wipe/reset with bots inside, including a dead bot, then pull again.
   Confirm no stale targets or swallow callbacks remain; the dead bot must stay dead.
7. Kill C'Thun with a bot still downstairs. Confirm cleanup returns it. Check normal player entry/exit
   and ordinary NPCBot combat elsewhere in AQ40 for regressions.

8. Fight around (-8592.57, 1976.95, -1.21) before C'Thun. Confirm normal bot targeting/following and
   that a C'Thun reset does not move corridor bots.
