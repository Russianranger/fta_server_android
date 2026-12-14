# Bound in a Flash

Defeat Baron Geddon and Garr within **12 seconds of each other**, in either order, in Molten Core.
Awards 10 achievement points and the permanent selectable title **the Thunderbound**.

Achievement ID: `60000`. Title ID: `178`. Title bit: `143` (within the client's 192-bit limit).
The achievement uses explicit instance completion; it has no automatic kill criteria that could accumulate
across separate attempts or lockouts. Existing achievements, title records, and ordinary loot odds are unchanged.

## Reward behavior

- The successful pair of kills supplies at least one of each binding for the raid, through normal corpse loot.
- Any binding absent from the pair's natural drops is added to the **second boss's corpse** before loot rights
  and rolls are set up. A natural binding from the first corpse still counts after somebody loots it.
- This is one pair for the raid, not a pair mailed to every player. Repeat success in a fresh lockout still
  guarantees the bindings, even for players who already earned the achievement.
- Achievement credit goes to first-kill loot-group members who are within loot reward distance of both kills.
  Dead players use the core's existing loot reward distance behavior. GM mode cannot earn achievements.
- The window includes exactly 12,000 milliseconds. Instance unload/restart does not preserve a partial window;
  a previously saved kill cannot start a new attempt. The timer is local to each instance.

## Files and deployment

The release package is staged at `F:\Desktop\Dinklepack\Packages\Bound_in_a_Flash_20260921`.
It contains original DBC rollback copies, a hash manifest, two server DBCs, the client MPQ, and the SQL update.
All original DBC records and string offsets are preserved byte-for-byte; one row is appended to each file.

No live DBC, client archive, database, or running server has been changed. No server configuration or build
was run. Deploy these pieces together:

1. Build the changed worldserver, including the new Custom script. Regenerate the build project if necessary
   so that `bound_in_a_flash.cpp` is included. Use the normal server deployment procedure.
2. Stop worldserver and back up its current DBCs. Install `Server/DBFilesClient/Achievement.dbc` and
   `CharTitles.dbc` into `F:\Desktop\Dinklepack\Data\dbc` after confirming this is the configured data directory.
3. Apply `rev_1790001000_bound_in_a_flash_zz_custom.sql` to the world database, or let the normal pending-update
   workflow apply it at startup. This only adds achievement 60000's title reward; no character schema changes.
4. Fully close `Wow.exe` and `WarcraftXLHost.exe`. Copy `Client/patch-ZZC.mpq` into
   `G:\WoW Stuff\ChromieCraft_3.3.5a\Data`. Distribute the same patch to participating clients.
5. Restart worldserver and the client. Verify the achievement appears under Classic raids and the title is
   available after earning it. The title is unlocked without changing the player's currently selected title.

For rollback, stop the applications, remove the new client archive, restore the matching original server DBCs,
and revert the source commit/redeploy the prior server. Remove only the world `achievement_reward` row for
ID 60000 if fully retiring this feature. Existing earned character records require a separate retirement
decision; do not bulk-delete player data as part of an ordinary code rollback.

## Validation

Python package tests cover schema validation, preservation, determinism, ID collisions, and title bit limits.
The generated archive is round-trip checked and separately extracted with StormLib. Server/client DBC hashes
match. Repository lint results and remaining gameplay gates are included in the release validation report.

Required in-game checks after building and deploying:

1. Garr then Geddon, and Geddon then Garr, at less than 12 seconds: achievement, title, and both bindings.
2. Exactly 12 seconds succeeds; more than 12 seconds leaves normal drop odds and grants no achievement.
3. Test both natural bindings absent, either present, and both present. Loot the first natural binding before
   the second kill; the reward must not duplicate it.
4. Verify solo, NPCBot killing blows, group loot rolls, and master loot. Test a participant dead at completion
   and another player outside loot range. Confirm no credit for somebody arriving only after the first kill.
5. Wipe before either kill and retry. Kill one boss, reload the saved instance, then kill the other: no reward.
   Repeat success in a fresh lockout with an already-achieved character: both bindings still drop.
6. Run separate Molten Core instances concurrently. Confirm no timer/credit crosses instance boundaries.
7. Relog after earning the achievement and select the title to verify persistence.

Suggested commit name: `feat(Custom): add Bound in a Flash achievement and Thunderbound title`
