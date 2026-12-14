# World Discoveries: second low-level collection

Adds 60 placeable, lootable discoveries for levels 1–20 through the existing World Discoveries script.
There are 24 scenery finds, 22 equipment/jewelry finds, and 14 small statues. Rewards include 28 new uncommon,
bind-on-pickup items: six weapons, four shields, four hats/helms, eight necklaces/rings, and six trinkets.
Every discovery has its own loot pool and at least one guaranteed reward. Other contents use existing low-level
supplies and the earlier bind-on-pickup discovery consumables. No permanent placements are added.

## IDs and assets

- Gameobjects and loot pools: `996100`–`996159`.
- Equipment items: `996124`–`996145`; trinkets: `996146`, `996147`, `996149`, `996151`, `996154`, `996158`.
- GameObjectDisplayInfo: `796100`–`796159`.
- Item-use spells: `906100`–`906105`; all use ordinary equipped-item casting.
- Private file IDs begin at `1991130000`.
- Private models, skins and textures: `World/Custom/WorldDiscoveries/Level1_20/Expansion20261013/WD20X_*`.

All imports retain the painted pixels, UVs, normals, skin topology and materials. Equipment prop copies receive
a ground-level pivot, with corresponding bounds, collision vertices and bone pivots translated together.
Equipped item appearances still use the original ItemDisplayInfo records. No shared model is overwritten.
Native Wrath models and modern export models use the installed WarcraftXL asset loader without DLL changes.

Statues are approximately 0.45–0.8 world units across their longest dimension. `gameobject_template.size` controls
their size independently. The workbook supplies exact scale factors and suggested placement locations.
Place one with `.gobject add <entry>`; the existing script records discoveries once per character and saved spawn.
The new templates retain the earlier collection's 2–12 percent XP range and existing configuration rules.

## Trinkets

All six have a two-minute cooldown and share the ordinary 20-second item-use category.

| Item | Required level | Passive | Use |
| --- | ---: | --- | --- |
| Wooden Healing Charm | 5 | +1 Spirit | Restore 30 health. |
| Carved Lion Charm | 10 | +1 Strength | +12 attack power for 8 seconds. |
| Pewter Prayer Token | 14 | +2 Intellect | Restore 45 mana. |
| Small Defender's Token | 9 | +1 Stamina | Absorb 40 damage for up to 10 seconds. |
| Carved Bird Charm | 12 | +1 Agility | +10 percent movement speed for 6 seconds. |
| Iron Ward Charm | 20 | +3 Stamina | +90 armor for 8 seconds. |

The custom spells have zero spell-power/attack-power coefficients and cannot critically strike.
They are defined in client/server DBCs; no duplicate `spell_dbc` overrides or spellbook abilities are created.

## Preparation and delivery

Task evidence, original inputs, reviewed payloads, per-target semantic merges, rollback files, model previews,
and the output workbook live outside deployment roots:
`G:\Codex_Workspace\DeploymentArtifacts\World_Discoveries_Expansion_20261013`.

The helpers use the repository's existing credential-safe readers, DBC implementation and archive publisher.
`prepare.py` uses the task's client model inventory and stock item audit; it checks free IDs and refuses to replace
a reviewed data baseline. `deploy.py prepare` stages destination-specific DBC merges and preserves unrelated rows
and strings. `deploy.py sql-check` executes the migration twice on connection-local shadow tables.
`deploy.py install` requires WoW, WarcraftXLHost and worldserver closed and holds the shared deployment leases.

Deployment covers all three maintained clients (`Patch-I.mpq`, `patch-ZB.mpq`, FileDataID.csv), all three server
data folders, runtime SQL in all three packs, source SQL in the two full server trees, and compatible editor DBCs.
The repack update root receives deployable files only.
No C++ changes, rebuild, executable replacement or configuration changes are required.
The archive writer verifies every unrelated compressed MPQ block and hash mapping.
The SQL updater records the migration's SHA-1 hash after the transaction is committed.

The SQL linter intentionally reports DELETE/INSERT pairs on the new item/gameobject templates. These exact IDs
were verified unused before deployment; replacement pairs provide idempotency and do not remove existing content.
All other scoped SQL lint checks pass. Full-repository C++ lint reports existing findings outside this change.

## Validation and rollback

`native_validation.py test` creates a disposable private-phase game session, opens all sixty saved spawns,
checks actual loot and saved claims, rejects repeat looting, equips rewards at their required levels, and uses
the trinkets. The helper deletes its test spawns, character, account, claims and appearance unlocks afterward.
Runtime evidence is stored under `Reports`; offline model/workbook previews are under `Previews`.
Offline renders and native packet tests do not prove final appearance in a rendered WoW client.
The packet tests also bypass mouse picking; opening an object by GUID does not prove a loot cursor appears.

### Selection-bounds repair

The private Fallen Tree Log (`996106`), Old Tree Stump (`996107`) and Abandoned Nest (`996110`) inherited
malformed bounds from their source models. Their active sequence radii are effectively zero, causing native
mouse picking to reject them before testing their triangles. Some header boxes are also inverted or too small.
`repair_clickability.py` regenerates only these private static props' header and sequence bounds from their
unchanged vertices. It requires an unanimated root bone, preserves all other bytes and keeps the same paths,
display IDs, scales, collision geometry, skins and textures. No SQL, DBC, server restart or DLL change is needed.

`repair_clickability.py prepare` stages all three repairs and snapshots their installed dependencies.
`native_selection_check.py --dependencies <unicorn-directory>` executes the actual build-12340 selection gate
against the original and corrected models. The original active-sequence cases reject all three models; the
corrected cases pass. This verifies the native bounds gate, not rendered hovering or loot cursor behavior.
With WoW and WarcraftXLHost closed, `repair_clickability.py install` merges the three members into each maintained
client's `patch-ZB.mpq` and verifies every unrelated compressed block. `repair_clickability.py verify` rereads
effective model/dependency hashes. Evidence and original members are retained outside deployment roots at
`G:\Codex_Workspace\DeploymentArtifacts\World_Discovery_Clickability_20261014`.
To roll back this repair, restore its three `Original/*.m2` members using the same private member paths recorded
in `Plan.json`, with the clients closed and the shared archive-write lease held. No database rollback is needed.

The rollback folder retains original DBC members, original destination files, and a scoped SQL rollback.
With the same processes closed and deployment leases held, restore those files/members, remove new SQL files whose
plan entries have no original predecessor, and apply `Rollback/world.sql` before restarting worldserver.
Newly added private asset members become unreferenced; remove only the members recorded
in the deployment plan if reclaiming that archive space is necessary. Preserve all unrelated archive members.
