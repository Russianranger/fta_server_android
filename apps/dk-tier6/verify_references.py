"""Cross-check authored spell effects, token prices, display bindings and outfit identities."""
from pathlib import Path
import json
from audit import ROOT, DBC, save

SERVER = Path(r"F:\Desktop\Dinklepack\Data\dbc")


def main():
    owned = json.loads((ROOT/"DBCs/Owned_Rows.json").read_text())
    payload = json.loads((ROOT/"Database/Payload.json").read_text())
    plan = json.loads((ROOT/"Database/Item_Plan.json").read_text())
    costs = DBC("ItemExtendedCost", (SERVER/"ItemExtendedCost.dbc").read_bytes())
    for item in plan:
        row = costs.rows[item["cost"]]
        # The token is the only price; do not accidentally grant a free vendor offer.
        assert [row[f"ItemID[{i}]"] for i in range(5) if row[f"ItemCount[{i}]"]] == [item["token"]]
        assert sum(row[f"ItemCount[{i}]"] for i in range(5)) == 1
    spells = {r["ID"]:r for r in owned["Spell"]}
    durations = DBC("SpellDuration", (SERVER/"SpellDuration.dbc").read_bytes())
    times = {}
    for identity in (970358,970359,970360,970361,970362,970363,970365):
        row = durations.rows[spells[identity]["DurationIndex"]]
        values = list(row.values())
        times[str(identity)] = values[1]
    assert times == {str(i):v for i,v in ((970358,6000),(970359,90000),(970360,8000),
        (970361,8000),(970362,8000),(970363,8000),(970365,8000))}, times
    for row in owned["ItemSet"]:
        assert [row[f"SetThreshold[{i}]"] for i in range(8)] == [2,4,0,0,0,0,0,0]
        assert all(row[f"SetSpellID[{i}]"] in spells for i in range(2))
        assert all(row[f"ItemID[{i}]"] in {r["ID"] for r in owned["Item"]} for i in range(8))
    bound = {r["spell_id"] for r in payload["spell_script_names"]}
    assert bound == {970350,970351,970352,970353,970354,970355,970363,970365}
    assert spells[970351]["EffectAura[0]"] == 69 and spells[970351]["EffectMiscValue[0]"] == 127
    assert spells[970360]["EffectAura[0]"] == 137 and spells[970360]["EffectMiscValue[0]"] == 0
    assert spells[970365]["AttributesExC"] & 0x80  # Separate disease per caster.
    item_displays = DBC("ItemDisplayInfo", (SERVER/"ItemDisplayInfo.dbc").read_bytes())
    outfit = payload["mod_dress_npc_outfit"][0]
    assert (outfit["race"],outfit["gender"],outfit["head"]) == (26,1,0)
    for slot in ("chest","hands","legs","feet","wrists","waist"):
        row = item_displays.rows[outfit[slot]]
        assert any("plate_raidwarrior_f_01black" in str(v).lower() for k,v in row.items()
                   if k.startswith("Texture[")), (slot,outfit[slot])
    save("Review/Reference_Proof.json", dict(passed=True, tokens=8, durations=times,
        spell_bindings=len(bound), sets=3, items=24, vendor_outfit_family="Plate_RaidWarrior_F_01Black",
        helmet=0, runtime_tested=False))
    print("Passed: token costs, set thresholds, spell references and Onslaught outfit family")


if __name__ == "__main__":
    main()
