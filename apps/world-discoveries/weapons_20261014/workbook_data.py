"""Append the collection through the existing Artifact Tool workbook preservation workflow."""
import batch as b


def main():
    writer = b.s.module("weapon_workbook_rows", b.APP.parent / "expansion_20261013/workbook_data.py")
    writer.ROOT = b.ROOT
    writer.main()
    path = b.ROOT / "Workbook_Edits.json"
    plan = b.s.load(path)
    totals = b.s.load(b.ROOT / "Reports/Workbook_Plan.json")["totals"]
    plan["sheets"][0]["updates"]["A2"] = (
        f"{totals[0]} lootable templates - 25 additional uncommon weapon discoveries for levels 8-22")
    plan["sheets"][1]["updates"]["A2"] = (
        f"{totals[1]} loot rows. Each new weapon discovery contains its matching uncommon weapon.")
    plan["sheets"][2]["updates"]["A2"] = (
        f"{totals[2]} custom item references. Discovery consumables and equipment bind on pickup.")
    b.s.save(path, plan)


if __name__ == "__main__":
    main()
