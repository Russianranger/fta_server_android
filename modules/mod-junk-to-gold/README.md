# Junk to Gold for From the Ashes / NPCBots

Adapted from [noisiver/mod-junk-to-gold](https://github.com/noisiver/mod-junk-to-gold), pinned at
`2134690bb03899e5c9e44d0682e8e6abf0bbbaf2`. The upstream AGPL license is included.

Enable with `configs/modules/mod_junk_to_gold.conf`. Only newly looted, priced grey items are sold.
Use `.junktogold off` / `.junktogold on` for the current login session, including retaining grey gear
for an Underdog character. `JunkToGold.KeepItems` accepts additional custom item IDs to retain.
Without an installed configuration the module defaults to disabled.

## Local corrections

- The original module destroys the whole inventory stack when only part of it was newly looted. This
  adaptation reserves exact GUID/count pieces and sells only the new quantity, including split stacks.
  Existing inventory is never swept on login. Equipment, bank items and NPCBot equipment are not swept.
- Item deletion waits until the next player update, after every loot callback has finished. Other modules
  can safely inspect the newly looted Item pointer. Pending sales also settle before logout/save.
- If a queued piece was moved, banked, traded or removed, another stack is not substituted for it.
- Quest items/objectives, containers, loot-bearing items, refundable/tradeable items, wrapped items,
  zero-price items and configured exclusions are retained.
- Money uses this core's vendor award planning, including ALE money hooks, economic challenge bonuses,
  Privation's deferred reserve, trial-account limits and the wallet cap. An invalid/unpayable sale retains
  the item. Inventory is changed before the approved award is committed, matching native vendor ordering.
- Vendor-money achievements use the base vendor value. Economic-challenge inventory and gold are saved
  in one transaction. Sale messages include any deferred reserve.
- Bot auto-loot uses native `Player::StoreLootItem` and therefore reaches the same new-loot hook. This
  does not change bot equipment or pay grey-item proceeds to bot inventories.
- This module needs bag space for normal pickup, as upstream does. With full bags, loot remains on the
  corpse unless it can join an existing stack. There is no overflow-mail or item-creation shortcut.

No client update or SQL migration is required. A core rebuild and worldserver restart are required.
Production-module tests are in `../mod-aoe-loot/tests`.

In game, test looting one grey item into an existing stack, a split stack, NPCBot auto-loot, full bags,
and the off/on toggle. Check a Privation character's reserve and verify a wallet-capped character retains
the grey item. These gameplay checks remain separate from compilation and automated fixtures.
