# Quest Loot Party

Integrated from [pangolp/mod-quest-loot-party](https://github.com/pangolp/mod-quest-loot-party),
commit `c3955915c76d5a22a9d25a44482345d368a8de82`, AGPL-3.0. Original license retained.

## Behaviour

Common-quality (white) quest drops can be looted separately by each eligible player.
Each player still loots their own copy; items are not automatically sent to the entire party.
The core retains quest/condition checks, group ownership, reward distance, bag capacity and unique-item limits.
Drop chances, gold, ordinary equipment, and uncommon or better quest drops are unchanged.
This also uses the normal personal-loot path when playing solo. NPCBots do not receive extra player copies.

### Ahn'Qiraj individual progression

AQ attunement components are available separately to eligible party and raid members. The Head of the
Broodlord Lashlayer already uses native `ITEM_FLAG_MULTI_DROP`, despite being epic quality. The quest
hook covers Narain's Scrying Goggles, Lakmaeran's Carcass, the Blue/Red Scepter Shards and Nightmare fragments.
The Green Scepter Shard is provided to each player by The Champion Returns, not shared corpse loot.

Apply `2026_10_14_01_aq_attunement_personal_loot_zz_custom.sql` as well: it gives native multi-drop to
Silithid Carapace Fragments, Chimaerok Tenderloin and all eight Draconic for Dummies chapters, which use
ordinary/conditional loot rather than the quest-drop hook. This AQ progression rule remains active even
with `QuestParty.Enable = false`, just like the existing Broodlord head. Carapace fragments still require
the Agent of Nozdormu item, and the dropped book chapters still require The Only Prescription. Ordinary
turn-in materials such as Arcanite Bars, Elementium Ore and gems retain their normal loot rules.
No quest requirements, drop rates, raid eligibility, rewards or item quality are changed. Everyone loots
their own copy; remote/offline raid members are not mailed or granted items.

The upstream prerequisite [AzerothCore PR #16509](https://github.com/azerothcore/azerothcore-wotlk/pull/16509)
was merged on June 13, 2023. This checkout already calls `OnPlayerBeforeFillQuestLootItem`
from `Loot::FillQuestLoot`, with a matching registered PlayerScript hook. No cherry-pick is required.

## Configuration and installation

The module loader discovers `src/QLP_loader.cpp` and `conf/mod-quest-loot-party.conf.dist` automatically.
Reconfigure and build worldserver to include a newly added module. Install the config as
`configs/modules/mod-quest-loot-party.conf` beside the other module configs.

- `QuestParty.Enable = true`: enable personal copies for common-quality quest drops.
- `QuestParty.Message = true`: show the upstream login announcement.

Both settings are cached at startup/config reload. Already-personal drops remain personal when disabled.
Already-counted shared drops remain shared when enabled, preventing a mid-corpse reload from corrupting
the loot counter. Settings normally apply to newly generated loot.

Apply `data/sql/updates/pending_db_world/2026_10_14_00_quest_loot_party_zz_custom.sql` for the optional
localized announcement. It changes only this module's message ID 1. Missing announcement data skips
the message safely. No item, creature, loot-table, DBC, MPQ or client executable changes are required.

Local adaptations: explicit includes and hook subscriptions, cached configuration, safe config transitions,
startup logging, and a guard against missing announcement data. The upstream common-quality restriction is retained.

## WarcraftXL and AOE loot

`mod-loot-beam` reads each viewer's quest/FFA list and its individual `is_looted` markers.
Taking your copy therefore leaves another eligible player's colour hint intact. The server refreshes
`UNIT_DYNAMIC_FLAGS` together with its colour hint once per second, so the existing WarcraftXL client
also receives fresh per-viewer lootability while a loot window is open. Packet caching is patched per recipient.
The accompanying WarcraftXL change requires a valid nonzero hint as well as the native lootable flag,
preventing fallback beams after quest completion/abandonment. Disabling server hints now hides beams.
These visual changes do not grant loot or create extra drops. Install the rebuilt WarcraftXL DLL for the client fix.

The existing `mod-aoe-loot` collects quest items through `Player::StoreLootItem` on the original corpse.
Its merge policy excludes quest/FFA rows, preserving the other players' personal copies and row indices.

## Verification

The standalone tests under `tests/` compile the actual module and loot-beam callbacks, together with
methods extracted unchanged from the current core's loot filling, slot lookup, storage and loot permission code.
Server API dependencies are fixtures; this is not a live server or rendered party-session test.
The existing `mod-loot-beam/tests` suite covers per-recipient cached packets and the periodic flag refresh.

The October 14, 2026 deployment passed 6,262 production-core/module checks, including 40 independent
AQ material copies under all five loot methods with the module on/off. Two native build-12340 sessions
also passed the five party loot methods against the deployed server: each received exactly one quest
item, and their per-viewer hint/lootable flags diverged correctly after the first pickup. In a real raid
group with separate subgroups, both received Broodlord's head, a Draconic chapter, the Blue Scepter
Shard, a Nightmare fragment and Silithid Carapace Fragments. Test characters, accounts and spawns were
removed. This verifies server gameplay and outgoing packets; rendered client beam acceptance remains pending.

After building and deploying, verify with two real clients: both need the quest, loot A then B and B then A,
partial mixed-quality loot, full bags, a player without the quest, all five loot methods, AOE loot,
and leaving the party. Each player's beam should follow their remaining loot, while others retain theirs.
Repeat with `QuestParty.Enable` disabled and with the WarcraftXL beam toggle disabled.
