# TBC equipment progression

The current replacement is documented in [REALLOCATION_V3.md](REALLOCATION_V3.md). It reviews all chunks,
uses fixed socket allowances, includes eligible trinket baselines, and supersedes the original combined migration.
The original migration described below was verified installed in the live database on 2026-09-20. Its original
SQL is retained as a disabled historical file under `manual_rollback` to prevent replay against v3 item rows.
The v3 SQL is prepared and tested on temporary tables; it has not been imported into the persistent world database.

## Original package reference

This package adjusts native stats on implemented TBC rare and epic equipment while keeping the existing
SoD/Vanilla/Naxx baseline. It covers original equipment at item level 100+, including level-70 dungeons,
heroics, crafting, reputation, raids, PvP season peers, and source-verified custom equipment in the 61–70 range.
It does not use a broad level or item-level UPDATE against the live database.

## Files and deployment

- `rebalance.py`: offline proposal generator; requires the frozen capture and normalized source analysis.
- `source_maps.py`: supplements static spawn evidence with encounter code and local summon spells.
- `sql_package.py`: renders explicit-ID SQL with full-row before/after fingerprints.
- `mysql_validate.py`: verifies the live baseline read-only, then tests against temporary table copies.
- `audit.py`: validates stat invariants and tier-family comparisons and writes the item report.
- `manual_rollback/superseded_rev_1789938000_tbc_equipment_progression_zz_custom.sql.disabled`: original migration.
- `data/sql/updates/pending_db_world/manual_rollback/`: disabled rollback and verification companions.

The delivered archive contains the SQL, full before/after rows, manifest, model, audit, and validation results.
The frozen capture remains outside Git because it contains the server's large custom data export.
Use Python 3; these scripts require only its standard library. The validator uses the existing private
capture connector and the installed MySQL client; it never stores database credentials in the package.

The original migration is installed and superseded. Use the v3 import instructions above for the new allocation.
Verification SQL returning zero result rows means every affected row matches its corresponding package.
Restart worldserver to load item changes. No C++ build is required.
Rollback is deliberately disabled in the repository so it cannot be picked up as an automatic migration.

Both apply and rollback accept only exact before/after item states. A changed or missing item prints its ID
and causes a deliberate duplicate-key error before any item update. Do not bypass that guard; regenerate
against a fresh export if legitimate changes were made after this snapshot. Execute each whole script in
one connection. The SQL was verified on MySQL 8.4 with InnoDB; compatibility with other engines is untested.

## Allocation policy

The scoring model is an explicit comparison budget, not a DPS simulator or Blizzard's item-budget formula.
It compares matching armor, slot and role against the server's current Naxx equipment. The target bands
are 100–108 normal, 110–118 heroic, 122–130 T4, 140–148 T5, 160–170 T6, and 180–190 Sunwell, with Naxx=100.
These bands guide new uplift; strong original exceptions are retained. Every item is not forced into a band.
Tier families are solved together to preserve roughly 16% T4-to-T5 and 14% T5-to-T6 comparison-budget steps.
These percentages are not damage or healing gains, and individual niche items can overlap neighboring tiers.

The main adjustment uses existing Strength, attack power, ranged attack power, or spell power. It does not
feed excess budget into crit, haste, hit, expertise, or armor penetration. Existing agility is retained.
It preserves the earlier DPS plate stat cleanup. Existing effects are retained and are not valued at zero
to justify extra stats. Weapons and proc-dominated trinkets do not receive automatic offensive increases.
PvP peers receive a modest primary-stat adjustment while preserving resilience and season order.

Tank Stamina increases are 1% normal, 1.5% heroic, 2% T4, 2.5% T5, 3% T6 and 3.5% Sunwell, rounded with a
minimum of +1. Dual-purpose feral tier armor is included. Armor and avoidance remain unchanged.
All non-stat columns are preserved: effects, weapon damage/speed, armor, sockets, set IDs, quality, levels,
display data, scripts, and restrictions. Corrupted Ashbringer and the Vanilla/Naxx reference items are protected.

Eight explicit outliers have separately documented corrections in the report, including four fixed-stat
green quest rewards that receive only duplicate-stat corrections, outside the general rare/epic uplift.
The other corrections include two original
haste-only season-4 weapons. Those weapons genuinely had 227 haste in stock data; their replacement with
30 haste plus 242 spell power is an intentional rebudget, not a claim that their stock values were a typo.
The weak-primary-stat cap exceptions retain their sustain/secondary identity without a rating spillover.

All eight corrections are inside the combined apply SQL, not a separate patch. The audit compares the
first six against complete stock AzerothCore 3.3.5a rows, including quest items with RequiredLevel=0.
Stock spell-power passives encode both damage and healing auras; they are counted once as raw spell power.
`outlier_stock_rows.json` supplies all eight source rows and decoded passives, and
`outlier_baseline_validation.json` records each stock/final comparison. The two Gladiator weapons are
explicit custom rebudgets; their final values are not presented as unmodified stock stats.

## Evidence and limits

Acquisition evidence includes live loot/reference tables, quests, vendors, recipes, trainers, item creation,
custom source definitions, encounter scripts and local Spell.dbc. Original TBC items with an explicit loot
definition are retained even if the event spawn is not static; their tier may be inferred from item level.
Custom clones without a demonstrated implementation route are excluded. A custom template's mere existence
does not establish that players can acquire it.

The comparison includes an ordinary-gem allowance and separates healer sustain. It checks tier sets with
both ordinary and zero-value hit/expertise weights. Set bonuses, meta effects, proc uptime, encounter
mechanics, class talents, NPCBot valuation and player performance are not simulated.

Late TBC equipment already overlaps some Wrath leveling and mana-heavy level-80 blues. The audit records
those comparisons; Wrath equipment is not changed. The progression checks do not establish zero Wrath
crossover. Before live rollout, spot-check tooltips and equipped stats for a normal/heroic item, each tier,
the eight outliers and custom items. Validate set bonuses, effects and player/NPCBot behavior in game.
No gameplay validation or live deployment is claimed by the temporary-table SQL tests.
