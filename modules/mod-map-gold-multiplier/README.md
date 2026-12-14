# mod-map-gold-multiplier

A small AzerothCore module that modifies loot gold by map ID using config values.

It updates `loot->gold` before the loot window is sent, with `OnPlayerBeforeLootMoney(Player*, Loot*)` kept as a payout fallback. This makes the multiplied coin amount visible in the client and avoids `OnPlayerMoneyChanged`, which would also catch quest rewards, vendors, mail, auctions, GM commands, and other non-loot money changes.

## Install

1. Copy `mod-map-gold-multiplier` into your AzerothCore `modules/` folder.
2. Re-run CMake and rebuild worldserver.
3. Copy `conf/map_gold_multiplier.conf.dist` to your server config folder as `map_gold_multiplier.conf`.
4. Edit the config and enable the module.
5. Restart worldserver, or use your normal config reload path if your fork supports module config reload.

## Config example

```ini
[worldserver]

MapGoldMultiplier.Enable = 1
MapGoldMultiplier.Default = 1.0
MapGoldMultiplier.Rules = "0:1.0,1:1.0,530:1.5,571:1.25,532:3.0,565:2.5,544:2.5"
MapGoldMultiplier.Debug = 0
```

`MapGoldMultiplier.Rules` supports commas or semicolons, and either `mapId:multiplier` or `mapId=multiplier`.

Examples:

```ini
MapGoldMultiplier.Rules = "532:3.0,565:2.5,544:2.5"
MapGoldMultiplier.Rules = "532=3.0;565=2.5;544=2.5"
```

## Notes

AzerothCore's normal `Rate.Drop.Money` is already applied when loot gold is generated. This module multiplies whatever gold amount is present in the loot object afterward, so it stacks with the normal core rate. Each `Loot` object is marked after processing so reopening a corpse or chest does not multiply the same money twice.

Setting a multiplier to `0.0` removes loot gold for that map.
