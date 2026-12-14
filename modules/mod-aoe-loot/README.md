# AOE loot for From the Ashes / NPCBots

Adapted from [azerothcore/mod-aoe-loot](https://github.com/azerothcore/mod-aoe-loot), pinned at
`57279b660a278e9b3a1afa425e7c7a5edc72b7bb`.

Enable with `configs/modules/mod_aoe_loot.conf`. The distributed configuration enables collection within
55 yards of the player, with at most 10 additional corpses per opening. Use `.aoeloot off` / `.aoeloot on`
to change the preference for the current login session. No client addon, MPQ, or database migration is required.
Without an installed configuration the module defaults to disabled.

## Local behavior

- The core validates the clicked corpse and its loot permissions before collection begins. Nearby corpses
  must share its recipient/group, phase, permitted loot type and line of sight. Pets and NPCBots are excluded.
- Ordinary items append to the clicked corpse's native loot window. Existing rows are never sorted,
  compacted or stacked, preserving conditional/personal row indices and active group roll references.
- Round-robin ownership, master-loot reservations, rolls, won-roll items, currencies, conditional items
  and personal items stay on their original corpses. NPCBot group membership does not disable the feature.
  Rolls for eligible nearby corpses start through the native group functions, once per corpse.
- Personal quest rows needed by the looter use native `StoreLootItem` on the actual corpse. This preserves
  other players' FFA quest drops, loot achievements, item hooks, random properties and Dungeoneer proof.
  Regular items that are quest objectives for any online group member stay on their original corpse.
- A main corpse with quest rows governed by group loot does not receive additional regular rows: adding
  rows would change the quest-roll slot numbers. Its money can still be collected.
- Each source passes the container restriction/map-gold preparation hook. Money stays in a native loot
  pile; the existing core pays it, including configured NPCBot shares. Aggregates cannot overflow the
  signed money API. Differently processed piles are retained rather than being multiplied twice.
- The native 18-row limit reserves quest rows. Overflow items remain on their original corpses.
  Full bags retain quest loot on its corpse; overflow mail is omitted to preserve native carry limits,
  custom economic challenges, achievements and item hooks.
- Corpse cleanup uses `AllLootRemovedFromCorpse`, retaining skinning and the configured decay behavior.
  The module does not adjust the server's corpse-decay rate or globally redraw WXL loot beams.

## Verification

The test executable includes both production module implementations. Its fixtures exercise loot ownership,
NPCBot-containing groups, roll protection, quest provenance, overflow, money processing, and grey-item
inventory/award behavior. Configure this directory's `tests` as a separate CMake project and run CTest.
The real server build additionally verifies the actual core APIs.

In-game checks after deployment:

1. Kill several nearby creatures with NPCBots. Open one corpse and auto-loot. Ordinary items and money
   should collect; the configured bot money share must remain the same as normal core looting.
2. Repeat with a second human in the party using group loot, round robin and master loot. Reserved and
   rolled items must remain available to the appropriate person on their source corpse.
3. Use a quest both players need. Each must keep their personal drop entitlement. Repeat with full bags.
4. Test more than 18 rows and a skinnable creature. Overflow remains lootable and emptied corpses skin normally.
5. Test `.aoeloot off`, then `.aoeloot on`; verify loot-beam hints follow the remaining loot.

Automated fixtures and startup verification do not replace these gameplay checks.
