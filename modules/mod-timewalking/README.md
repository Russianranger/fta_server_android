# mod-timewalking

`mod-timewalking` is an AzerothCore module that makes old dungeons and raids usable as daily level-70 or level-80 Timewalking content. It scales the instance upward to the players' bracket, not the players downward.

The main goals are:

- daily deterministic random dungeon/raid selection from DB rows;
- lightweight client addon entry point that teleports the player or online group members;
- DB-extensible map pool and schedule;
- DB-extensible spell swaps and per-run aura variability;
- creature scaling based on AzerothCore `creature_base_stats` ratios;
- level-70 and level-80 reward rows;
- NPCBot safety: player-controlled creatures, player pets, bot pets, player/NPCBot-owned totems, triggers, detected NPCBot script entries, and configured NPCBot entry ranges are excluded from health/stat/damage modification.

## Install

1. Place this folder at:

```bash
azerothcore/modules/mod-timewalking
```

2. Copy the config:

```bash
cp modules/mod-timewalking/conf/TimeWalking.conf.dist etc/modules/TimeWalking.conf
```

3. Apply the SQL in `data/sql/db-world/base/mod_timewalking_world.sql` to `acore_world`, or let your usual AzerothCore module SQL workflow pick it up.

4. Re-run CMake and rebuild worldserver.

5. Copy the client addon to your WotLK client:

```bash
cp -r modules/mod-timewalking/client/Timewalking "Interface/AddOns/Timewalking"
```

The addon uses the `DinkleTW` addon-message prefix. Open it in game with `/tw` or `/timewalking`.
Starting a run is a two-step flow: the addon asks the server to prepare today's destination, shows a confirmation popup, then sends the confirmed map ID back before teleporting.
No gossip NPC or creature spawn is required.

When a player releases after dying inside an activated Timewalking instance, the module resurrects them at the same entrance coordinates used by `mod_timewalking_map`. The normal graveyard teleport is blocked only for that handled release, so ordinary non-Timewalking deaths and other respawn modules keep their normal behavior.

## DB tables

`mod_timewalking_map` is the destination pool. Add a row per dungeon/raid. The key level-spread fields are `source_min_level` and `source_max_level`: set them to the original creature range you want used for normalizing non-boss enemies in that map. If either source column is `0`, the module derives the missing value from loaded spawn data when the timewalking instance activates; explicit data overrides the derived range.

`instance_mode` is the DB-facing mode indicator and the mode the module applies to the group before teleporting. Use `normal` or `heroic` for dungeons. Use `10m`, `25m`, `10h`, or `25h` for raids. Fixed legacy labels like `20m` and `40m` are allowed for display and use the normal raid spawn mode. For Individual Progression's legacy Naxx40 and Onyxia40 paths, use `10h`; that module keys those legacy versions off `RAID_DIFFICULTY_10MAN_HEROIC`.

`min_group_members` and `max_group_members` only gate whether the daily run can start. They do not change creature health, damage, rewards, or level math. The count includes online player group members and active NPCBots linked to the group. The addon shows the failure reason before start and the server rejects the start request if the active count is outside the selected map's range. The teleport target list is still the online player members; NPCBots follow through their normal bot/group behavior.

Non-raid dungeons also reject raid groups before teleport. This keeps a raid group from trying to enter a 5-player instance even if its active count would otherwise fit the DB range.

The start flow also rejects a run when any online player member is already on the selected target map. This prevents repeated start requests from forcibly moving or disrupting a group that is already inside that destination.

`scale_health`, `scale_mana`, `scale_armor`, `scale_damage`, `scale_boss_health`, `scale_boss_damage`, and `scale_boss_armor` are per-map tuning values. They combine with the matching config values additively over the `1.0` baseline: `effectiveScale = mapScale + configScale - 1`. For example, Shadowfang Keep with `scale_health = 1.50` and `TimeWalking.Scale.Health = 1.25` gets `1.75x` health after level conversion.

`mod_timewalking_schedule` limits a given weekday to a subset of maps. Weekdays use C/POSIX numbering: Sunday is `0`, Saturday is `6`. If there are no enabled schedule rows for today, the module falls back to all enabled maps.

`mod_timewalking_boss_reward` adds direct personal bonus rewards when a Timewalking boss dies. Use `map_id = 0` for all maps and `creature_entry = 0` for all dungeon/raid bosses. Use specific values to target a map or boss. Rewards are selected by the real player level, so level 70 and level 80 can receive different loot. Boss detection uses AzerothCore's normal dungeon boss flag, treats non-raid RareElite creatures as 5-man bosses, treats raid WorldBoss-rank/type creatures as raid bosses, and then checks explicit reward creature entries.

`mod_timewalking_spell_swap` swaps NPC spell IDs inside activated Timewalking instances only. It is shaped like `spelldifficulty_dbc`: one source spell can map to dungeon normal, dungeon heroic, 10-player raid, 25-player raid, 10-player heroic raid, or 25-player heroic raid replacements. Use `map_id = 0` for a global Timewalking rule or a specific map ID to override only that destination. A replacement value of `0` keeps the source spell. The source may be the spell currently cast after AzerothCore's normal spell-difficulty conversion, or the base spell from the same `spelldifficulty_dbc` row.

`mod_timewalking_aura_pool` rolls one player/NPCBot debuff aura and one NPC buff aura for each activated Timewalking instance. Use `target_type = 0` for player and NPCBot debuffs, `target_type = 1` for NPC buffs. Rows with the same `map_id` and `target_type` should total `100` chance; map-specific rows override the `map_id = 0` default pool for that target type. `spell_id = 0` is allowed as a no-aura outcome.

## Scaling model

The module keeps old dungeon texture instead of turning every creature into the same dull brick.
When a Timewalking run is activated, the map instance is marked so `MapCreatureRates` does not apply its HP, melee damage, spell damage, or DoT damage scaling there. Normal non-Timewalking copies of the same map can still use `MapCreatureRates`.

For a non-boss creature originally at level `L0`, with target bracket `T`, source low level `Smin`, and source high level `Smax`:

```text
floorLevel = T - TimeWalking.Level.DynamicFloor
ceilingLevel = T + TimeWalking.Level.DynamicCeiling
selectedLevel = floorLevel + round((L0 - Smin) * (ceilingLevel - floorLevel) / max(1, Smax - Smin))
```

That value is clamped to the floor/ceiling range. With target `70`, `DynamicFloor = 0`, and `DynamicCeiling = 2`, the source range spreads into levels `70`, `71`, and `72` instead of every lower creature clamping to `70`. Bosses are raised to at least `T + TimeWalking.Level.BossOffset`, hard-capped to 73 for level-70 runs and 83 for level-80 runs.

Stats use AzerothCore base stat generation instead of arbitrary exponent curves. Level-70 runs use
the TBC creature stat columns for expansion-specific health and damage. Level-80 runs use the WotLK
columns. Armor is selected by the scaled creature level and class because AzerothCore stores one
`basearmor` value per level/class rather than one armor column per expansion.

```text
healthNew = GenerateHealth(selectedLevel, creatureClass/template, targetExpansion)
            * (scale_health + TimeWalking.Scale.Health - 1)
            * bossHealthLayerIfBoss

manaNew = GenerateMana(selectedLevel, creatureClass/template)
          * (scale_mana + TimeWalking.Scale.Mana - 1)

armorNew = GenerateArmor(selectedLevel, creatureClass/template)
           * (scale_armor + TimeWalking.Scale.Armor - 1)
           * bossArmorLayerIfBoss

damageMultiplier = GenerateBaseDamage(selectedLevel, creatureClass, targetExpansion)
                   / GenerateBaseDamage(originalLevel, creatureClass, originalTemplateExpansion)
                   * (scale_damage + TimeWalking.Scale.Damage - 1)
                   * bossDamageLayerIfBoss
```

Boss layers use the same formula with the boss DB/config fields, then multiply on top of the general layer. For example, `bossHealthLayer = scale_boss_health + TimeWalking.Scale.Boss.Health - 1`.

Outgoing enemy melee, spell, periodic damage, and non-leech healing are multiplied through `UnitScript` hooks. Player damage is not reduced. NPCBots, player pets, bot pets, player/NPCBot-owned totems, and other player-controlled units are not stat-scaled. Owned NPCBot bodies still count as player-side targets for enemy outgoing damage, while bot pets, totems, free bots, and other non-player targets are left alone.

All scaling, damage/heal hooks, spell swaps, rewards, and aura pools require an activated Timewalking instance. Ordinary entry into the same base dungeon map does not activate Timewalking runtime state.

## Notes

The SQL includes sample maps and coordinates. Verify every teleport location on your server. Private servers are little kingdoms with their own roads, and sometimes the road ends six yards under the floor.

The default reward mode gives items directly to eligible players on boss death. That is more reliable than mutating corpse loot because AzerothCore forks differ in `Loot` internals. The DB schema is intentionally shaped like boss-loot rules, so replacing the direct reward function with a `LootScript::OnAfterLootTemplateProcess` implementation later is straightforward if you want corpse-visible bonus items.
