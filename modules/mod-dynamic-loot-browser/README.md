# Dynamic Loot Browser

`mod-dynamic-loot-browser` is the AzerothCore server companion for the `AtlasLoot_DynamicMobLoot` client addon.

It adds an on-demand AtlasLoot-style mob loot browser without editing AtlasLoot's static loot tables. When creature loot changes in `creature_loot_template` or `reference_loot_template`, the addon asks the server module for current data and renders it in a standalone "Mob Loot" panel.

## Install

1. Build the server with this module enabled.
2. Copy `conf/dynamic_loot_browser.conf.dist` to your server config folder as `dynamic_loot_browser.conf` if your deployment does not copy module configs automatically.
3. Copy `client/AtlasLoot_DynamicMobLoot` into the WoW client's `Interface/AddOns` folder.
4. Restart worldserver.
5. Log in and run `/dloot`.

The addon does not replace AtlasLoot. If AtlasLoot is installed, this addon remains a companion panel available through `/dloot`.

## Slash Commands

- `/dloot` opens the browser.
- `/dloot maps` opens the categorized map browser.
- `/dloot mob <entry>` opens creature loot for a creature template entry.
- `/dloot mob <name>` or `/dloot mobname <name>` searches creatures by name.
- `/dloot map <name or id>` lists loot-bearing boss creatures spawned on a map, for example `/dloot map Zul'Aman`.
- `/dloot ref <id>` opens a `reference_loot_template` table directly.
- `/dloot item <itemId>` shows creatures that can drop an item.
- `/dloot add <itemId>` adds one item through the server `.additem` command for GMs.
- `/dloot search <name>` searches creature names and item names.
- `/dloot clearcache` clears the client SavedVariables cache.
- `/dloot minimap` shows or hides the minimap button.

The addon shows small `Add` buttons beside dynamic loot rows and beside AtlasLoot's normal item rows. These buttons call the server module, which runs `.additem <itemId> 1` through AzerothCore's normal command system; non-GM accounts are rejected by the existing command permissions.

The map browser groups instance maps by expansion and raid/dungeon type. Map boss lookup starts from AzerothCore's curated `instance_encounters` boss entries, including difficulty entries, then adds extra spawned rare, rare elite, and world boss creatures on that map so custom additions can still appear.

The browser keeps navigation simple: `Back` returns to the previous view, and `Refresh` reloads the current view from the server even when a cached result exists.

## Creature click and modern browser

Ctrl-left-click a creature in the world, target frame, or focus frame to open its
loot. The world click captures the mouseover GUID before targeting changes it;
dragging and player GUIDs are ignored. The Target Loot button also opens the current
target. Normal targeting and secure frame handlers are left intact.

The Dragonflight-inspired skin uses dark panels, thin borders, and restrained gold
accents. Existing Classic, ElvUI Dark/Glass, and X-Perl skins remain selectable.
The first run of this update selects the new skin and records the old choice in
`previousSkin`. Skin and GM Add controls remain available at the top of the window.
Stock small textures draw all new surfaces; no oversized bitmap assets are added.

Creature views expand the loot list across the window. Filter by name/ID, cycle
sorting by rate/name/quality, use the wheel to scroll, and enable Details to inspect
reference headers. Rates and quantities have separate columns. Shift-click links
an item; Ctrl-click previews it in the dressing room.

The client automatically fetches every server page for creature/reference/item
lookups, rather than stopping at the first 40 items. Server result caps still apply
and are called out when reached. Quest/group conditions and reference probabilities
remain the server browser's approximate metadata, not guaranteed per-kill odds.
New navigation cancels queued pages, stale replies are ignored, and missing replies
time out. No database migration or worldserver rebuild is required for this update.

Run `python tests/test_client.py` with `lupa` installed for Lua 5.1 behavior checks.
In-game checks: live/dead mobs, rapidly clicking different mobs, a mob with more
than 40 items, all four prior skins plus Dragonflight, filtering, Back/Refresh,
normal clicks in combat, GM Add permissions, and AtlasLoot coexistence.

## Config

Important options:

- `DynamicLoot.Enable`: enable the server bridge.
- `DynamicLoot.RequireGM`: require GM mode for access.
- `DynamicLoot.MaxResults`: cap search and reverse-search rows.
- `DynamicLoot.MaxItemsPerCreature`: cap expanded loot rows per creature.
- `DynamicLoot.IncludeReferenceLoot`: include `reference_loot_template` rows.
- `DynamicLoot.ResolveReferenceLootRecursive`: resolve nested references.
- `DynamicLoot.MaxReferenceDepth`: stop runaway nested reference chains.
- `DynamicLoot.ThrottleMs`: per-player addon-message throttle.
- `DynamicLoot.ExcludedCreatureEntryRanges`: excludes ranges such as NPCBots.
- `DynamicLoot.ExcludedCreatureEntries`: excludes specific creature entries.

The default range excludes `70001-73586` to avoid NPCBot creature entries polluting normal loot results.

## Data Source

Initial scope reads:

- `creature_template`
- `creature_loot_template`
- `reference_loot_template`
- `item_template`

Creature lookup uses `creature_template.entry`, but loot lookup uses `creature_template.lootid` when present, falling back to the creature entry only if `lootid` is zero.

## Reference Loot

When a creature loot row has `Reference > 0`, the module recursively expands `reference_loot_template` up to `DynamicLoot.MaxReferenceDepth`.

The UI preserves source metadata:

- direct creature loot rows are marked `DIRECT`;
- expanded reference rows are marked `REF`;
- reference headers show the reference table ID, group, loot mode, chance, and depth.
- reference headers can be clicked to open that reference table directly.

Chance for nested references is shown as an approximate effective chance when both the parent and child rows have explicit chances. AzerothCore loot group semantics can be more complex than a simple multiplication, so this is intended as a browser/debugging value rather than a perfect roll simulator.

## Client Cache

The addon stores successful lookups in `AtlasLoot_DynamicMobLootDB`.

Cache keys include:

- realm name;
- server revision sent by the module;
- lookup type and lookup key.

The current revision is the server startup/config-load time. Restarting worldserver naturally invalidates the active cache bucket.

## Server Cache

The server preloads the Browse Maps list when worldserver starts, and rebuilds it on config reload. Creature searches, reverse item searches, and individual loot rows still query/cache on demand.

## Known Limitations

- Creature loot is implemented first. Pickpocketing, skinning, gameobject, disenchanting, prospecting, and milling tables are not queried yet.
- AtlasLoot integration is non-invasive: the original AtlasLoot panels are untouched, and this addon runs as a companion panel.
- Reverse item search resolves reference chains, then confirms candidates by resolving each matching creature's loot.
- The module does not send the entire world loot database to clients.

### Dragonflight artwork refresh

The default UI bundles custom metal chrome and recessed inset textures from
[DragonUI_NewEra](https://github.com/ghbset/DragonUI_NewEra); no DragonUI installation is needed.
See `DragonArt/SOURCES.md` inside the addon for provenance. Textures are uncompressed
32-bit TGA, power-of-two and at most 512 pixels on either axis. The full-detail
background uses four separate 512px textures; corners and edges are independent.

After deployment, restart the client to discover new texture files. Verify window
text, borders, hover tooltips and disabled buttons in-game.

### Creature-only Ctrl-click popup

Ctrl-left-click now opens `DinkleCreatureLootPopup`, a 570×418 window with eleven
scrollable item rows, drop rate and count. It has independent request IDs, data,
paging and scroll state; opening it does not open or replace the `/dloot` browser.
All server pages are fetched with the existing delay, and closing/replacing the
popup discards late replies. Server item limits and approximate group/reference
chances still apply. Ctrl-click an item to preview, Shift-click to link it.
