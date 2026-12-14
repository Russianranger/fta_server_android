# mod-item-drop-multiplier

Config-driven AzerothCore module that grants bonus quantities for specific looted items.

Example:

```ini
ItemDropMultiplier.Rules = "32569:2"
```

That makes Apexis Shard (`32569`) effectively 2x: if one shard drops, the player receives one extra shard.

## Install

1. Put this folder in `azerothcore-wotlk/modules/mod-item-drop-multiplier`.
2. Copy `conf/item_drop_multiplier.conf.dist` into your server config/modules area as `item_drop_multiplier.conf`, or merge the options into `worldserver.conf` depending on your setup.
3. Re-run CMake and rebuild worldserver.
4. Start worldserver.

## Config format

Use semicolon or comma separated rules:

```ini
ItemDropMultiplier.Rules = "32569:2; 32572:1.5; 29434:3"
```

Supported separators are `:` and `=`.

A multiplier of `2` means total 2x quantity. A multiplier of `1.5` uses a fractional roll for the extra amount.

## Bonus message

Players are always notified when extra items are actually awarded.

Example message:

```txt
Bonus item: You received +1x [Apexis Shard] from the server drop bonus.
```

## Notes

This module does not mutate `creature_loot_template` or alter actual loot-roll chance rows. It listens for looted items and grants the configured extra quantity afterward. That keeps it safe, reversible, and compatible with existing loot tables.
