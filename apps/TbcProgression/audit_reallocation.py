#!/usr/bin/env python3
"""Validate the full frozen reallocation and publish every changed/held item."""

import argparse
import collections
import json
import math
import pathlib

import reallocate as model


def stat_text(stats):
    return ", ".join(f"{v} {model.legacy.LABELS.get(int(k), k)}" for k, v in stats.items() if v) or "None"


def audit(root, previous):
    read = lambda name: model.read(root, name)
    live = {r["entry"]: r for r in read("item_template.json")}
    before = {r["entry"]: r for r in read("before_items.json")}
    changes = {r["entry"]: r for r in read("after_items.json")}
    final = {**live, **changes}
    manifest = read("reallocation_manifest.json")
    lookup = {r["entry"]: r for r in manifest}
    rules = read("reallocation_model.json")
    assert len(lookup) == len(manifest)
    assert before.keys() == changes.keys()
    assert set(changes) == {r["entry"] for r in manifest if r["status"] == "change"}
    prior_ids = {r["entry"] for r in model.read(previous, "rebalance_manifest.json")
                 if r["status"] in ("change", "unchanged")}
    assert prior_ids <= lookup.keys(), sorted(prior_ids - lookup.keys())
    assert not (model.PROTECTED & changes.keys())
    naxx = {r["entry"]: r for r in read("naxx_benchmarks.json")}
    assert not (naxx.keys() & changes.keys())
    assert rules["ordinary_socket_units"] == 8 and rules["meta_socket_units"] == 12
    assert not rules["gem_grade_scaling"] and not rules["socket_bonuses_and_meta_effects"]
    rating_changes = []
    for ident, row in changes.items():
        old = before[ident]
        assert old == live[ident]
        edited = [k for k in old if row[k] != old[k]]
        assert edited and all(k.startswith(("stat_type", "stat_value")) for k in edited), ident
        assert row["RequiredLevel"] <= 70 and row["Quality"] in (3, 4), ident
        raw = model.legacy.raw_stats(row)
        baseline = {int(k): v for k, v in lookup[ident]["baseline_stats"].items()}
        existing = model.legacy.raw_stats(old)
        assert raw.get(7, 0) == existing.get(7, 0), (ident, "Stamina changed")
        assert all(v >= 0 for v in raw.values()), ident
        assert not set(raw).intersection((16, 17, 18, 19, 20, 21, 28, 29, 30)), ident
        used_types = [row[f"stat_type{j}"] for j in range(1, 11) if row[f"stat_value{j}"]]
        assert len(used_types) == len(set(used_types)), ident
        assert set(raw) <= set(existing) | set(baseline), (ident, "Invented stat type")
        for key in model.RATINGS:
            ceiling = math.ceil(max(existing.get(key, 0), baseline.get(key, 0)) * 1.10)
            assert raw.get(key, 0) <= ceiling, (ident, key, raw.get(key), ceiling)
            if raw.get(key, 0) != existing.get(key, 0):
                rating_changes.append({"entry": ident, "stat": key, "before": existing.get(key, 0),
                                       "after": raw.get(key, 0), "ceiling": ceiling})
        record = lookup[ident]
        if record["budget_target"] is not None:
            assert record["budget_after"] <= record["budget_target"] + .501, (ident, "Budget ceiling exceeded")

    comparisons, piece_checks = [], []
    for family in rules["families"]:
        sets = []
        for group in family["groups"]:
            totals = collections.Counter()
            for ident in group:
                totals.update(model.legacy.raw_stats(final[ident]))
            sets.append({"items": group, "stats": dict(totals),
                         "budget": sum(lookup[i]["budget_after"] for i in group)})
        assert sets[0]["budget"] < sets[1]["budget"] < sets[2]["budget"], family["sets"]
        for low, high in zip(family["groups"], family["groups"][1:]):
            a = {model.legacy.slot(live[i]): i for i in low}
            b = {model.legacy.slot(live[i]): i for i in high}
            for slot in model.legacy.CORE_SLOTS:
                first, last = lookup[a[slot]], lookup[b[slot]]
                growth = last["budget_after"] / first["budget_after"] - 1
                piece_checks.append({"before_entry": a[slot], "after_entry": b[slot],
                                     "allocation_growth_percent": round(growth * 100, 2)})
                assert .08 <= growth <= .25, (family["sets"], slot, growth, "Uneven adjacent tier allocation")
        comparisons.append({"sets": family["sets"], "role": family["role"], "totals": sets,
                            "growth_percent": [round((b["budget"] / a["budget"] - 1) * 100, 2)
                                               for a, b in zip(sets, sets[1:])]})

    # Verify the qualified Naxx transition floors used by the fit. Do not allow
    # a defensive item to become an offensive benchmark again.
    naxx_checks = []
    for family in rules["families"]:
        profile = family["role"]
        for ident in family["groups"][0]:
            row = final[ident]
            reference = model.naxx_reference(profile, row, list(naxx.values()), live)
            if reference is None:
                naxx_checks.append({"entry": ident, "reference": None,
                                    "note": "No matching offensive reference; no tank fallback"})
                continue
            ref_id = reference["entry"]
            ref_stats = {int(k): v for k, v in naxx[ref_id]["stats"].items()}
            assert not any(ref_stats.get(k, 0) for k in (12, 13, 14, 15, 48)), ref_id
            score = model.legacy.score(model.legacy.raw_stats(row), profile, row)
            growth = score / reference["power_score"] - 1
            assert growth >= .10 - .00001, (ident, ref_id, "T4 Naxx transition floor")
            naxx_checks.append({"entry": ident, "reference": ref_id,
                                "reference_power_score": reference["power_score"],
                                "t4_power_score": score, "power_growth_percent": round(growth * 100, 2)})

    chunk_counts = {chunk: {"reviewed": sum(r["chunk"] == chunk for r in manifest),
                            "changed": sum(r["chunk"] == chunk and bool(r["changes"]) for r in manifest)}
                    for chunk in model.CHUNKS}
    tank_checks = []
    for chain in ((654, 656, 673), (625, 628, 679)):
        totals = []
        for sid in chain:
            rows = [row for row in live.values() if row["entry"] < 40000 and row["itemset"] == sid
                    and model.legacy.slot(row) in model.legacy.CORE_SLOTS]
            assert len(rows) == 5, sid
            assert all(row == final[row["entry"]] for row in rows), sid
            totals.append({"set": sid, "stamina": sum(model.legacy.raw_stats(r).get(7, 0) for r in rows),
                           "armor": sum(r["armor"] for r in rows)})
        for key in ("stamina", "armor"):
            assert totals[0][key] < totals[1][key] < totals[2][key], (chain, key)
        tank_checks.append({"sets": list(chain), "totals": totals, "unchanged": True})
    trinkets = [r for r in manifest if r["slot"] == 12]
    custom = [r for r in manifest if r["custom"]]
    outliers = [r for r in manifest if r["changes"] and
                (abs(r["budget_after"] / max(r["budget_before"], 1) - 1) > .15
                 or (r["budget_target"] and r["budget_after"] < r["budget_target"] * .93))]
    validation = {"reviewed": len(manifest), "changed": len(changes), "chunks": chunk_counts,
                  "all_prior_candidates_covered": True, "unchanged_non_stat_columns": True,
                  "unchanged_stamina": True, "protected_vanilla_and_naxx": True,
                  "standard_ratings_only": True, "no_duplicate_raw_stats": True,
                  "all_final_budget_ceilings_pass": True, "rating_caps_pass": True,
                  "tier_families": len(comparisons), "same_slot_pairs": len(piece_checks),
                  "all_adjacent_tier_allocations_increase": True,
                  "all_adjacent_tier_allocation_gaps_between_8_and_25_percent": True,
                  "trinkets_reviewed": len(trinkets),
                  "trinkets_changed": sum(bool(r["changes"]) for r in trinkets),
                  "qualified_naxx_transition_floors_pass": True,
                  "naxx_reference_pairs": sum(r["reference"] is not None for r in naxx_checks),
                  "tank_stamina_and_armor_progression_pass": True,
                  "not_gameplay_validation": True}
    model.save(root, "reallocation_validation.json", validation)
    model.save(root, "tier_comparisons.json", comparisons)
    model.save(root, "piece_comparisons.json", piece_checks)
    model.save(root, "naxx_comparisons.json", naxx_checks)
    model.save(root, "rating_changes.json", rating_changes)
    model.save(root, "trinket_review.json", trinkets)
    model.save(root, "custom_review_final.json", custom)
    model.save(root, "outlier_review.json", outliers)
    model.save(root, "tank_review.json", tank_checks)
    lines = ["# TBC all-chunk reallocation", "", "SQL-only implementation; no persistent database writes.", "",
             "All socket allowances are fixed across TBC. Gem grade, socket bonuses and meta effects are excluded.",
             "These allocation units are design budgets, not simulated DPS or Blizzard's item-budget formula.", "",
             "## Coverage", "", "| Chunk | Reviewed | Changed |", "|---|---:|---:|"]
    for key, value in chunk_counts.items():
        lines.append(f"| {model.CHUNKS[key]} | {value['reviewed']} | {value['changed']} |")
    lines += ["", "## Tier sets", "", "| Set IDs | T4 → T5 budget | T5 → T6 budget |", "|---|---:|---:|"]
    for family in comparisons:
        lines.append(f"| {' / '.join(map(str, family['sets']))} | {family['growth_percent'][0]}% "
                     f"| {family['growth_percent'][1]}% |")
    lines += ["", "## Custom items", "", "| ID | Item | Result | Stats after |", "|---:|---|---|---|"]
    for item in custom:
        lines.append(f"| {item['entry']} | {item['name']} | {item['status']} | {stat_text(item['after_stats'])} |")
    for key, label in model.CHUNKS.items():
        lines += ["", "## " + label, "", "| ID | Item | Stage | Before | After |", "|---:|---|---|---|---|"]
        for item in manifest:
            if item["chunk"] == key and item["changes"]:
                lines.append(f"| {item['entry']} | {item['name']} | {item['tier']} "
                             f"| {stat_text(item['before_stats'])} | {stat_text(item['after_stats'])} |")
    lines += ["", "## Retained items and reasons", "", "| ID | Item | Reason |", "|---:|---|---|"]
    for item in manifest:
        if not item["changes"]:
            lines.append(f"| {item['entry']} | {item['name']} | {item['reason']} |")
    (root / "ALL_ITEMS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(validation, indent=2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("snapshot", type=pathlib.Path)
    cli.add_argument("previous", type=pathlib.Path)
    args = cli.parse_args()
    audit(args.snapshot, args.previous)
