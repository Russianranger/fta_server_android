#!/usr/bin/env python3
"""Build an explicit-ID TBC equipment proposal from a frozen, read-only export.

The score is a documented item comparison budget, never a DPS simulation. This
program does not connect to, or modify, any database. See README.md for inputs.
"""

import argparse
import collections
import copy
import json
import math
import pathlib
import re
import statistics


CORE_SLOTS = (1, 3, 5, 7, 10)
ARMOR_SLOTS = (1, 3, 5, 6, 7, 8, 9, 10)
LABELS = {3: "Agility", 4: "Strength", 5: "Intellect", 6: "Spirit", 7: "Stamina",
          12: "Defense", 13: "Dodge", 14: "Parry", 15: "Block rating", 31: "Hit", 32: "Crit",
          35: "Resilience", 36: "Haste", 37: "Expertise", 38: "AP", 39: "Ranged AP",
          43: "MP5", 44: "Armor penetration", 45: "SP", 48: "Block value"}
# Deliberately transparent comparison weights. Healing includes a modest sustain
# allowance; stamina never counts as throughput. These are not Blizzard formulas.
WEIGHTS = {
    "caster": {45: 1, 31: .85, 32: .65, 36: .8},
    "healer": {45: 1, 32: .5, 36: .8, 5: .15, 6: .15, 43: 1},
    "strength": {4: 2, 3: .7, 38: 1, 31: 1.3, 32: 1.1, 36: 1, 37: 1.4, 44: .8},
    "agility": {4: 1, 3: 1.7, 38: 1, 31: 1.3, 32: 1.1, 36: 1, 37: 1.4, 44: .8},
    "ranged": {3: 1.7, 38: 1, 39: 1, 31: 1.3, 32: 1.1, 36: 1, 44: .8},
    "feral": {4: 2, 3: 1.7, 38: 1, 31: 1.3, 32: 1.1, 36: 1, 37: 1.4, 44: .8},
    "hybrid": {4: 1, 3: .85, 38: .5, 45: 1, 31: .85, 32: .65, 36: .8},
}
# low, center, high. Bands describe comparison budgets, not damage percentages.
BANDS = {"normal": (1, 1.05, 1.08), "heroic": (1.10, 1.15, 1.18),
         "t4": (1.22, 1.25, 1.30), "t5": (1.40, 1.45, 1.48),
         "t6": (1.60, 1.65, 1.70), "sunwell": (1.80, 1.85, 1.90)}
STAMINA = {"leveling": .01, "normal": .01, "heroic": .015, "t4": .02,
           "t5": .025, "t6": .03, "sunwell": .035}
TIER_SETS = {
    "t4": (645, 654, 655, 631, 632, 633, 621, 663, 664, 624, 625, 626, 648, 651, 638, 639, 640),
    "t5": (656, 657, 628, 629, 627, 652, 622, 665, 666, 634, 635, 636, 649, 646, 642, 641, 643),
    "t6": (672, 673, 680, 681, 679, 669, 683, 684, 682, 668, 678, 676, 677, 670, 671, 675, 674),
}
TANK_SETS = {653, 623, 654, 625, 656, 628, 673, 679, 574, 569}
HEAL_SETS = {662, 630, 631, 663, 624, 638, 627, 665, 634, 642, 681, 683, 678, 675}
FERAL_SETS = {640, 641, 676}
HYBRID_SETS = {637}
HUNTER_SETS = {650, 651, 652, 669, 660}
ENHANCEMENT_SETS = {633, 636, 682}
CASTER_SETS = {647, 644, 658, 645, 632, 664, 648, 639, 666, 635, 649, 646, 643, 684, 677, 670, 671, 674}
RAID_MAPS = {532: "t4", 544: "t4", 565: "t4", 548: "t5", 550: "t5",
             534: "t6", 564: "t6", 580: "sunwell", 568: "t5"}
DUNGEON_MAPS = {540, 542, 543, 545, 546, 547, 552, 553, 554, 555, 556, 557, 558, 560, 269, 585}
CUSTOM_STAGE = {63808: "leveling", 389500: "t6", 389501: "t6", 389502: "t6",
                389503: "t6", 389504: "t6", 389505: "t6", 828042: "normal",
                829126: "normal", 829127: "normal", 829370: "heroic", 829383: "heroic",
                830729: "t5", 910000: "t4", 910001: "t4", 37739: "sunwell", 37740: "sunwell"}
# Stock general-rating totals resolve older split-rating conversion duplicates.
CORRECTIONS = {
    31062: {32: 17, 31: 17},
    31432: {32: 10}, 31488: {32: 13}, 31521: {32: 11}, 31540: {32: 21},
    34542: {45: 50},
    # Haste-only S4 variants: exchange the excess for spell power, keeping their
    # haste identity within comparable 266-SP S4 caster-weapon budgets.
    37739: {36: 30, 45: 242}, 37740: {36: 30, 45: 242},
}
CORRECTION_REASONS = {
    31062: "Restore stock 17 crit / 17 hit; a prior conversion made both slots crit",
    31432: "Consolidate duplicate crit using stock general crit total 10",
    31488: "Consolidate duplicate crit using stock general crit total 13",
    31521: "Consolidate duplicate crit using stock general crit total 11",
    31540: "Consolidate duplicate crit using stock general crit total 21",
    34542: "Remove duplicated 50 SP; stock passive 45011 contributes 50 SP once",
    37739: "Rebudget 227-haste S4 weapon as 30 haste + 242 SP; preserve weapon damage",
    37740: "Rebudget 227-haste S4 weapon as 30 haste + 242 SP; preserve weapon damage",
}
FAMILY_CHAINS = [(648, 649, 671), (645, 646, 670), (664, 666, 674), (663, 665, 675),
                 (631, 634, 683), (632, 635, 684), (633, 636, 682), (624, 627, 681),
                 (638, 642, 678), (639, 643, 677), (640, 641, 676), (655, 657, 672),
                 (626, 629, 680), (621, 622, 668), (651, 652, 669)]


def read(root, name):
    return json.loads((root / name).read_text(encoding="utf-8"))


def save(root, name, value):
    (root / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def rounded(value):
    return math.floor(value + .5)


def raw_stats(row):
    result = collections.Counter()
    for j in range(1, 11):
        if row[f"stat_value{j}"]:
            result[row[f"stat_type{j}"]] += row[f"stat_value{j}"]
    return dict(result)


def replace_stat(row, stat, value):
    """Consolidate one stat without moving or rewriting unrelated stat slots."""
    slots = [j for j in range(1, 11) if row[f"stat_type{j}"] == stat and row[f"stat_value{j}"]]
    if not slots:
        slots = [j for j in range(1, 11) if not row[f"stat_value{j}"]][:1]
    if not slots:
        raise ValueError(f"No free stat slot for {row['entry']} / {stat}")
    for index, j in enumerate(slots):
        row[f"stat_type{j}"] = stat if index == 0 and value else 0
        row[f"stat_value{j}"] = value if index == 0 else 0


def effective(record, row, original):
    stats = collections.Counter({int(k): v for k, v in record["stats"].items()})
    for stat, value in raw_stats(original).items():
        stats[stat] -= value
    stats.update(raw_stats(row))
    return {k: v for k, v in stats.items() if v}


def role(record, row):
    stats = raw_stats(row)
    itemset = row["itemset"]
    if itemset in FERAL_SETS:
        return "feral"
    if itemset in HYBRID_SETS:
        return "hybrid"
    if itemset in TANK_SETS or stats.get(12) or stats.get(15) or stats.get(48):
        return "tank"
    if (stats.get(13) or stats.get(14)) and (row["subclass"] == 4 or not stats.get(38)):
        return "tank"
    if itemset in HEAL_SETS:
        return "healer"
    if itemset in CASTER_SETS:
        return "caster"
    if stats.get(45) or record["stats"].get("45"):
        if stats.get(4) or stats.get(38):
            return "hybrid"
        sustain = stats.get(43) or stats.get(6, 0) > stats.get(5, 0)
        return "healer" if sustain and not stats.get(31) and row["AllowableClass"] not in (128, 256) else "caster"
    if itemset in HUNTER_SETS or (row["AllowableClass"] == 4):
        return "ranged"
    if itemset in ENHANCEMENT_SETS:
        return "agility"
    if stats.get(4) and not stats.get(3) and row["subclass"] != 2:
        return "strength"
    if stats.get(3) or stats.get(38) or stats.get(39):
        return "ranged" if row["class"] == 4 and row["subclass"] == 3 else "agility"
    return "other"


def ilvl_stage(level):
    return "sunwell" if level >= 154 else "t6" if level >= 141 else "t5" if level >= 128 else "t4"


def stage(record, row):
    ident = row["entry"]
    if ident in CUSTOM_STAGE:
        reason = "Verified season-4 vendor" if ident in (37739, 37740) else "Verified custom source"
        return CUSTOM_STAGE[ident], reason
    if row["ItemLevel"] >= 154 and row["Quality"] == 4:
        return "sunwell", "Late TBC item-level band, including Sunwell set extensions"
    for tier, sets in TIER_SETS.items():
        if row["itemset"] in sets:
            return tier, "Verified tier-set identity"
    stats = raw_stats(row)
    if "Gladiator" in row["name"] or "Grand Marshal" in row["name"] or "High Warlord" in row["name"]:
        return ilvl_stage(row["ItemLevel"]), "PvP season/item-level band; resilience excluded from PvE budget"
    sources = record["acquisition"]
    encounter = [s for s in sources if s["kind"] in ("creature", "gameobject")]
    if any(s["map"] == 585 for s in encounter):
        return "t5" if row["Quality"] == 4 or row["ItemLevel"] >= 128 else "t4", "Magisters' Terrace catch-up"
    if any(s["map"] == 568 for s in encounter):
        return "t5", "Zul'Aman catch-up"
    # Cross-instance world drops are not assigned to the first raid in a loot list.
    raid = {RAID_MAPS[s["map"]] for s in encounter if s["map"] in RAID_MAPS}
    if raid and not any(s["map"] in DUNGEON_MAPS or s["map"] in (0, 1, 530) for s in encounter):
        return min(raid, key=lambda x: BANDS[x][1]), "Raid acquisition"
    if any(s.get("id") in (17711, 18728) for s in sources):
        return "t4", "TBC world boss"
    if row["Quality"] == 4 and row["ItemLevel"] >= 120:
        return ilvl_stage(row["ItemLevel"]), "Epic crafting/vendor/catch-up item-level band"
    dungeon = [s for s in encounter if s["map"] in DUNGEON_MAPS]
    if dungeon:
        if all(s.get("difficulty", 1 if row["RequiredLevel"] == 70 else 0) > 0 for s in dungeon):
            return "heroic", "Early heroic dungeon source"
        return ("normal" if row["ItemLevel"] >= 112 else "leveling"), "Normal dungeon source"
    if stats.get(35):
        return ilvl_stage(row["ItemLevel"]), "Resilience vendor/crafted season peer band"
    if row["RequiredLevel"] >= 70 or row["ItemLevel"] >= 112:
        return "heroic" if row["Quality"] == 4 else "normal", "Level-70 crafting/reputation/quest peer band"
    return "leveling", "Leveling crafting/quest/world-drop band"


def slot(row):
    return 5 if row["InventoryType"] == 20 else row["InventoryType"]


def is_pvp(row):
    return raw_stats(row).get(35, 0) > 0 or bool(re.search("Gladiator|Grand Marshal|High Warlord", row["name"]))


def score(stats, profile, row=None, capped=False):
    weights = WEIGHTS[profile]
    value = sum(v * weights.get(k, 0) for k, v in stats.items() if not (capped and k in (31, 37)))
    if row:
        if profile in ("caster", "healer", "hybrid"):
            gem, meta = 9, 12 * weights.get(32, 0)
        elif profile == "strength":
            gem, meta = 16, 12 * weights.get(3, 0)
        else:
            gem, meta = 16, 12 * weights.get(3, 0)
        value += sum(meta if row[f"socketColor_{j}"] == 1 else gem
                     for j in range(1, 4) if row[f"socketColor_{j}"])
    return value


def reference_set(profile, row):
    sub = row["subclass"] if row["class"] == 4 else 0
    if profile == "caster":
        if sub == 2:
            return 521
        if sub == 3:
            return 527
        if row["AllowableClass"] == 256 or row["itemset"] in (644, 645, 646, 670):
            return 529
        return 526
    if profile == "healer":
        return {1: 525, 2: 521, 3: 527, 4: 528}.get(sub, 525)
    return {"ranged": 530, "agility": 524, "feral": 524, "hybrid": 521}.get(profile)


def build_references(naxx, items):
    def reference(profile, row):
        wanted_slot = slot(row)
        canon = reference_set(profile, row)
        chosen = [r for r in naxx if r["set"] == canon and r["slot"] == wanted_slot] if canon else []
        if not chosen:
            chosen = []
            for r in naxx:
                source = items[r["entry"]]
                stats = {int(k): v for k, v in r["stats"].items()}
                if r["slot"] != wanted_slot or r["effects"] or r["quality"] != 4:
                    continue
                if wanted_slot in ARMOR_SLOTS and r["subclass"] != row["subclass"]:
                    continue
                if profile in ("caster", "healer", "hybrid") and not stats.get(45):
                    continue
                if profile == "strength" and (not stats.get(4) or stats.get(45)):
                    continue
                if profile in ("agility", "ranged", "feral") and (not (stats.get(3) or stats.get(38)) or stats.get(45)):
                    continue
                chosen.append(r)
        if not chosen:
            return None
        # A strong ordinary reference, not the single strongest off-set outlier.
        # Canonical class sets have one matching item per slot and remain exact.
        chosen.sort(key=lambda r: score({int(k): v for k, v in r["stats"].items()}, profile, items[r["entry"]]))
        best = chosen[math.ceil(.75 * (len(chosen) - 1))]
        stats = {int(k): v for k, v in best["stats"].items()}
        return {"entry": best["entry"], "name": best["name"], "score": score(stats, profile, items[best["entry"]]),
                "capped_score": score(stats, profile, items[best["entry"]], True)}
    return reference


def editable_stats(profile, row):
    stats = raw_stats(row)
    if profile in ("caster", "healer"):
        return [45] if stats.get(45, 0) > 0 else []
    if profile == "strength":
        return [4] if stats.get(4, 0) > 0 else [38] if stats.get(38, 0) > 0 else []
    if profile == "hybrid":
        return [k for k in (45, 38, 4) if stats.get(k, 0) > 0]
    if profile in ("agility", "ranged", "feral"):
        return [38] if stats.get(38, 0) > 0 else [39] if stats.get(39, 0) > 0 else []
    return []


def generate(root):
    items = {r["entry"]: r for r in read(root, "item_template.json")}
    original = read(root, "original_tbc.json")
    naxx = read(root, "naxx_benchmarks.json")
    maps = read(root, "map_names.json")
    recipes = read(root, "recipes.json")
    taught = {r[f"spellid_{i}"] for r in recipes for i in range(1, 6)}
    taught.update(r["SpellId"] for r in read(root, "trainer_spell.json"))
    records = {r["entry"]: r for r in original}
    original_ids = set(records)
    # Depleted Apexis items create equipment through item-use spells rather than
    # profession recipes. The capture records both the spell and its loot route.
    for source in read(root, "item_creation_sources.json"):
        spells = {source[f"spellid_{j}"] for j in range(1, 6)} - {0}
        for record in records.values():
            if not record["acquisition"] and spells.intersection(record["creation_spells"]):
                record["acquisition"].append({
                    "kind": "item_creation", "id": source["entry"], "name": source["name"],
                    "map": 530, "evidence": source["loot_routes"],
                })
    # Original TBC loot can come from summoned chests, containers, fishing and
    # event creatures. Keep these explicit loot definitions instead of treating
    # the absence of a static spawn as proof that the equipment is unused.
    missing = {i for i, r in records.items() if not r["acquisition"]}
    reference_rows = read(root, "reference_loot_template.json")
    refs = collections.defaultdict(set)
    for row in reference_rows:
        if row["Item"] in missing:
            refs[row["Entry"]].add(row["Item"])
    for _ in range(20):
        size = sum(map(len, refs.values()))
        for row in reference_rows:
            if row["Reference"]:
                refs[row["Entry"]].update(refs.get(row["Reference"], set()))
        if sum(map(len, refs.values())) == size:
            break
    for table in ("creature_loot_template", "gameobject_loot_template", "item_loot_template",
                  "fishing_loot_template", "spell_loot_template"):
        for row in read(root, table + ".json"):
            children = refs.get(row["Reference"], set()) if row["Reference"] else {row["Item"]} & missing
            for ident in children:
                if not records[ident]["acquisition"]:
                    records[ident]["acquisition"].append({
                        "kind": "loot_definition", "id": row["Entry"], "map": 530,
                        "name": table, "map_inferred": True,
                        "evidence": "Original TBC item in an explicit loot route; source tier inferred from item band"})
    starters = {r["quest"] for name in ("creature_queststarter.json", "gameobject_queststarter.json")
                for r in read(root, name)}
    for quest in read(root, "quest_template.json"):
        if quest["ID"] not in starters or not 61 <= quest["QuestLevel"] <= 70:
            continue
        for key, ident in quest.items():
            if key.startswith("Reward") and ident in missing and not records[ident]["acquisition"]:
                records[ident]["acquisition"].append({
                    "kind": "quest", "id": quest["ID"], "name": quest["LogTitle"], "map": 530,
                    "quest_level": quest["QuestLevel"], "map_inferred": True,
                    "evidence": "Quest reward and declared starter relation; summoned starter map inferred"})
    excluded = []
    for r in read(root, "custom_candidates.json"):
        if r["acquisition"] and all(maps.get(str(s["map"]), {}).get("expansion") == 2 for s in r["acquisition"]):
            excluded.append({"entry": r["entry"], "name": r["name"], "status": "excluded",
                             "reason": "Wrath-only acquisition"})
        elif not r["acquisition"] and not (set(r["creation_spells"]) & taught):
            excluded.append({"entry": r["entry"], "name": r["name"], "status": "excluded",
                             "reason": "Creation spell exists, but no recipe item/trainer or acquisition route"})
        else:
            records[r["entry"]] = r
    for r in read(root, "custom_review.json"):
        excluded.append({"entry": r["entry"], "name": r["name"], "status": "excluded", "reason": r["exclusion"]})
    reference = build_references(naxx, items)
    changed, manifest, exceptions = {}, [], []
    for ident, rec in sorted(records.items()):
        before = items[ident]
        row = copy.deepcopy(before)
        reasons = []
        if ident in CORRECTIONS:
            for stat, value in CORRECTIONS[ident].items():
                replace_stat(row, stat, value)
            reasons.append(CORRECTION_REASONS[ident])
        profile = role(rec, row)
        tier, tier_reason = stage(rec, row)
        entry = {"entry": ident, "name": row["name"],
                 "custom": ident not in original_ids and ident not in (37739, 37740), "tier": tier,
                 "tier_reason": tier_reason, "role": profile, "quality": row["Quality"], "ilvl": row["ItemLevel"],
                 "required_level": row["RequiredLevel"], "slot": slot(row), "armor": row["armor"],
                 "status": "unchanged"}
        def exclude(reason):
            entry.update(status="excluded", reason=reason)
            manifest.append(entry)
        if row["Quality"] not in (3, 4) and ident not in CORRECTIONS:
            exclude("Outside rare/epic progression scope; random-suffix greens are not rewritten")
            continue
        if ident == 22691 or any(ident == r["entry"] for r in naxx):
            exclude("Vanilla/Naxx benchmark protected")
            continue
        if ident < 23000 or row["RequiredLevel"] > 70 or row["InventoryType"] in (0, 4, 19, 28):
            exclude("Outside TBC equipment scope")
            continue
        if ident in original_ids and row["ItemLevel"] < 100:
            exclude("Below requested item-level 100+ original-item scope")
            continue
        if re.search(r"\b(?:unused|obsolete|test|monster|tmog|copy)\b|^PH\b|^QR\b", row["name"], re.I):
            exclude("Placeholder/display-only name")
            continue
        if not rec["acquisition"] and not (set(rec["creation_spells"]) & taught):
            exclude("No verified loot/vendor/quest or teachable crafting source")
            continue
        base_effective = effective(rec, row, before)
        base_stats = raw_stats(row)
        ref = reference(profile, row) if profile in WEIGHTS else None
        entry["reference"] = ref
        entry["source_count"] = len(rec["acquisition"])
        entry["sources"] = rec["acquisition"][:6]
        entry["effects"] = rec["effects"]
        pvp = is_pvp(row)
        editable = editable_stats(profile, row)
        if profile in WEIGHTS:
            entry["score_before"] = round(score(effective(rec, before, before), profile, before), 3)
        # Weapon DPS and their large innate SP lead already pass the transition.
        # Proc-dominated trinkets/relics are retained instead of pricing effects at zero.
        protected_power = row["class"] == 2 or slot(row) in (18, 26, 28) or (slot(row) == 12 and rec["effects"])
        if editable and not protected_power and ident not in CORRECTIONS:
            weights = WEIGHTS[profile]
            power = sum(base_stats[k] * weights[k] for k in editable)
            fixed = entry["score_before"] - power
            fraction = 1.0
            if tier == "leveling":
                levels = [s["quest_level"] for s in rec["acquisition"] if s.get("quest_level", 0) > 0]
                level = row["RequiredLevel"] or (max(levels) if levels else 61)
                t = max(0, min(1, (level - 61) / 9))
                fraction = 3 * t * t - 2 * t * t * t
            multiplier = 1 + .20 * fraction
            if pvp:
                # Preserve the existing season curve; do not turn PvP into PvE BiS
                # by compensating for deliberately excluded resilience.
                multiplier = 1.10
            elif ref and profile != "hybrid":
                low, center, high = BANDS.get(tier, BANDS["normal"])
                target = ref["score"] * center
                ceiling = ref["score"] * high
                if tier == "leveling":
                    target = entry["score_before"] + max(0, target - entry["score_before"]) * fraction
                    ceiling = entry["score_before"] + max(0, ceiling - entry["score_before"]) * fraction
                # Retain healthy existing items. The curve caps NEW uplift, not
                # established exceptions or niche items from the original game.
                desired = max(entry["score_before"], min(max(fixed + power * multiplier, target), ceiling))
                multiplier = max(1, (desired - fixed) / power)
                entry["target_score"] = round(target, 3)
                entry["uplift_ceiling"] = round(max(entry["score_before"], ceiling), 3)
            # Effects outside the score retain their existing budget rather than
            # receiving a compensating increase for unscored proc/use benefits.
            if rec["effects"]:
                multiplier = min(multiplier, 1.20)
            if entry["custom"] and ref and entry["score_before"] >= ref["score"] * BANDS.get(tier, BANDS["normal"])[1]:
                multiplier = 1
                reasons.append("Custom item already meets its source-tier comparison target")
            if multiplier > 2.5:
                exceptions.append({"entry": ident, "name": row["name"],
                                   "reason": "Reviewed low-native-power allocation: cap at 2.5x and retain its "
                                             "existing sustain/secondary allocation",
                                   "uncapped_factor": multiplier, "resolution": "Capped primary; no rating spill"})
                multiplier = 2.5
            for stat in editable:
                replace_stat(row, stat, max(base_stats[stat], rounded(base_stats[stat] * multiplier)))
            if multiplier > 1.0001:
                reasons.append("Source-tier primary-power adjustment; secondary ratings held")
        elif protected_power:
            reasons.append("Weapon/effect budget retained; no automatic DPS, proc or weapon-SP increase")
        # Small, explicit survival adjustment, including dual-role feral tier armor.
        if profile == "tank" or row["itemset"] in FERAL_SETS:
            stamina = base_stats.get(7, 0)
            if stamina > 0:
                delta = max(1, rounded(stamina * STAMINA[tier]))
                replace_stat(row, 7, stamina + delta)
                reasons.append(f"Small tank Stamina increase ({STAMINA[tier] * 100:g}%, rounded; minimum +1)")
        after_effective = effective(rec, row, before)
        if profile in WEIGHTS:
            entry["score_after"] = round(score(after_effective, profile, row), 3)
            entry["capped_before"] = round(score(effective(rec, before, before), profile, before, True), 3)
            entry["capped_after"] = round(score(after_effective, profile, row, True), 3)
        edits = {key: [before[key], row[key]] for key in before if before[key] != row[key]}
        entry.update(changes=edits, before_stats=raw_stats(before), after_stats=raw_stats(row), reasons=reasons)
        if edits:
            assert all(re.fullmatch(r"stat_(?:type|value)\d+", k) for k in edits), (ident, edits)
            entry["status"] = "change"
            changed[ident] = row
        else:
            entry["reason"] = "; ".join(reasons) or "Already adequate, or no editable native offensive stat"
        manifest.append(entry)
    # Some physical sets already exceed the absolute Naxx bands. Do not nerf
    # them or let a new lower-tier uplift consume their next-tier step. Solve
    # the neighboring tiers together, applying a common extra factor to peers.
    lookup = {r["entry"]: r for r in manifest}
    gap_adjustments = []
    for tier_index, tier_name in ((1, "t5"), (2, "t6")):
        factors = collections.defaultdict(lambda: 1.0)
        for chain in FAMILY_CHAINS:
            groups = []
            for set_id in (chain[tier_index - 1], chain[tier_index]):
                groups.append([r for r in records.values() if r["set"] == set_id and r["slot"] in CORE_SLOTS
                               and lookup.get(r["entry"], {}).get("status") in ("change", "unchanged")])
            if not all(len(g) == 5 and {r["slot"] for r in g} == set(CORE_SLOTS) for g in groups):
                continue
            profile = lookup[groups[1][0]["entry"]]["role"]
            def group_score(group):
                return sum(score(effective(r, changed.get(r["entry"], items[r["entry"]]), items[r["entry"]]),
                                 profile, changed.get(r["entry"], items[r["entry"]])) for r in group)
            previous, current = map(group_score, groups)
            ratio = BANDS[tier_name][1] / BANDS["t4" if tier_index == 1 else "t5"][1]
            deficit = previous * ratio - current
            power = 0
            for record in groups[1]:
                row = changed.get(record["entry"], items[record["entry"]])
                power += sum(raw_stats(row)[k] * WEIGHTS[profile][k] for k in editable_stats(profile, row))
            if deficit > 1 and power:
                factor = 1 + deficit / power
                anchor = items[groups[1][0]["entry"]]
                key = (profile, anchor["subclass"], anchor["AllowableClass"])
                factors[key] = max(factors[key], factor)
                gap_adjustments.append({"sets": list(chain), "tier": tier_name, "role": profile,
                                        "additional_primary_factor": round(factor, 6), "minimum_score_ratio": ratio})
        for entry in manifest:
            ident = entry["entry"]
            before = items[ident]
            key = (entry["role"], before["subclass"], before["AllowableClass"])
            factor = factors.get(key, 1)
            if before["AllowableClass"] == -1:
                peer_factors = [v for k, v in factors.items() if k[:2] == key[:2]]
                factor = min(peer_factors, default=1)
            if (entry["status"] not in ("change", "unchanged") or entry["tier"] != tier_name
                    or before["class"] != 4 or slot(before) not in ARMOR_SLOTS or is_pvp(before)
                    or entry["custom"] or ident in CORRECTIONS or factor <= 1):
                continue
            row = copy.deepcopy(changed.get(ident, before))
            for stat in editable_stats(entry["role"], row):
                replace_stat(row, stat, rounded(raw_stats(row)[stat] * factor))
            edits = {k: [before[k], row[k]] for k in before if before[k] != row[k]}
            if edits:
                changed[ident] = row
                entry.update(status="change", changes=edits, after_stats=raw_stats(row))
                entry["reasons"].append("Preserve next-tier set gap; apply the same primary adjustment to armor peers")
    # Refresh all post-fit scores and expose the separate healing sustain budget.
    for entry in manifest:
        ident = entry["entry"]
        if entry.get("role") not in WEIGHTS or "score_after" not in entry:
            continue
        profile = entry["role"]
        after = changed.get(ident, items[ident])
        values = effective(records[ident], after, items[ident])
        entry["score_after"] = round(score(values, profile, after), 3)
        entry["capped_after"] = round(score(values, profile, after, True), 3)
        if profile == "healer":
            entry["sustain_score"] = round(sum(values.get(k, 0) * WEIGHTS[profile][k] for k in (5, 6, 43)), 3)
            entry["throughput_score"] = round(entry["score_after"] - entry["sustain_score"], 3)
    manifest.extend(excluded)
    save(root, "tier_gap_adjustments.json", gap_adjustments)
    save(root, "rebalance_manifest.json", manifest)
    save(root, "after_items.json", list(changed.values()))
    save(root, "before_items.json", [items[i] for i in changed])
    save(root, "allocation_exceptions.json", exceptions)
    save(root, "model.json", {"version": 1, "weights": WEIGHTS, "bands": BANDS, "tank_stamina": STAMINA,
                              "ordinary_gems": {"SP": 9, "Strength": 8, "AP": 16},
                              "meta_flat_allowance": "12 crit caster/healer; 12 Agility physical; "
                                                     "effects separately reviewed",
                              "scope": "Original rare/epic TBC ilvl 100+ and implemented custom rare/epic level 61-70",
                              "not_a_dps_simulation": True})
    summary = {"outcomes": dict(collections.Counter(r["status"] for r in manifest)),
               "changed_tiers": dict(collections.Counter(r["tier"] for r in manifest if r["status"] == "change")),
               "changed_roles": dict(collections.Counter(r["role"] for r in manifest if r["status"] == "change")),
               "allocation_exceptions": exceptions}
    save(root, "rebalance_summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("snapshot", type=pathlib.Path)
    args = cli.parse_args()
    generate(args.snapshot)
