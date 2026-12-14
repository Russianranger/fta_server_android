# Felo'melorn, the Sunstrider's Vengeance — 420794

This separate supplement raises native spell power from **322 to 327**. Item level remains 164 and quality
remains legendary. The main TBC package omitted this item because its candidate selection covered rares
and epics. The main package and this supplement address disjoint IDs and can be imported in either order.

## Evidence and comparison

The live item has 35 Stamina, 38 Intellect, 36 general crit, 30 general haste, 322 spell power, one red and
two yellow sockets, and a +7 spell-power matching bonus. Damage is 48–136 fire at 1.80 speed (51.11 DPS).
The server's enabled boss-loot rule 7 identifies creature 19622 and item 420794. That rule is unchanged.

| Item | Item level / quality | SP | Crit | Haste | Intellect | Stamina | Sockets |
|---|---|---:|---:|---:|---:|---:|---|
| Sunflare 34336 | 164 epic | 292 | 30 | 23 | 20 | 17 | None |
| Felo'melorn, before | 164 legendary | 322 | 36 | 30 | 38 | 35 | Red, yellow, yellow |
| Felo'melorn, after | 164 legendary | 327 | 36 | 30 | 38 | 35 | Red, yellow, yellow |

Legendary quality is not a universal raw-stat multiplier. In the pinned stock 3.3.5a database, both the
ilvl-245 Val'anyr (46017) and ilvl-245 Misery's End (47193) have 621 SP. Their secondary-stat budgets are
also close; Val'anyr adds its legendary effect. Contemporary Classic pages can show different item levels
and should not replace this server's 3.3.5a baseline.

Official baseline: AzerothCore commit `4d9d1d4b5723e819c5c390f6ca1177283dbfb8e3`,
`data/sql/base/db_world/item_template.sql`. Current item values were checked read-only against `acore_world`.

## Sockets and custom effect materially limit further uplift

The local, server-side GemProperties and SpellItemEnchantment DBCs contain customized gem values:

- Runed Crimson Spinel (32196): **18 SP**, making three gems worth **54 SP**. Yellow sockets accept red
  gems but then do not grant the matching bonus.
- Reckless Pyrestone (35760): **8 SP + 7 haste**. One Runed plus two Reckless gems match all three sockets:
  34 SP +14 haste from gems, plus the verified +7 SP bonus, totaling **41 SP +14 haste**.
- There are no world-DB enchantment overrides for these entries in the captured database.

The equipped aura 300272 enables the custom Pyroblast implementation in
`src/server/scripts/Custom/Custom_Spell_Scripts/mage_custom_spells.cpp`. The live script bindings reference
`spell_mage_custom_pyroblast` on the Pyroblast rank chain and `spell_mage_mana_flare` on 300273.
The inspected code adds a burn equal to 10% of positive Pyroblast hit damage, stacks/spreads an existing
burn, and triggers a detonation on expiry based on 8% of the caster's maximum mana. Thus Intellect and
extra crit/haste can affect more than ordinary tooltip throughput. The separate 300260 burst aura is not
on this sword and was not attributed to it. No proc, aura, script, or spell value is changed here.

## How 327 was selected

Use the existing caster comparison weights: `SP + 0.65*crit + 0.80*haste`. This is a transparent custom
budget, not Blizzard's item formula and not a DPS forecast. Unlike the earlier broad armor pass, this
check explicitly prices the sword's actual local epic gems and socket bonus.

Sunflare's passive comparison budget is `292 + 0.65*30 + 0.80*23 = 329.9`.
Three Runed gems provide 54 budget; matching gems/bonus provide `41 + 0.80*14 = 52.2`. Use the stronger
54-budget option. The current sword then scores `322 + 0.65*36 + 0.80*30 + 54 = 423.4`, already **28.34%**
above Sunflare before its extra Intellect/Stamina and its custom effect.

To accommodate the requested modest buff without compounding that existing advantage, cap additional
passive uplift at **30% over the same-ilvl epic comparator**. This is an explicit custom design ceiling,
not an intrinsic legendary-quality rule. Preserve the sword's existing identity and solve only for SP:

`floor(329.9 * 1.30 - 0.65*36 - 0.80*30 - 54) = 327`.

The result scores **428.4**, or **29.86%** over Sunflare. Native SP rises by only **1.55%**. The earlier
338 suggestion would score 439.4, or **33.19%** over Sunflare, before the custom effect, and is discarded.
Varying crit/haste weights changes those percentages; the 30% ceiling applies to this declared model.
The legendary effect is not assigned a guessed equivalent-SP value and is not assumed to be free power.
Strict stock-style allocation would not require a further SP increase; this is a small custom allowance.

## Import and verification

Import `rev_1789941788_kaelthas_felomelorn_spell_power_zz_custom.sql` into the world database. Its guarded
UPDATE changes only `stat_value5` for entry 420794 from 322 to 327, requiring the verified quality, item
level and stat type. Repeated application is a no-op. A result row from its final check means the item is
missing or the checked baseline fields differ; investigate instead of removing the guards.

Rollback is in `manual_rollback/rollback_1789941788_kaelthas_felomelorn_spell_power_zz_custom.sql.disabled`.
Rename/use it manually only when rollback is wanted. It changes only 327 back to 322 with the same guards.

The package is not applied to the persistent database. MySQL tests use temporary copies to check exact
apply, rerun, rollback, unexpected value/type/quality/item-level protection, missing IDs and non-target rows.
Restart worldserver after import; no C++ build is needed for this SQL. Client tooltip and player/NPCBot
behavior still require an in-game check. Code inspection and temporary-table tests are not gameplay proof.
