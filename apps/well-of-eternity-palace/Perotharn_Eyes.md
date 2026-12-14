# Peroth'arn hunting eyes — October 10, 2026

After Drain Essence ends, conceal the raid first. Two seconds later, summon all eight eyes at the
arena center in the same update. Give each a distinct outward sector, with its first destination
40–50 yards from the center. Later patrols remain random, with their maximum movement increased
from 32 to 50 yards. Preserve collision, path, height, arena-boundary and detection checks.

The concealment phase still lasts twenty seconds from concealment. Eyes retain their existing
three-second detection grace after appearing, then the normal player/pet/NPCBot discovery behavior.
Ending the hunt, resetting, evading or dying cancels any pending eye spawn. Failed summons reset
the encounter instead of leaving a partial group of eyes.

This changes only `boss_fta_perotharn.cpp`; no SQL, DBC, MPQ or other encounter mechanics are needed.
The companion `perotharn_eyes.py` verifies extracted production methods with the real EventMap,
stages scoped source merges, builds against committed source and publishes to the maintained
Dinklepack, repack and repack-update server folders. Evidence is stored externally at
`G:\WoW Stuff\Tools-master\Well_Of_Eternity_Eyes_20261010`.

Native tests cover the exact delay, a shared spawn point, eight separate outward sectors, wider
movement, invalid paths, retries, phase guards and partial summon failure. The live map's navigation
and rendered movement still require an encounter pull: verify concealment, the two-second gap,
outward fan, discovery, timeout and wipe/reset before considering gameplay accepted.
