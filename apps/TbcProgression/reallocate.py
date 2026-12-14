#!/usr/bin/env python3
"""Replace the earlier allocation with bounded, jointly fitted TBC tier curves.

Offline only. Inputs are an explicit current capture and the previous package.
Allocation units are transparent design weights, not simulated DPS or official
Blizzard item points. Existing socket counts get the same allowance at every tier.
"""

import argparse
import collections
import copy
import json
import math
import pathlib
import re
import statistics

import rebalance as legacy


RATINGS = (31, 32, 36, 37, 44)
POWER = (3, 4, 38, 39, 45)
CHUNKS = {
    "01_warrior_sets": "Warrior DPS sets and Sunwell extensions",
    "02_physical_armor": "Other physical armor and accessories",
    "03_caster_armor": "Caster armor and accessories",
    "04_healing_armor": "Healing armor and accessories",
    "05_tank_armor": "Tank armor and shields",
    "06_weapons_trinkets": "Weapons, trinkets and relics",
    "07_pvp": "PvP season peers",
    "08_mixed_roles": "Mixed-role equipment",
}
STAGE_POSITION = {"leveling": -2.0, "normal": -1.5, "heroic": -1.0,
                  "heroic_epic": -.5, "t4": 0, "t5": 1, "t6": 2, "sunwell": 2.62}
PROTECTED = {22691, 420794, 420374, 32837, 32838, 34334} | set(legacy.CORRECTIONS)
NAXX_HEALER_SETS = {521, 525, 527, 528}


def read(root, name):
    return json.loads((root / name).read_text(encoding="utf-8-sig"))


def save(root, name, value):
    (root / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def quantile(values, fraction=.5):
    values = sorted(values)
    if not values:
        return None
    index = fraction * (len(values) - 1)
    lo = math.floor(index)
    return values[lo] + (values[math.ceil(index)] - values[lo]) * (index - lo)


def weights(profile):
    values = {key: 1.0 for key in RATINGS}
    if profile in ("caster", "healer"):
        values[45] = 8 / 9
        # These preserved sustain stats consume part of a healer's allocation.
        if profile == "healer":
            values.update({5: .5, 6: .5, 43: 2})
    else:
        values.update({3: 1, 4: 1, 38: .5, 39: .5})
        if profile == "hybrid":
            values[45] = 8 / 9
    return values


def sockets(row):
    return sum(12 if row[f"socketColor_{j}"] == 1 else 8 if row[f"socketColor_{j}"] else 0
               for j in range(1, 4))


def ordinary_sockets(row):
    return sum(8 for j in range(1, 4) if row[f"socketColor_{j}"] not in (0, 1))


def budget(stats, profile, row):
    return sum(value * weights(profile).get(key, 0) for key, value in stats.items()) + sockets(row)


def primary_keys(profile, stats):
    if profile in ("caster", "healer"):
        return [45] if stats.get(45, 0) > 0 else []
    if profile == "strength":
        return [4] if stats.get(4, 0) > 0 else [38] if stats.get(38, 0) > 0 else []
    return [key for key in POWER if stats.get(key, 0) > 0 and key in weights(profile)]


def chunk(row, profile):
    if legacy.is_pvp(row):
        return "07_pvp"
    if row["class"] == 2 or legacy.slot(row) in (12, 18, 26, 28):
        return "06_weapons_trinkets"
    if row["itemset"] in (655, 657, 672):
        return "01_warrior_sets"
    return {"strength": "02_physical_armor", "agility": "02_physical_armor",
            "ranged": "02_physical_armor", "feral": "02_physical_armor",
            "caster": "03_caster_armor", "healer": "04_healing_armor",
            "tank": "05_tank_armor"}.get(profile, "08_mixed_roles")


def naxx_reference(profile, row, references, live):
    """Choose an actually wearable, role-compatible ordinary Naxx reference."""
    pool = []
    for ref in references:
        stats = {int(k): v for k, v in ref["stats"].items()}
        source = live[ref["entry"]]
        if (ref["slot"] != legacy.slot(row) or ref["quality"] != 4 or ref["effects"]
                or ref["subclass"] != row["subclass"]):
            continue
        if (row["AllowableClass"] > 0 and source["AllowableClass"] > 0
                and not row["AllowableClass"] & source["AllowableClass"]):
            continue
        if any(stats.get(k, 0) for k in (12, 13, 14, 15, 48)):
            continue
        if profile in ("caster", "healer"):
            if not stats.get(45) or (profile == "caster" and ref["set"] in NAXX_HEALER_SETS):
                continue
            if profile == "healer" and ref["set"] not in NAXX_HEALER_SETS:
                continue
        elif stats.get(45) or not any(stats.get(k) for k in (3, 4, 38, 39)):
            continue
        pool.append((legacy.score(stats, profile, source), ref["entry"]))
    if not pool:
        return None
    pool.sort()
    value, ident = pool[round(.75 * (len(pool) - 1))]
    return {"entry": ident, "power_score": value}


def fit_family(chain, members, live, baseline, effective):
    groups = [[i for i in members if live[i]["itemset"] == sid and legacy.slot(live[i]) in legacy.CORE_SLOTS
               and i < 40000] for sid in chain]
    assert all(len(group) == 5 for group in groups), chain
    profile = members[groups[0][0]]["role"]
    raw = [sum(budget(effective(i, baseline[i]), profile, baseline[i]) for i in group) for group in groups]
    current = [sum(budget(effective(i, live[i]), profile, live[i]) for i in group) for group in groups]
    slot_shares = {}
    power_shares = {}
    primary_totals = []
    for group in groups:
        total = 0
        for ident in group:
            stats = legacy.raw_stats(live[ident])
            keys = primary_keys(profile, stats)
            total += sum(stats[k] * weights(profile)[k] for k in keys) + ordinary_sockets(live[ident])
        primary_totals.append(total)
    for slot in legacy.CORE_SLOTS:
        bs, ps = [], []
        for group, total in zip(groups, raw):
            ident = next(i for i in group if legacy.slot(live[i]) == slot)
            row = baseline[ident]
            stats = legacy.raw_stats(row)
            bs.append(budget(effective(ident, row), profile, row) / total)
            pool = sum(sum(legacy.raw_stats(baseline[i]).get(k, 0) * weights(profile)[k]
                           for k in primary_keys(profile, legacy.raw_stats(baseline[i])))
                       + ordinary_sockets(baseline[i]) for i in group)
            ps.append((sum(stats[k] * weights(profile)[k] for k in primary_keys(profile, stats))
                       + ordinary_sockets(row)) / pool)
        slot_shares[slot] = statistics.median(bs)
        power_shares[slot] = statistics.median(ps)
    slot_shares = {k: v / sum(slot_shares.values()) for k, v in slot_shares.items()}
    power_shares = {k: v / sum(power_shares.values()) for k, v in power_shares.items()}
    # Preserve the installed endpoints. Replace the middle with their geometric
    # midpoint and distribute every tier over the same empirically derived slots.
    # This creates a bounded fit without another higher-tier catch-up multiplier.
    assert current[2] > current[0], (chain, current)
    step = math.sqrt(current[2] / current[0])
    power_step = math.sqrt(primary_totals[2] / primary_totals[0])
    return {"sets": list(chain), "role": profile, "subclass": live[groups[0][0]]["subclass"],
            "groups": groups, "baseline_budgets": raw, "installed_budgets": current,
            "target_budgets": [current[0], math.sqrt(current[0] * current[2]), current[2]],
            "step": step, "primary_start": primary_totals[0], "primary_step": power_step,
            "installed_primary": primary_totals,
            "slot_shares": slot_shares, "primary_shares": power_shares}


def redistribute(row, stats, profile, target, primary_target, existing):
    """Fill one absolute budget, respecting native stat identities and rating caps."""
    result = copy.deepcopy(row)
    raw = legacy.raw_stats(row)
    cost = weights(profile)
    keys = primary_keys(profile, raw)
    ratings = [k for k in RATINGS if raw.get(k, 0) > 0]
    editable = keys + ratings
    if not editable:
        return result, "No editable native offensive baseline"
    fixed = budget(stats, profile, row) - sum(raw[k] * cost[k] for k in editable)
    available = max(0, target - fixed)
    primary = sum(raw[k] * cost[k] for k in keys)
    secondary = sum(raw[k] * cost[k] for k in ratings)
    if not keys:
        # Rating-only trinkets are included, but never use the whole armor curve
        # to inflate a single crit/haste/hit stat.
        for key in ratings:
            value = min(legacy.rounded(raw[key] * available / max(secondary, 1)),
                        math.ceil(max(raw[key], existing.get(key, 0)) * 1.10))
            legacy.replace_stat(result, key, max(1, value))
        while fixed + sum(legacy.raw_stats(result)[k] * cost[k] for k in ratings) > target + .5:
            candidates = [k for k in ratings if legacy.raw_stats(result)[k] > 1]
            if not candidates:
                break
            key = max(candidates, key=lambda k: legacy.raw_stats(result)[k])
            legacy.replace_stat(result, key, legacy.raw_stats(result)[key] - 1)
        return result, "Native rating-only allocation; each rating capped at 110% of the existing/baseline value"
    desired_primary = min(available, max(0, primary_target))
    wanted_secondary = max(0, available - desired_primary)
    allocated = 0
    for key in ratings:
        value = legacy.rounded(raw[key] * wanted_secondary / max(secondary, 1))
        cap = math.ceil(max(raw[key], existing.get(key, 0)) * 1.10)
        # Keep the stat present, without forcing the old amount to remain a floor.
        value = max(1, min(cap, value))
        legacy.replace_stat(result, key, value)
        allocated += value * cost[key]
    available_primary = max(0, available - allocated)
    # An unusual item with almost no native power must not acquire a huge primary
    # stat simply because its sustain/effect is outside this allocation model.
    existing_primary = sum(existing.get(k, 0) * cost[k] for k in keys)
    primary_cap = max(primary * 1.75, existing_primary * 1.25, primary + 12)
    # Resolve the remaining allocation through the native primary pool, subject
    # to BOTH the item ceiling and a bounded native/current primary cap. A cap
    # never authorizes extra allocation beyond the item's fitted target.
    available_primary = min(available_primary, primary_cap)
    for key in keys:
        legacy.replace_stat(result, key, max(1, legacy.rounded(raw[key] * available_primary / primary)))
    # Final enforcement happens AFTER all distribution and rounding, never before
    # a later set-gap multiplier. At most half one allocation unit is tolerated.
    updated = dict(stats)
    result_raw = legacy.raw_stats(result)
    for key in raw.keys() | result_raw.keys():
        updated[key] = stats.get(key, 0) - raw.get(key, 0) + result_raw.get(key, 0)
    for _ in range(30):
        if budget(updated, profile, result) <= target + .5:
            break
        candidates = [k for k in keys + ratings if legacy.raw_stats(result).get(k, 0) > 1]
        if not candidates:
            break
        key = max(candidates, key=lambda k: updated[k] * cost[k])
        updated[key] -= 1
        legacy.replace_stat(result, key, legacy.raw_stats(result)[key] - 1)
    return result, "Absolute slot budget; native stat identities retained; secondary caps enforced"


def fit_transition(family, live, baseline, effective, references):
    """Fit Naxx floors and the adjacent tiers together, retaining the T6 ceiling."""
    profile = family["role"]
    by_slot = [{legacy.slot(live[i]): i for i in group} for group in family["groups"]]
    targets, primary_targets, adjustments = {}, {}, []
    for slot in legacy.CORE_SLOTS:
        ids = [group[slot] for group in by_slot]
        budgets = [family["target_budgets"][j] * family["slot_shares"][slot] for j in range(3)]
        powers = [family["primary_start"] * family["primary_step"] ** j * family["primary_shares"][slot]
                  - ordinary_sockets(live[ids[j]]) for j in range(3)]
        ident = ids[0]
        row = baseline[ident]
        ref = naxx_reference(profile, row, references, live)
        initial = budgets[0]
        if ref:
            required = ref["power_score"] * 1.10
            for _ in range(5):
                proposed, _ = redistribute(row, effective(ident, row), profile, budgets[0], powers[0],
                                           legacy.raw_stats(live[ident]))
                score = legacy.score(effective(ident, proposed), profile, proposed)
                if score >= required:
                    break
                raw = legacy.raw_stats(row)
                keys = primary_keys(profile, raw)
                units = sum(raw[k] * weights(profile)[k] for k in keys)
                contribution = sum(raw[k] * legacy.WEIGHTS[profile].get(k, 0) for k in keys)
                assert units and contribution, (ident, "No safe native primary for Naxx transition")
                extra = (required - score + 1) / (contribution / units)
                budgets[0] += extra
                powers[0] += extra
            else:
                raise AssertionError((ident, "Naxx floor could not fit native stat caps"))
            if budgets[0] > initial + .01:
                adjustments.append({"entry": ident, "reference": ref["entry"],
                                    "added_allocation_units": round(budgets[0] - initial, 4),
                                    "required_power_score": round(required, 4)})
        assert budgets[0] * 1.10 < budgets[2], (ids, "Naxx transition collides with T6 ceiling")
        budgets[1] = math.sqrt(budgets[0] * budgets[2])
        powers[1] = (math.sqrt((powers[0] + ordinary_sockets(live[ids[0]]))
                              * (powers[2] + ordinary_sockets(live[ids[2]])))
                     - ordinary_sockets(live[ids[1]]))
        targets[slot], primary_targets[slot] = budgets, powers
    family["slot_targets"] = targets
    family["primary_slot_targets"] = primary_targets
    family["naxx_transition_adjustments"] = adjustments
    family["target_budgets"] = [sum(values[j] for values in targets.values()) for j in range(3)]
    family["step"] = math.sqrt(family["target_budgets"][2] / family["target_budgets"][0])


def generate(root, previous):
    live = {r["entry"]: r for r in read(root, "item_template.json")}
    prior = {r["entry"]: r for r in read(previous, "item_template.json")}
    prior_after = {r["entry"]: r for r in read(previous, "after_items.json")}
    old_manifest = {r["entry"]: r for r in read(previous, "rebalance_manifest.json")}
    decoded = {r["entry"]: r for r in read(root, "decoded_items.json")}
    original = {r["entry"]: r for r in read(root, "original_tbc.json")}
    for ident in legacy.CORRECTIONS:
        if ident in decoded:
            original.setdefault(ident, decoded[ident])
    custom = {r["entry"]: r for r in read(root, "custom_candidates.json")}
    maps = read(root, "map_names.json")
    members, baseline, exclusions = {}, {}, []
    for ident, rec in sorted({**original, **custom}.items()):
        row = live[ident]
        old = old_manifest.get(ident, {})
        if old.get("status") not in ("change", "unchanged"):
            if row["Quality"] != 5:
                exclusions.append({"entry": ident, "name": row["name"],
                                   "reason": old.get("reason", "Outside verified earlier scope")})
                continue
            if not rec["acquisition"] or any(maps.get(str(s["map"]), {}).get("expansion") == 2
                                             for s in rec["acquisition"]):
                exclusions.append({"entry": ident, "name": row["name"],
                                   "reason": "Legendary without a verified TBC source"})
                continue
        if ((row["Quality"] not in (3, 4, 5) and ident not in legacy.CORRECTIONS)
                or ident == 22691 or row["RequiredLevel"] > 70):
            continue
        base = copy.deepcopy(row)
        expected = prior_after.get(ident, prior.get(ident))
        drift = expected is not None and row != expected
        if ident in prior and not drift and ident not in PROTECTED:
            for j in range(1, 11):
                for kind in ("type", "value"):
                    base[f"stat_{kind}{j}"] = prior[ident][f"stat_{kind}{j}"]
            if legacy.raw_stats(row).get(7):
                legacy.replace_stat(base, 7, legacy.raw_stats(row)[7])
        profile = legacy.role(rec, base)
        if profile == "other" and any(legacy.raw_stats(base).get(k, 0) for k in RATINGS):
            profile = "rating"
        tier, reason = legacy.stage(rec, row)
        if old.get("tier"):
            tier, reason = old["tier"], old["tier_reason"]
        if tier == "heroic" and row["Quality"] >= 4:
            tier = "heroic_epic"
        quest_level = max((s.get("quest_level", 0) for s in rec["acquisition"]), default=0)
        if tier == "leveling" and (row["RequiredLevel"] >= 70 or quest_level >= 70):
            tier, reason = "normal", "Level-70 reward/access requirement"
        if 29279 <= ident <= 29294 and "Violet Signet" in row["name"]:
            tier, reason = "t4", "Violet Eye reputation progression tied to Karazhan"
        if ident in (420374, 420794, 34334):
            tier = "sunwell"
        members[ident] = {"entry": ident, "name": row["name"], "role": profile, "tier": tier,
                          "tier_reason": reason, "chunk": chunk(row, profile),
                          "custom": ident in custom and ident not in (37739, 37740),
                          "slot": legacy.slot(row), "ilvl": row["ItemLevel"], "quality": row["Quality"],
                          "sources": rec["acquisition"][:6] or old.get("sources", []),
                          "effects": rec["effects"], "baseline_drift": drift}
        baseline[ident] = base

    def effective(ident, row):
        raw_live, raw_new = legacy.raw_stats(live[ident]), legacy.raw_stats(row)
        values = collections.Counter({int(k): v for k, v in decoded[ident]["stats"].items()})
        for key, value in raw_live.items():
            values[key] -= value
        values.update(raw_new)
        return {k: v for k, v in values.items() if v}

    families = [fit_family(chain, members, live, baseline, effective) for chain in legacy.FAMILY_CHAINS]
    for family in families:
        fit_transition(family, live, baseline, effective, read(root, "naxx_benchmarks.json"))
    set_families = {sid: family for family in families for sid in family["sets"]}

    def family_for(ident):
        row, member = live[ident], members[ident]
        if row["itemset"] in set_families:
            return set_families[row["itemset"]]
        matches = [f for f in families if f["role"] == member["role"]]
        armor = [f for f in matches if f["subclass"] == row["subclass"]] if row["class"] == 4 else []
        matches = armor or matches
        if member["role"] == "strength" and matches:
            wanted = 626 if row["AllowableClass"] == 2 or legacy.raw_stats(row).get(5, 0) else 655
            return next((f for f in matches if f["sets"][0] == wanted), matches[0])
        if not matches:
            return None
        # Shared armor/accessories use the middle family rather than the strongest.
        return sorted(matches, key=lambda f: f["target_budgets"][0])[len(matches) // 2]

    peers = collections.defaultdict(list)
    for ident, member in members.items():
        row = live[ident]
        if member["chunk"] not in ("06_weapons_trinkets", "07_pvp") and not member["effects"]:
            key = (member["role"], member["slot"], row["subclass"], member["tier"], row["Quality"])
            peers[key].append(budget(effective(ident, row), member["role"], row))
    pvp_groups = collections.defaultdict(dict)
    ambiguous_pvp = set()
    for ident, member in members.items():
        row = live[ident]
        match = re.fullmatch(r"(Merciless |Vengeful |Brutal )?Gladiator's (.+)", row["name"])
        if not match or row["Quality"] != 4:
            continue
        season = {None: 0, "Merciless ": 1, "Vengeful ": 2, "Brutal ": 3}[match[1]]
        key = (match[2], row["class"], row["subclass"], legacy.slot(row))
        if season in pvp_groups[key]:
            ambiguous_pvp.add(key)
        pvp_groups[key][season] = ident
    pvp_targets = {}
    for key, group in pvp_groups.items():
        if key in ambiguous_pvp or set(group) != {0, 1, 2, 3}:
            continue
        first, last = group[0], group[3]
        profile = members[first]["role"]
        if profile in ("tank", "other"):
            continue
        lo = budget(effective(first, live[first]), profile, live[first])
        hi = budget(effective(last, live[last]), profile, live[last])
        if lo <= 0 or hi <= lo:
            continue
        for season, ident in group.items():
            pvp_targets[ident] = lo * (hi / lo) ** (season / 3)
    changed, manifest = {}, []
    for ident, member in members.items():
        row, base = live[ident], baseline[ident]
        profile, tier = member["role"], member["tier"]
        family = family_for(ident)
        values = effective(ident, base)
        before_values = effective(ident, row)
        current_raw = legacy.raw_stats(row)
        before_budget = budget(before_values, profile, row)
        base_budget = budget(values, profile, base)
        result, reason = copy.deepcopy(row), "Reviewed; retain current allocation"
        target = primary_target = None
        if ident in PROTECTED or row["Quality"] == 5:
            reason = "Explicit reviewed exception: retain prior correction or legendary allocation and effects"
        elif profile == "tank":
            reason = "Retain already-applied small tank Stamina adjustment; do not stack a second increase"
        elif member["baseline_drift"]:
            reason = "Preserve independently changed current item; list for explicit review"
        elif profile == "other":
            reason = "No native baseline suitable for a numeric allocation; existing effects retained"
        elif member["chunk"] == "07_pvp":
            if ident in pvp_targets:
                target = pvp_targets[ident]
                raw = legacy.raw_stats(row)
                primary_target = sum(raw[k] * weights(profile)[k] for k in primary_keys(profile, raw))
                primary_target *= target / max(before_budget, 1)
                result, _ = redistribute(row, before_values, profile, target, primary_target, current_raw)
                reason = "Matched S1–S4 item family; geometric middle seasons; endpoints and resilience retained"
            else:
                reason = "Retain PvP tradeoff; no unambiguous complete S1–S4 item family"
        elif member["chunk"] == "06_weapons_trinkets":
            # Only native permanent stats are eligible. Proc/use values and weapon
            # damage are deliberately outside this adjustment and remain intact.
            raw = legacy.raw_stats(base)
            offensive = sum(v * weights(profile).get(k, 0) for k, v in raw.items())
            if offensive:
                index = min(2, max(0, round(STAGE_POSITION[tier])))
                comparable = [family] if family else families
                factor = statistics.median(f["target_budgets"][index] / f["baseline_budgets"][index]
                                           for f in comparable)
                factor = min(1.15, max(1, factor))
                target = base_budget + offensive * (factor - 1)
                primary_target = sum(raw[k] * weights(profile)[k] for k in primary_keys(profile, raw)) * factor
                result, _ = redistribute(base, values, profile, target, primary_target, current_raw)
                reason = ("Permanent native baseline only; role-derived uplift capped at 15%; "
                          "damage and effects retained")
            else:
                reason = "Effect-only item or no usable native baseline; no invented stats"
        elif family:
            position = STAGE_POSITION[tier]
            slot = member["slot"]
            if row["itemset"] in set_families and slot in legacy.CORE_SLOTS:
                index = family["sets"].index(row["itemset"])
                target = family["slot_targets"][slot][index]
                primary_target = max(0, family["primary_slot_targets"][slot][index])
                result, reason = redistribute(base, values, profile, target, primary_target, current_raw)
            elif member["effects"]:
                reason = "Effect-bearing armor: preserve allocation; do not compensate for unpriced effects"
            else:
                index = min(2, max(0, round(position)))
                ratio = family["target_budgets"][index] / family["installed_budgets"][index]
                target = before_budget * ratio
                key = (profile, slot, row["subclass"], tier, row["Quality"])
                sample = peers.get(key, [])
                if len(sample) >= 5:
                    # Only trim large within-tier outliers. Low-offense items may
                    # deliberately spend their budget on stamina or other utility.
                    ceiling = quantile(sample, .75) * 1.15
                    target = max(before_budget * .85, min(target, ceiling))
                raw = legacy.raw_stats(row)
                primary_target = sum(raw[k] * weights(profile)[k] for k in primary_keys(profile, raw))
                primary_ratio = ((family["primary_start"] * family["primary_step"] ** index)
                                 / family["installed_primary"][index])
                primary_target *= primary_ratio * min(1, target / max(before_budget, 1))
                result, _ = redistribute(row, before_values, profile, target, primary_target, current_raw)
                reason = ("Peer-tier correction; preserve allocation identity; bounded outlier trim "
                          "without low-stat compensation")
        elif profile == "hybrid":
            target = before_budget
            raw = legacy.raw_stats(row)
            primary_target = sum(raw[k] * weights(profile)[k] for k in primary_keys(profile, raw))
            result, _ = redistribute(row, before_values, profile, target, primary_target, current_raw)
            reason = "Reviewed mixed native stats; retain current allocation without inventing a specialization"
        edits = {key: [row[key], result[key]] for key in row if row[key] != result[key]}
        assert all(key.startswith(("stat_type", "stat_value")) for key in edits), (ident, edits)
        after_values = effective(ident, result)
        entry = {**member, "status": "change" if edits else "unchanged", "reason": reason,
                 "before_stats": current_raw, "baseline_stats": legacy.raw_stats(base),
                 "after_stats": legacy.raw_stats(result), "budget_before": round(before_budget, 4),
                 "budget_after": round(budget(after_values, profile, result), 4),
                 "budget_target": round(target, 4) if target is not None else None,
                 "primary_target": round(primary_target, 4) if primary_target is not None else None,
                 "changes": edits}
        manifest.append(entry)
        if edits:
            changed[ident] = result
    save(root, "before_items.json", [live[i] for i in sorted(changed)])
    save(root, "after_items.json", [changed[i] for i in sorted(changed)])
    save(root, "reallocation_manifest.json", manifest)
    save(root, "reallocation_excluded.json", exclusions)
    save(root, "reallocation_model.json", {"families": families, "stage_positions": STAGE_POSITION,
         "ordinary_socket_units": 8, "meta_socket_units": 12, "gem_grade_scaling": False,
         "socket_bonuses_and_meta_effects": False, "rating_cap": "110% of existing/baseline native rating",
         "source": "Installed T6 ceilings; qualified Naxx T4 floors; geometric per-slot T5; median baseline shares",
         "units_are_not_dps": True})
    print(json.dumps({"reviewed": len(manifest), "changed": len(changed),
                      "chunks": dict(collections.Counter(r["chunk"] for r in manifest if r["changes"])),
                      "drift": [r["entry"] for r in manifest if r["baseline_drift"]]}, indent=2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("snapshot", type=pathlib.Path)
    cli.add_argument("previous", type=pathlib.Path)
    args = cli.parse_args()
    generate(args.snapshot, args.previous)
