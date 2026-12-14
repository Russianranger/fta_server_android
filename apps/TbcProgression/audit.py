#!/usr/bin/env python3
"""Check frozen proposal invariants and write a complete, human-readable report."""

import argparse
import collections
import json
import pathlib
import re

import rebalance as model


def stats_text(stats):
    return ", ".join(f"{value} {model.LABELS.get(int(key), key)}" for key, value in stats.items() if value)


def verify_stock_outliers(root, after):
    """Independently compare the eight fixes with full, unfiltered stock rows."""
    evidence = model.read(root, "outlier_stock_rows.json")
    stock = {r["entry"]: r for r in evidence["rows"]}
    assert stock.keys() == model.CORRECTIONS.keys(), "Stock evidence must cover all eight IDs"
    checks = []
    for ident, row in stock.items():
        expected = collections.Counter()
        for stat, value in model.raw_stats(row).items():
            expected[{18: 31, 30: 36}.get(stat, stat)] += value
        for index in range(1, 6):
            spell_id = row[f"spellid_{index}"]
            if not spell_id:
                continue
            assert row[f"spelltrigger_{index}"] == 1, (ident, spell_id)
            spell = evidence["item_effects"][str(spell_id)]
            values = collections.defaultdict(list)
            for effect in spell["effects"]:
                assert effect["effect"] == 6 and effect["aura"] in (13, 135, 85), (ident, spell_id)
                values[effect["aura"]].append(effect["value"])
            # A WotLK spell-power passive applies to both damage and healing.
            # Its two auras describe the same SP amount; do not add them together.
            if values[13] or values[135]:
                assert values[13] == values[135], (ident, spell_id)
                expected[45] += sum(values[13])
            expected[43] += sum(values[85])
        expected = {k: v for k, v in expected.items() if v}
        stock_stats = dict(expected)
        treatment = "Exact stock WotLK stats expressed as raw general stats"
        if ident in (37739, 37740):
            assert expected[36] == 227 and 45 not in expected, ident
            expected.update({36: 30, 45: 242})
            treatment = "Intentional haste-weapon rebalance; stock has 227 haste and no SP"
        assert expected == model.raw_stats(after[ident]), (ident, expected, model.raw_stats(after[ident]))
        checks.append({"entry": ident, "name": row["name"], "stock_stats": stock_stats,
                       "package_stats": expected, "treatment": treatment, "result": "PASS"})
    result = {"source_url": evidence["source_url"], "source_sha256": evidence["source_sha256"],
              "official_baseline_commit": evidence["official_baseline_commit"], "checks": checks}
    model.save(root, "outlier_baseline_validation.json", result)
    return result


def audit(root):
    read = lambda name: model.read(root, name)
    items = {r["entry"]: r for r in read("item_template.json")}
    before = {r["entry"]: r for r in read("before_items.json")}
    after = {r["entry"]: r for r in read("after_items.json")}
    manifest = read("rebalance_manifest.json")
    lookup = {r["entry"]: r for r in manifest}
    records = {r["entry"]: r for r in read("original_tbc.json") + read("custom_candidates.json")}
    protected = {22691, 37222} | {r["entry"] for r in read("naxx_benchmarks.json")}
    assert not protected.intersection(after)
    assert before.keys() == after.keys()
    assert len(after) == sum(r["status"] == "change" for r in manifest)
    stock_validation = verify_stock_outliers(root, after)
    for entry in manifest:
        if entry["status"] not in ("change", "unchanged"):
            continue
        row = after.get(entry["entry"], items[entry["entry"]])
        types = [row[f"stat_type{i}"] for i in range(1, 11) if row[f"stat_value{i}"]]
        assert len(types) == len(set(types)), (entry["entry"], "duplicate raw stat")
        assert not set(types).intersection((16, 17, 18, 19, 20, 21, 28, 29, 30)), entry["entry"]
    secondary_changes = []
    for ident, row in after.items():
        old = before[ident]
        assert old == items[ident]
        edits = {k for k in old if old[k] != row[k]}
        assert edits and all(re.fullmatch(r"stat_(?:type|value)\d+", k) for k in edits), ident
        assert (row["Quality"] in (3, 4) or ident in model.CORRECTIONS) and row["RequiredLevel"] <= 70, ident
        stats = model.raw_stats(row)
        old_stats = model.raw_stats(old)
        occupied = [row[f"stat_type{i}"] for i in range(1, 11) if row[f"stat_value{i}"]]
        assert len(occupied) == len(set(occupied)), (ident, "duplicate raw stat")
        assert not set(occupied).intersection((16, 17, 18, 19, 20, 21, 28, 29, 30)), ident
        if ident not in model.CORRECTIONS:
            for key in stats.keys() | old_stats.keys():
                assert stats.get(key, 0) >= old_stats.get(key, 0), (ident, key)
                if key not in (4, 7, 38, 39, 45):
                    assert stats.get(key, 0) == old_stats.get(key, 0), (ident, key)
        else:
            secondary_changes.append(ident)
    assert set(secondary_changes) == set(model.CORRECTIONS)

    chains = []
    for family in model.FAMILY_CHAINS:
        groups = [[r for r in records.values() if r["set"] == set_id and r["slot"] in model.CORE_SLOTS]
                  for set_id in family]
        assert all(len(g) == 5 for g in groups), family
        profile = lookup[groups[0][0]["entry"]]["role"]
        result = {"sets": family, "name": groups[0][0]["set_name"], "role": profile}
        for phase in ("before", "after"):
            for capped in (False, True):
                totals = []
                for group in groups:
                    total = 0
                    for record in group:
                        ident = record["entry"]
                        row = after.get(ident, items[ident]) if phase == "after" else items[ident]
                        total += model.score(model.effective(record, row, items[ident]), profile, row, capped)
                    totals.append(round(total, 3))
                result[phase + ("_capped" if capped else "")] = totals
                if phase == "after":
                    assert totals[0] < totals[1] < totals[2], (family, capped, totals)
        result["gaps_percent"] = [round(100 * (b / a - 1), 2)
                                  for a, b in zip(result["after"], result["after"][1:])]
        result["capped_gaps_percent"] = [round(100 * (b / a - 1), 2)
                                         for a, b in zip(result["after_capped"], result["after_capped"][1:])]
        chains.append(result)

    wrath = []
    for ident in (35584, 35632, 36973, 36991, 37222, 37258, 37641, 37753, 37851):
        row = items[ident]
        wrath.append({"entry": ident, "name": row["name"], "level": row["RequiredLevel"],
                      "score": round(model.score(model.raw_stats(row), "caster", row), 3)})
    customs = [r for r in manifest if r.get("custom") and r["status"] in ("change", "unchanged")]
    summary = read("rebalance_summary.json")
    report = {"invariants": "PASS", "changed": len(after), "full_set_comparisons": chains,
              "stock_outlier_checks": len(stock_validation["checks"]),
              "eligible_duplicate_or_split_rating_items": 0,
              "explicit_outlier_ids": sorted(model.CORRECTIONS), "wrath_caster_chest_reference": wrath,
              "custom_counts": dict(collections.Counter(r["status"] for r in customs)),
              "exclusion_reasons": dict(collections.Counter(r["reason"] for r in manifest
                                                             if r["status"] == "excluded"))}
    model.save(root, "balance_validation.json", report)
    lines = ["# TBC equipment progression — final report", "",
             f"{len(after):,} items change; {summary['outcomes']['unchanged']:,} eligible items remain unchanged.",
             "The SQL has not been applied to the persistent database. The archive contains rollback and verification.",
             "", "## Scope and method", "",
             "Original TBC rare/epic equipment at item level 100+, plus implemented custom level 61–70 equipment.",
             "Includes dungeon rares/epics, heroics, crafting, reputation, raids, catch-up sources and PvP peers.",
             "The report covers all equipment slots; weapons/effect-dominated items are reviewed but generally held.",
             "Only raw stat columns change. Effects, damage, armor, sockets, item levels and quality are preserved.",
             "Existing Strength/AP/SP provides progression; secondary ratings do not receive general uplift.",
             "Comparison scores are a balancing heuristic, not predicted damage or healing.",
             "", "| Allocation tier | Changed items |", "|---|---:|"]
    for tier, count in summary["changed_tiers"].items():
        lines.append(f"| {tier} | {count} |")
    lines += ["", "Tank Stamina: normal 1%, heroic 1.5%, T4 2%, T5 2.5%, T6 3%, Sunwell 3.5%; minimum +1.",
              "Warbringer chest: 48→49; Destroyer: 57→58; Onslaught: 69→71; Agony's Aversion: 78→81.",
              "", "## Outlier IDs", "", "| ID | Name | Before → after / reason |", "|---:|---|---|"]
    for ident, reason in model.CORRECTION_REASONS.items():
        entry = lookup[ident]
        lines.append(f"| {ident} | {entry['name']} | {reason} |")
    lines += ["", "37739/37740 really had 227 haste in the stock baseline. This is an intentional rebudget:",
              "30 haste +242 SP =266 SP-equivalent in this model, comparable to season-4 caster weapons.",
              "Their damage and existing effects are unchanged.",
              "All eight IDs are present in the combined apply SQL. The first six match stock 3.3.5a stat totals.",
              "The audit compares full stock rows, including quest rewards with RequiredLevel=0, and converts",
              "stock passive SP/MP5 to raw stats without adding healing and spell-damage auras together.",
              f"Stock database: {stock_validation['source_url']}",
              "See outlier_baseline_validation.json for each stock value and its final package value.",
              "", "## Five-piece tier-family checks", "",
              "Same head/shoulder/chest/leg/glove slots and ordinary gem allowance for every tier.",
              "Capped checks give hit/expertise zero value to expose dependence on those ratings.",
              "Set bonuses and meta/proc effects are preserved but not simulated.", "",
              "| Family | T4 | T5 | T6 | T4→T5 | T5→T6 | Capped gaps |", "|---|---:|---:|---:|---:|---:|---|"]
    for row in chains:
        a, b, c = row["after"]
        x, y = row["gaps_percent"]
        lines.append(f"| {row['name']} | {a:.1f} | {b:.1f} | {c:.1f} | {x}% | {y}% | "
                     + ", ".join(f"{v}%" for v in row["capped_gaps_percent"]) + " |")
    lines += ["", "These family gaps are preserved without forcing every individual drop above every lower-tier item.",
              "Nine weak-primary items use a reviewed 2.5x native-primary cap; no unused budget spills into ratings:",
              ", ".join(str(r["entry"]) for r in read("allocation_exceptions.json")) + ".",
              "Their niche sustain/secondary allocations can leave them below the target band.",
              "", "## Custom equipment", "", "| ID | Name | Result |", "|---:|---|---|"]
    for entry in customs:
        delta = "; ".join(f"{model.LABELS.get(int(k), k)} {entry['before_stats'].get(k, 0)}→{v}"
                          for k, v in entry["after_stats"].items() if v != entry["before_stats"].get(k, 0))
        lines.append(f"| {entry['entry']} | {entry['name']} | {delta or 'Held — already adequate/effect budget'} |")
    lines += ["", "## Exclusions and limitations", "",
              "Corrupted Ashbringer and all Vanilla/Naxx benchmark items remain untouched. Wrath is outside scope.",
              "Custom clones without acquisition evidence, green random-suffix items, placeholders and original",
              "equipment below item level 100 are excluded. Source evidence and reasons are in the manifest.", "",
              "| Reason | Templates |", "|---|---:|"]
    for reason, count in report["exclusion_reasons"].items():
        lines.append(f"| {reason} | {count} |")
    lines += ["", "Late TBC already overlaps some Wrath blues; this package does not eliminate that crossover.",
              "For reference, these unchanged Wrath caster chests have the following comparison budgets:", "",
              "| ID | Name | Required level | Score |", "|---:|---|---:|---:|"]
    for row in wrath:
        lines.append(f"| {row['entry']} | {row['name']} | {row['level']} | {row['score']} |")
    for ident in (29077, 30196, 31057, 34364):
        entry = lookup[ident]
        lines.append(f"\nTBC comparator {ident}, {entry['name']}: {entry['score_before']}→{entry['score_after']}.")
    lines += ["", "No in-game validation has been performed. Actual DPS/healing, talents, set bonuses, proc uptime,",
              "player choices and NPCBot equipment evaluation remain runtime checks. No C++ build is required.",
              "The MySQL test checks apply, rerun, rollback, partial states and drift guards on temporary copies.",
              "Repository linters also report existing baseline issues and SQL parser false positives for valid",
              "multiline statements/built-in functions; the exact generated SQL is validated by MySQL 8.4.",
              "", "## Every changed item", "", "| ID | Name | Tier | Before | After |", "|---:|---|---|---|---|"]
    for entry in manifest:
        if entry["status"] == "change":
            lines.append(f"| {entry['entry']} | {entry['name']} | {entry['tier']} | "
                         f"{stats_text(entry['before_stats'])} | {stats_text(entry['after_stats'])} |")
    (root / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in report.items() if k != "full_set_comparisons"}, indent=2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("snapshot", type=pathlib.Path)
    audit(cli.parse_args().snapshot)
