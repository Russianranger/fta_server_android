"""Read installed progression, raid item budgets and native druid model dependencies."""

from pathlib import Path
import json
import struct
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra as common

ROOT = Path(r"G:\WoW Stuff\Tools-master\Well_Of_Eternity_T6_20261010")


def capture():
    queries = {
        "access": "SELECT * FROM dungeon_access_template WHERE map_id IN (939,564,534)",
        "instance": "SELECT * FROM instance_template WHERE map IN (939,564,534)",
        "creatures": "SELECT * FROM creature_template WHERE entry BETWEEN 939000 AND 939099 OR "
        "entry IN (22887,22898,22841,22871,22948,22856,22947,22917,23426)",
        "spawns": "SELECT * FROM creature WHERE map IN (939,564)",
        "objects": "SELECT * FROM gameobject_template WHERE entry BETWEEN 939000 AND 939099",
        "creature_loot": "SELECT * FROM creature_loot_template WHERE Entry BETWEEN 939000 AND 939999 OR "
        "Entry IN (22887,22898,22841,22871,22948,22856,22947,22917,23426)",
        "gameobject_loot": "SELECT * FROM gameobject_loot_template WHERE Entry BETWEEN 939000 AND 939999",
        "candidates": "SELECT * FROM item_template WHERE entry BETWEEN 124100 AND 124400 OR "
        "entry BETWEEN 128030 AND 128150",
        "references": "SELECT * FROM item_template WHERE Quality=4 AND ItemLevel BETWEEN 128 AND 151 "
        "AND RequiredLevel=70 AND class IN (2,4) AND entry<60000",
        "existing_items": "SELECT * FROM item_template WHERE entry BETWEEN 939000 AND 939999",
        "forms": "SELECT * FROM player_shapeshift_model WHERE ShapeshiftID IN (1,5,8)",
        "allocation": "SELECT entry,name FROM item_template WHERE entry BETWEEN 939300 AND 939799",
    }
    result = {}
    with common.connect() as conn, conn.cursor() as cur:
        for name, query in queries.items():
            cur.execute(query)
            result[name] = cur.fetchall()
        refs = {r["Reference"] for key in ("creature_loot", "gameobject_loot") for r in result[key] if r["Reference"]}
        reference_rows = []
        visited = set()
        while refs - visited:
            pending = refs - visited
            visited |= pending
            cur.execute("SELECT * FROM reference_loot_template WHERE Entry IN (" + ",".join(map(str, pending)) + ")")
            rows = cur.fetchall()
            reference_rows += rows
            refs |= {r["Reference"] for r in rows if r["Reference"]}
        result["reference_loot"] = reference_rows
        loot_ids = {
            r["Item"]
            for key in ("creature_loot", "gameobject_loot", "reference_loot")
            for r in result[key]
            if not r["Reference"] and r["Item"]
        }
        cur.execute("SELECT * FROM item_template WHERE entry IN (" + ",".join(map(str, loot_ids)) + ")")
        result["loot_items"] = cur.fetchall()
        de = {r["DisenchantID"] for r in result["references"] if r["DisenchantID"]}
        cur.execute("SELECT * FROM disenchant_loot_template WHERE Entry IN (" + ",".join(map(str, de)) + ")")
        result["disenchant"] = cur.fetchall()
    common.save(ROOT / "Audit/Database.json", result)
    dbc = common.SERVERS["dinklepack"] / "Data/dbc"
    displays = common.DBC("ItemDisplayInfo", (dbc / "ItemDisplayInfo.dbc").read_bytes())
    cdi = common.DBC("CreatureDisplayInfo", (dbc / "CreatureDisplayInfo.dbc").read_bytes())
    cmd = common.DBC("CreatureModelData", (dbc / "CreatureModelData.dbc").read_bytes())
    races = common.DBC("ChrRaces", (dbc / "ChrRaces.dbc").read_bytes())
    selected = {r["displayid"] for key in ("candidates", "existing_items") for r in result[key]}
    common.save(ROOT / "Audit/ItemDisplays.json", {i: displays.rows[i] for i in selected if i in displays.rows})
    forms = []
    with common.Effective(common.CLIENTS["chromiecraft"]) as effective:
        for display_id in sorted({r["ModelID"] for r in result["forms"] if r["ModelID"] >= 970900}):
            display = cdi.rows[display_id]
            model = cmd.rows[display["ModelID"]]
            member = model["ModelName"].replace(".mdx", ".m2").replace(".MDX", ".m2")
            raw, archive = effective.read(member)
            assert raw and raw[:4] == b"MD20", (display_id, member)
            path = ROOT / "Druid/Native" / member.replace("\\", "/")
            common.publisher.install_bytes(path, raw)
            skins = []
            for n in range(struct.unpack_from("<I", raw, 0x44)[0]):
                smember = member[:-3] + f"{n:02d}.skin"
                sraw, sarchive = effective.read(smember)
                assert sraw, (display_id, smember)
                spath = ROOT / "Druid/Native" / smember.replace("\\", "/")
                common.publisher.install_bytes(spath, sraw)
                skins.append(dict(member=smember, path=str(spath), sha256=common.sha(sraw), archive=sarchive))
            forms.append(
                dict(
                    id=display_id,
                    display=display,
                    model=model,
                    member=member,
                    path=str(path),
                    archive=archive,
                    sha256=common.sha(raw),
                    skins=skins,
                    races=sorted({r["RaceID"] for r in result["forms"] if r["ModelID"] == display_id}),
                    particles=struct.unpack_from("<II", raw, 0x128),
                    ribbons=struct.unpack_from("<II", raw, 0x120),
                )
            )
    common.save(ROOT / "Audit/Druid.json", dict(forms=forms, races=races.rows))
    print(json.dumps({k: len(v) for k, v in result.items()}))
    for r in forms:
        print(r["id"], r["races"], r["member"], "particles", r["particles"][0], "ribbons", r["ribbons"][0])


if __name__ == "__main__":
    capture()
