"""Append reviewed discoveries while retaining the supplied workbook's existing work."""
import uuid

from support import ROOT, load, save


def main():
    data = load(ROOT / "Reports/Data.json")
    original = load(ROOT / "Workbook_Artifact_Baseline.json")
    stock = {r["entry"]: r for r in load(ROOT / "Stock_Donors.json")}
    custom = {r["entry"]: r for r in data["items"]}
    original_items = {int(r[0]): r for r in original[2]["values"][5:]}
    assert not {r["entry"] for r in data["objects"]} & {int(r[1]) for r in original[0]["values"][5:]}
    placements, loot, items = [], [], []
    for obj in data["objects"]:
        contents = []
        for row in (r for r in data["loot"] if r["Entry"] == obj["entry"]):
            item = custom.get(row["Item"], stock.get(row["Item"]))
            count = str(row["MinCount"]) if row["MinCount"] == row["MaxCount"] else (
                f"{row['MinCount']}-{row['MaxCount']}")
            chance = "Guaranteed" if row["Chance"] == 100 else f"{row['Chance']:g}%"
            contents.append(f"{chance}: {item['name']} x{count}")
            if item["entry"] in custom:
                kind = obj["reward"]["kind"]
                effect = obj["reward"]["description"] + " Bind on pickup."
            elif item["entry"] in original_items:
                old = original_items[item["entry"]]
                kind, effect = old[2], old[6]
            elif item["class"] == 7:
                kind, effect = "Crafting material", "Existing low-level profession material."
            else:
                kind = "Existing supply"
                effect = f"Existing food, drink or medicine; requires level {item['RequiredLevel']}."
            loot.append([obj["entry"], obj["name"], 0, item["entry"], item["name"], row["MinCount"],
                         row["MaxCount"], row["Chance"] / 100, kind, effect])
        effect = obj["reward"]["description"] if obj["reward"] else "Practical supplies suited to this level."
        placements.append([False, obj["entry"], obj["name"], obj["kind"], obj["zone"], obj["location"],
                           obj["level"], "; ".join(contents), effect, obj["scale"], "2-12", ""])
        if obj["reward"]:
            reward = obj["reward"]
            donor = stock[reward["donor"]]
            items.append([reward["entry"], reward["name"], reward["kind"], reward["level"], "Uncommon", 1,
                          reward["description"], "Bind on pickup. Found in " + obj["name"] +
                          ". Appearance: " + donor["name"] + f" (item {donor['entry']})."])
    rows = [placements, loot, items]
    old_last = [len(s["values"]) for s in original]
    totals = [old - 5 + len(new) for old, new in zip(old_last, rows)]
    last = old_last[0] + len(placements)
    updates = [
        {"A2": f"{totals[0]} lootable templates - 60 additional discoveries for levels 1-20",
         "A3": f"Placed: TRUE/FALSE in A6:A{last}. In Google Sheets, select A6:A{last} and choose Insert > Checkbox. "
               "Existing placed states and placement notes are preserved."},
        {"A2": f"{totals[1]} loot rows. Each new object has its own themed contents."},
        {"A2": f"{totals[2]} custom item references. Discovery consumables and new equipment bind on pickup."},
    ]
    plan = ROOT / "Workbook_Edits.json"
    output = load(plan)["output"] if plan.exists() else str(ROOT / "outputs" / str(uuid.uuid4()) /
                                                         "World_Discoveries_Placement_Google_Expanded.xlsx")
    save(plan, dict(output=output, sheets=[dict(name=original[i]["name"], oldLast=old_last[i],
         lastColumn=["L", "J", "H"][i], rows=rows[i], updates=updates[i]) for i in range(3)]))
    save(ROOT / "Reports/Workbook_Plan.json", dict(added=list(map(len, rows)), totals=totals, output=output))
    print("Workbook additions:", list(map(len, rows)), "Final row counts:", totals)


if __name__ == "__main__":
    main()
