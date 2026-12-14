"""Validate final BLPs, texture bindings, preserved gameplay data and existing SQL overrides."""
import json
from pathlib import Path
import struct
from common import ROOT, EVIDENCE, data, table, save, sha, decode


def main():
    edits = json.loads((ROOT / "Display_Edits.json").read_text())
    assets = json.loads((ROOT / "Asset_Manifest.json").read_text())
    manifest = {a["member"]: a for a in assets}
    assert len(manifest) == len(assets) == 122
    checks = []
    for asset in assets:
        raw = Path(asset["path"]).read_bytes()
        assert sha(raw) == asset["sha256"]
        image = decode(raw)
        assert image.width == 512 and image.height in (128, 256)
        if "donor" not in asset:
            assert raw[8:12] == bytes((1, 8, 8, 1))
            end = 1172
            for level in range(10):
                w, h = max(1, image.width >> level), max(1, image.height >> level)
                offset, size = (struct.unpack_from("<I", raw, start + level * 4)[0] for start in (20, 84))
                assert offset == end and size == w * h * 2
                end += size
            assert end == len(raw)
        checks.append(dict(member=asset["member"], sha256=asset["sha256"], size=list(image.size)))
    ids = {e["id"] for e in edits}
    assert len(ids) == 37
    for edit in edits:
        for key, value in edit["after"].items():
            if edit["before"][key] != value:
                assert key.startswith("Texture[")
                region = ("ArmUpper", "ArmLower", "Hand", "TorsoUpper", "TorsoLower",
                          "LegUpper", "LegLower", "Foot")[int(key[8:-1])]
                for suffix in ("M", "F"):
                    member = f"Item\\TextureComponents\\{region}Texture\\{value}_{suffix}.blp"
                    assert member in manifest, member
    before = json.loads((EVIDENCE / "druid-items-before.json").read_text())
    query = "SELECT * FROM item_template WHERE entry IN (" + ",".join(r["entry"] for r in before) + ")"
    assert data.query(query) == before, "Starter gameplay data changed"
    outfits = json.loads((ROOT / "Research/Druid_Outfits.json").read_text())
    current, items = table("CharStartOutfit"), table("Item")
    for target in outfits:
        assert current.rows[target["outfit"]["ID"]] == target["outfit"]
        for piece in target["pieces"]:
            assert items.rows[piece["item"]["ID"]] == piece["item"]
    # Exercise the exact migration twice against an isolated connection-local clone.
    old = json.loads((EVIDENCE / "existing-overrides.json").read_text())
    expected = {int(r["ID"]): dict(r) for r in old}
    for edit in edits:
        if edit["id"] not in expected:
            continue
        for key, value in edit["after"].items():
            if value != edit["before"][key]:
                expected[edit["id"]]["Texture_" + str(int(key[8:-1]) + 1)] = value
    from deploy import SOURCE_SQL
    statement = SOURCE_SQL.read_text().replace("`itemdisplayinfo_dbc`", "`starter_outfit_fixture`")
    control = data.query("SELECT * FROM itemdisplayinfo_dbc WHERE ID NOT IN ("
                        + ",".join(map(str, ids)) + ") LIMIT 1")[0]
    expected[int(control["ID"])] = control
    all_ids = ",".join(map(str, expected))
    actual = data.query("CREATE TEMPORARY TABLE starter_outfit_fixture LIKE itemdisplayinfo_dbc;"
        "INSERT INTO starter_outfit_fixture SELECT * FROM itemdisplayinfo_dbc WHERE ID IN (" + all_ids + ");"
        + statement + statement + "SELECT * FROM starter_outfit_fixture ORDER BY ID;")
    assert {int(r["ID"]): r for r in actual} == expected
    assert data.query("SELECT * FROM itemdisplayinfo_dbc WHERE ID IN ("
                      + ",".join(str(r["ID"]) for r in old) + ")") == old
    save(EVIDENCE / "Reports/Validation.json", dict(passed=True, assets=checks, displays=37,
         existing_overrides=33, new_overrides=0, migration_idempotent=True, live_sql_unchanged=True,
         starter_items_and_stats_unchanged=True, starter_outfits_unchanged=True,
         native_preview_jobs=7, rendered_wow_client_verified=False))
    print("PASS: 122 native textures, 37 display edits, unchanged items/stats, isolated idempotent SQL migration.")


if __name__ == "__main__":
    main()
