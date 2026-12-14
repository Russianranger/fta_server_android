# Quartermaster Ledger

A standalone Wrath 3.3.5a addon and AzerothCore server module for browsing reputation rewards.

## Current functionality

- All Rewards, Quartermasters and Reputations views, with eight results per server page.
- Search item, vendor and faction names; sort by name, vendor, reputation rank, gold price or expansion.
- Item tooltips, Ctrl-click dress-up previews, Shift-click links and a scrollable cost/requirements panel.
- Gold estimates include faction-template reputation discounts. Extended costs show honor, arena points,
  personal rating and named item turn-ins with the player's bag counts. Names come from the server catalogue, so
  uncached currency items never fall back to numeric item IDs. Bundle sizes and limited-stock maxima are explicit.
- White text and light item-quality colors on custom dark textures; all texture edges are at most 512px.
- Custom controls darken and shift their labels while held, giving every button a clear pressed state.
- Uses the same versioned PaperDollLauncherDock as NPCBotPaperdoll, IndividualProgression and Transmogrification.
  Order 70 places the new launcher after Transmogrification. The addon includes the compatible dock implementation
  so it also works without any of the other addons. No changes to those addons are required.

## Buying rewards

Select an item, choose 1–20 purchases, and click **Buy** from anywhere. No NPC target or travel is required.
A confirmation shows the selected vendor's total gold, items, honor, arena points and token costs.
Confirm within 30 seconds. Delivery goes directly to the player's bags.

The server validates the vendor, offer slot, item, extended cost and quantity, issues a one-use quote,
and rechecks access and price before charging. Remote purchases use the normal `Player::BuyItemFromVendorSlot`
validation, storage, currency deductions, refund handling and purchase hooks. The added server-only merchant
context bypasses proximity; ordinary client purchase opcodes still use the original distance checks.
The merchant context never enters the world and is destroyed with aura cleanup after the request.
No client-provided price or eligibility result is trusted.

Vendor access includes the live gossip menu's trading-option conditions, including nested menus, ElseGroup
alternatives, reference conditions, negative conditions, quests, reputation and achievements. Vendor-wide and
item-specific conditions are checked as well. For example, Tournament city merchants require their Champion
achievement, and Dame Evniki requires one of the Exalted Argent Champion achievements. These requirements come
from the existing conditions data, rather than an extra fabricated reputation gate on each item.
The known Individual Progression awareness scripts use their existing `CanBeSeen` checks without starting AI.
Generic resellers inherit an original quartermaster's unlock requirements. When several original sources sell
an item, unlocking any eligible original source suffices; the chosen reseller's own restrictions still apply.
This prevents custom tabard/mount resellers from bypassing Champion, Crusader or progression unlocks.
Unknown custom merchant scripts, paid/coded gossip access, and conditions requiring a real NPC/world context
are denied remotely rather than bypassed. Their restrictions are shown in the detail panel.

Limited stock is a shared Ledger storefront per vendor/item, using the vendor's configured maximum and
restock interval. It survives UI reloads, relogs and config reloads, and resets on worldserver restart.
This stock pool is separate from physical NPC spawn stock, just as separate vendor spawns have separate stock.
The normal inventory validation runs before charging; a confirmed delivery updates the shared Ledger stock.
The core method's return value is a stock-refresh flag, so delivery is confirmed by the normal post-store hook.
Repeated confirmation packets cannot charge twice.

The requirements filter checks vendor access, listed item requirements and usability. Catalogue gold prices
are estimates until the selected merchant's final quote is returned.

## Repeated rewards

All rewards, faction and individual-vendor views collapse legacy item ranks that share the same name, appearance
and faction. The best currently purchasable rank is preferred, followed by the highest item level. This handles
old PvP rewards that use several item IDs and extended costs for what the menu presents as one reward.
Other repeated rewards show one row per item, with a vendor count. **Choose vendor** lists its original
offers, preserving their own prices, currencies and restrictions. An individual vendor view retains its full
inventory without repeating equivalent legacy ranks. Group counts use the same visible-reward identity.
The preferred row favors an accessible quartermaster, then price;
it does not discard the other offers. A read-only audit found Keepers of Time Tabard (31777) at eight vendors
with no vendor/item conditions, which explained its eight previous rows.

## Expansion sorting

Open **All rewards**, click **Sort by** beside the search box, and select **Expansion** from the menu.
The chosen sort remains visible on the button. You can also use it after opening an individual vendor or faction.

Expansion labels follow the loaded Faction.dbc reputation hierarchy, with the earliest matching dedicated
quartermaster's expansion retaining distinctions such as Wrath Tournament rewards for Classic city factions.
Generic tabard resellers cannot change a reward's expansion label. Keepers of Time is under the Burning Crusade
faction header, so its tabard is labeled TBC even when sold by a Classic city merchant. Unknown/custom factions
fall back to vendor expansion data. Classification refreshes with the catalogue; it does not guess from item level.

## Install

1. Keep this folder under `modules/mod-quartermaster-ledger` and regenerate the existing server build so the
   module source collector includes `Addmod_quartermaster_ledgerScripts`. Build/deploy/restart worldserver yourself.
2. Copy `conf/quartermaster_ledger.conf.dist` to the server module config directory as `quartermaster_ledger.conf`
   if you want to change defaults. The module is enabled by default.
3. Copy `client/QuartermasterLedger` into the client's `Interface/AddOns` directory and fully restart WoW to
   discover the new addon and textures. Enable Quartermaster Ledger on the addon selection screen.
4. Use the paperdoll coin shortcut, `/quartermasters` or `/qml`.

No SQL migration or WarcraftXL DLL change is required. Rebuild the server with the module and the small
Player purchase API change for remote purchasing, vendor access checks, grouping and availability enforcement. The addon waits for the updated server before showing its shortcut.

## Disabling the feature

Set `QuartermasterLedger.Enable = 0` in `worldserver.conf` to disable the catalogue and all Ledger purchases.
The default is `1`. After building this version, `.reload config` applies the setting without a restart:
connected addons close their windows, cancel pending confirmations and remove the paperdoll shortcut.
Other shortcuts close the gap automatically. Setting it back to `1` restores the shortcut for players who
have enabled it locally. Normal NPC merchant purchases remain available.

Keep this switch only in `worldserver.conf`; remove any old `QuartermasterLedger.Enable` assignment from
`quartermaster_ledger.conf` or its `.dist`, since module configs load after the main config.
The supplied module template no longer duplicates the setting.

Players can use `/qml disable` to hide the feature and `/qml enable` to restore it. This preference is saved
for their account on that client. Local enable never overrides a disabled server. They can also uncheck
Quartermaster Ledger on WoW's AddOns screen to prevent the addon from loading at all.
If the server bridge is absent or has not been updated, the addon stays hidden.

## Live vendor discovery

The bridge reads ObjectMgr's loaded vendor inventories, including references already expanded by the core.
A vendor qualifies when its title contains "quartermaster", an item has a reputation requirement, or its
loaded vendor/trading-menu conditions contain a reputation gate (including references). All current items at
dedicated quartermasters are included. Generic resellers contribute only reputation-gated items and items
also sold by an original quartermaster, excluding unrelated merchandise from broad custom stores.
The vendor index refreshes within 60 seconds; inventories are read on every request. After changing
`npc_vendor`, use the normal server reload command (or restart); no addon data patch is needed.

For custom vendors with a different/localized title and no reputation-gated items, list their creature entry IDs
in `QuartermasterLedger.ExtraVendors`. `QuartermasterLedger.ExcludedVendors` removes unwanted entries. Both accept
comma-separated IDs and refresh on config reload. Rewards appear under their required reputation and also under
their dedicated quartermaster's faction, with duplicate items counted once in each group. Thus Alurmi's custom
Zandalar and Argent Dawn enchants remain visible under Keepers of Time, without changing their purchase
requirements, costs or expansion labels. Searching the quartermaster's faction also finds these rewards.
Generic resellers do not add another faction grouping. Items without reputation requirements use the vendor's
faction. Event-only inventories not loaded into ObjectMgr are not manufactured by
this module. Localized search is literal UTF-8; ASCII search is case-insensitive.

## Validation

`py -3.13 tests/test_client.py` requires Python `lupa` with its Lua 5.1 runtime. It exercises actual addon Lua,
chunk assembly, incomplete responses, stale requests, spoofed messages, vendor filters, costs, preview calls,
timeouts, quote/confirmation and duplicate-click prevention, explicit expansion selection, grouped vendor selection,
merchant unlock descriptions, server/local disable and shared launcher registration/reflow. C++ style checks can be run from this module directory with
`py -3.13 ../../apps/codestyle/codestyle-cpp.py`.

`tests/test_catalogue.cpp` contains compile-time regression checks for cross-faction quartermaster inventory,
ungated rewards and generic resellers. In an MSVC developer shell, run
`cl /nologo /std:c++20 /Zs /EHsc tests/test_catalogue.cpp` from this module directory.

Server compilation and in-game testing are still required. Check config reload in both directions, disable
during a purchase confirmation, personal opt-out across a UI reload, and login on a realm without the module.
Check a normal gold reward, a token reward, a
reputation-locked reward, opposing-faction rewards, class/level-restricted rewards, a vendor condition, and a
limited-stock item. Test buying from another continent without a target, insufficient money/reputation/tokens,
full bags, an expired quote, repeated confirmation packets, and both unlimited and limited stock success.
Test Tournament access before and after the Champion/Crusader unlock, quest and negative/reference conditions,
IPP-locked merchants, vendor choices for item 31777, and simultaneous stock purchases by two players. Add a vendor item, reload vendor data, and verify it appears. Check the shortcut with each
neighboring addon enabled and disabled. Check long names and detail scrolling at the smallest supported screen.

Addon transport is self-whisper-only with a 300ms per-player request throttle, bounded inputs and eight-row
responses. Long rows are split into bounded 160-byte pieces and assembled before display. Search requests
supersede earlier replies. Per-player throttle state is removed on logout.
