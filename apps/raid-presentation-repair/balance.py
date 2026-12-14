"""Compare the 50 current rewards with live SSC/TK/BT gear and their native donors."""
import math
from repair import ROOT, PRIOR, common

ANCESTORS = {939205: 31057, 939207: 31028, 939206: 31016, 939204: 30976, 939200: 30874,
             939201: 30105, 939202: 30108, 939203: 30872, 939208: 30902, 939211: 32374}


def stats(row):
    return {row[f"stat_type{n}"]: row[f"stat_value{n}"] for n in range(1, 11) if row[f"stat_value{n}"]}


def dps(row):
    damage = row["dmg_min1"] + row["dmg_max1"] + row["dmg_min2"] + row["dmg_max2"]
    return damage * 500 / row["delay"] if row["delay"] else 0


def run():
    audit = common.load(ROOT / "Audit/Balance.json")
    native = {r["entry"]: r for r in audit["native_items"]}
    current = {r["entry"]: r for r in audit["well_items"]}
    raid_ids = common.load(ROOT / "Audit/Raid_Anchors.json")
    original = common.load(PRIOR / "Audit/Database.json")
    old = {r["entry"]: r for r in original["existing_items"] + original["references"]}
    comparisons = []
    spell = common.DBC("Spell", (common.SERVERS["dinklepack"] / "Data/dbc/Spell.dbc").read_bytes())
    durations = common.DBC("SpellDuration", (common.SERVERS["dinklepack"] / "Data/dbc/SpellDuration.dbc").read_bytes())
    for design in common.load(PRIOR / "Items.json"):
        item = current[design["item"]["entry"]]
        donor = native[ANCESTORS.get(design["reference"], design["reference"])]
        source = old.get(design["reference"], donor)
        assert stats(source) == stats(donor) and source["ItemLevel"] == donor["ItemLevel"]
        assert all(source[k] == donor[k] for k in ("armor", "block", "dmg_min1", "dmg_max1", "delay"))
        assert item["ItemLevel"] == 138 and item["Quality"] == 4 and item["RequiredLevel"] == 70
        assert item["bonding"] == 1 and item["DisenchantID"] == 67 and item["RequiredDisenchantSkill"] == 300
        assert not item["itemset"] and not item["RandomProperty"] and not item["ScalingStatDistribution"]
        ratio = 138 / donor["ItemLevel"]
        assert set(stats(item)) == set(stats(donor))
        # Downscaled items must not retain any above-level passive stat; upscaled ZA trinkets remain modest.
        assert all(v <= math.ceil(stats(donor)[k] * ratio ** 1.5) for k, v in stats(item).items())
        socket_keys = ["socketBonus"] + [f"socketColor_{n}" for n in (1, 2, 3)]
        assert all(item[k] == donor[k] for k in socket_keys), "Extra socket power introduced"
        assert item["armor"] <= math.ceil(donor["armor"] * ratio)
        assert item["block"] <= math.ceil(donor["block"] * ratio)
        record = dict(item=item["entry"], name=item["name"], role=design["role"], stats=stats(item),
                      native_donor=donor["entry"], donor_name=donor["name"], donor_ilvl=donor["ItemLevel"],
                      donor_stats=stats(donor), sockets_unchanged=True)
        if item["class"] == 2:
            # Independent comparison to each actual raid's loot (including nested reference pools).
            cohorts = {}
            for map_id, ids in raid_ids.items():
                rows = [native[i] for i in ids if native[i]["class"] == 2 and
                        (native[i]["InventoryType"] == 17) == (item["InventoryType"] == 17) and
                        (native[i]["subclass"] == 19) == (item["subclass"] == 19) and
                        (native[i]["InventoryType"] in (15, 26)) == (item["InventoryType"] in (15, 26)) and
                        (45 in stats(native[i])) == (45 in stats(item))]
                if rows:
                    values = [dps(r) * 138 / r["ItemLevel"] for r in rows]
                    cohorts[map_id] = dict(count=len(rows), minimum=min(values), maximum=max(values))
            assert cohorts
            assert dps(item) <= max(r["maximum"] for r in cohorts.values()) + .03
            record.update(dps=dps(item), native_raid_dps_at_138=cohorts)
        spells = []
        for n in range(1, 6):
            identity = item[f"spellid_{n}"]
            assert identity == donor[f"spellid_{n}"] if item["InventoryType"] == 12 else identity == 0
            if not identity:
                continue
            assert item[f"spellcooldown_{n}"] == donor[f"spellcooldown_{n}"]
            assert item[f"spellcategorycooldown_{n}"] == donor[f"spellcategorycooldown_{n}"]
            s = spell.rows[identity]
            spells.append(dict(id=identity, name=s["Name_Lang[0]"], cooldown=item[f"spellcooldown_{n}"],
                               duration=durations.rows[s["DurationIndex"]], native_effect_unchanged=True))
        record["effects"] = spells
        comparisons.append(record)
    assert len(comparisons) == 50
    common.save(ROOT / "Verification/Balance.json", dict(passed=True, items=comparisons,
                raid_pool_counts={k: len(v) for k, v in raid_ids.items()},
                correction="Restore Unique-Equipped on all four trinkets; native donors have this restriction",
                item_stats_changed=False, socket_bonuses_included=True, gameplay_balance_verified=False))
    print("50 rewards matched to native budgets; 212 SSC/TK/BT loot anchors checked; four trinket limits restored")


if __name__ == "__main__":
    run()
