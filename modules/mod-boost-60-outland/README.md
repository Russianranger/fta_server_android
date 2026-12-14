# mod-boost-60-outland

An AzerothCore module that adds a gossip NPC named **Outland Veteran**. The NPC boosts eligible characters to `Boost60Outland.TargetLevel` and builds starter gear from your local `world.item_template` table.

Despite the module name, the boost is not level-60-only. The target level, item-level range, required-level floor, and eligibility cap are all config driven.

## Features

- Spawns the NPC in Stormwind, Orgrimmar, and Shattrath.
- Boosts to a configurable target level, default 60.
- Supports an optional `Boost60Outland.MaxEligibleLevel` cap.
- Gives class-appropriate starter gear, with only druid and shaman choosing between spell power and agility/AP profiles.
- Selects gear dynamically from `item_template`; it does not hard-code a full gear list.
- Restricts all granted items to entries `1-56806`, the original WotLK 3.3.5a item-ID range.
  This includes dynamic gear, exact-item overrides, every fallback pass, and configured bags.
  The limit cannot be relaxed by configuration. Custom templates inside this range retain their local stats.
- Caches candidate `item_template` gear rows and exact-item overrides at world startup, then filters and scores from memory during preview/boost.
- Enforces the configured quality cap, item-level limits, required-level range, class/race masks,
  slot type, armor/weapon subclass, reputation requirement exclusion, optional item-set and socket
  exclusion, excluded-name prefixes, random-enchant rules, and `CanEquipItem`.
- Equips selected gear only. Failed gear candidates are skipped, not placed in bags.
- Gives configured starter bags, money, and optional basic proficiencies separately from gear. Bags are configured by item entry and count.
- Permanently removes equipped items in replaced gear slots after the player confirms the boost warning.
- When Individual Progression is enabled, level-60 boosts can optionally set the character to the beginning of Outland and level-70 boosts can optionally set the character to the beginning of Northrend.
- Maxes boosted non-profession skills, including defense and learned weapon skills, to the configured target level.
- Supports exact-item overrides, but validated overrides cannot bypass the same safety filters.
- Adds GM-only gossip previews for selected gear without boosting or creating items.
- Adds verbose debug logging for tuning gear pools.

## Important Settings

```ini
Boost60Outland.Enable = 1
Boost60Outland.TargetLevel = 60
Boost60Outland.MaxEligibleLevel = 0
Boost60Outland.OnePerCharacter = 1
Boost60Outland.RequireBelowTargetLevel = 1
Boost60Outland.MinRequiredLevel = 0
Boost60Outland.RequiredLevelRelaxBelowTarget = 15
Boost60Outland.RelaxRequiredLevelIfEmpty = 1
Boost60Outland.MinItemLevel = 80
Boost60Outland.MaxItemLevel = 105
Boost60Outland.RelaxItemLevelIfEmpty = 1
Boost60Outland.MaxItemQuality = 2
Boost60Outland.ExcludeSocketedItems = 0
Boost60Outland.AllowRandomEnchantedGreens = 0
Boost60Outland.FallbackToRandomEnchantedGreens = 1
Boost60Outland.ExcludeItemSets = 1
Boost60Outland.PreferItemSets = 0
Boost60Outland.ValidateOverrides = 1
Boost60Outland.Debug = 0
Boost60Outland.DebugTopCandidates = 5
Boost60Outland.LearnBasicProficiencies = 1
Boost60Outland.BagItem = 21841
Boost60Outland.BagCount = 4
Boost60Outland.StartingMoneyCopper = 100000
```

If `Boost60Outland.MinRequiredLevel = 0`, the effective required-level floor is calculated as:

```text
TargetLevel - RequiredLevelRelaxBelowTarget
```

The calculated floor is clamped to at least 1. `RequiredLevel` is always capped at `TargetLevel`, and `ItemLevel` is always capped by `MaxItemLevel`.

`Boost60Outland.MinItemLevel` is the preferred floor for dynamic selection. The selector searches
the configured item-level band before considering lower fallback levels. If
`Boost60Outland.RelaxItemLevelIfEmpty = 1`, it then checks exact item levels below `MinItemLevel`
until it finds a valid candidate or exhausts the pool. This never relaxes `MaxItemLevel`,
`TargetLevel`, quality, class/race, slot, armor/weapon, reputation, item-set, socket,
random-enchant, excluded-name, or `CanEquipItem` validation. Exact-item overrides still validate
against the configured `MinItemLevel` and `MaxItemLevel`.

`Boost60Outland.MaxItemQuality` is a hard cap. Within the configured item-level band, the selector
searches the highest permitted quality first, then falls back to lower qualities. Default `2` keeps
green-only starter gear. A value of `3` prefers blue then green; `4` prefers epic, then blue, then
green. `PreferItemSets = 1` remains a stronger explicit preference and can choose a lower-quality
valid set piece before non-set gear.

`Boost60Outland.ExcludeSocketedItems = 1` rejects equipment templates with one or more built-in gem
sockets. Newly created boost items do not contain inserted gems; this option excludes gear capable
of accepting them. The filter also applies to validated exact-item overrides.

`Boost60Outland.PreferItemSets = 1` searches valid set pieces first across the configured item-level
window when `Boost60Outland.ExcludeItemSets = 0`. Preferred set pieces must also have stats that fit
the selected class profile. The preference does not bypass any validation.

Dynamic selection rejects item names that begin with `TEST` or a number.

`Boost60Outland.BagItem` is the item_template entry for starter bags. `Boost60Outland.BagCount` controls how many are granted. Set either value to `0` to disable starter bags. Empty bag slots are filled first; any remaining configured bags are placed in inventory if possible.

Starter bag entries must also be within `1-56806`; an out-of-range bag entry is logged and skipped.

## GM Preview

GM characters see gossip options named `Preview ...`. Preview uses the same selector and validation path as the real boost, then prints the selected item per slot without leveling the character, recording a claim, deleting equipped gear, or creating items.

If the previewing GM is below the configured target level, the preview allows the same required-level items the character would be able to equip after the boost. Other `CanEquipItem` failures still reject the candidate.

## Exact Item Overrides

The dynamic selector is the default. When you want a particular item in a particular slot, use `mod_boost60_outland_overrides` in the world DB.

Starter set profile values:

```text
1 physical DPS profile
2 ranged physical profile
3 spell power profile
4 legacy healer profile, no longer offered by gossip
5 legacy tank profile, no longer offered by gossip
```

Class values:

```text
0 all classes
1 warrior
2 paladin
3 hunter
4 rogue
5 priest
6 death knight
7 shaman
8 mage
9 warlock
11 druid
```

Slot values are AzerothCore equipment slots:

```text
0 head
1 neck
2 shoulders
4 chest
5 waist
6 legs
7 feet
8 wrists
9 hands
10 finger1
11 finger2
12 trinket1
13 trinket2
15 main hand
16 off hand
17 ranged
```

Example:

```sql
REPLACE INTO `mod_boost60_outland_overrides` (`class`, `role`, `slot`, `item`, `comment`)
VALUES (2, 1, 15, 23577, 'Paladin strength main hand override');
```

Set `class` to `0` for a profile-wide override, or a real class id for a class-specific override. Class-specific rows win over class `0` rows.

## Tuning Item Pools

Use `tools/gear_probe_queries.sql` against your world database to inspect candidate pools for any target level and item-level range. The diagnostics show counts by quality, class/subclass, inventory type, required-level bands, item-level bands, item-set usage, class/race masks, and random property/suffix usage.

## NPC Spawn

Default template entry:

```text
601060
```

Default spawns:

```text
Stormwind Trade District
Orgrimmar Valley of Strength
Shattrath Terrace of Light
```

Move or duplicate the NPC like any other creature spawn. The C++ script name is:

```text
npc_boost60_outland
```
