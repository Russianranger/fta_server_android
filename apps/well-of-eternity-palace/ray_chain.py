"""Restore the native Glacial Ray chain and retire only its SQL spell definitions."""
from pathlib import Path
import argparse
import math
import struct
import sys
from palace_audit import REPO, common
import ray_revision as delivery

ROOT = Path(r"G:\WoW Stuff\Tools-master\Well_Of_Eternity_Ray_Chain_20261009")
IDS = (820089, 920089, 920090, 939125, 939126, 939127, 939141)
SQL = Path("data/sql/updates/pending_db_world/rev_20261010080000_glacial_ray_native_chain_zz_custom.sql")
BOSS = Path("src/server/scripts/Custom/WellOfEternity/boss_fta_azshara.cpp")
SOURCES = [BOSS, BOSS.with_name("well_of_eternity_raid.h"), BOSS.with_name("AzsharaRayGeometry.h"), SQL,
           Path("apps/well-of-eternity-palace/ray_chain.py"),
           Path("apps/well-of-eternity-palace/ray_chain_verify.py"),
           Path("apps/well-of-eternity-palace/Ray_Chain.md")]
delivery.ROOT = ROOT
delivery.DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Well_Of_Eternity_Ray_Chain_20261009")
delivery.BASE = "add9e1919bc455b83a5af7742ac61e7b67c0f1c6"
delivery.SQL, delivery.SOURCES = SQL, SOURCES


def patch(raw, label, kind, target, overrides, columns):
    table = common.DBC("Spell", raw)
    assert len(columns) == len(table.fields)
    assert set(IDS) <= table.rows.keys()
    # Every removed override already has an equivalent DBC definition, including unused legacy rays/the marker.
    for override in overrides:
        for column, field in zip(columns, table.fields):
            current, expected = override[column], table.rows[override["ID"]][field[0]]
            assert (math.isclose(current, expected, rel_tol=1e-6, abs_tol=1e-6)
                    if isinstance(current, (int, float)) else current == expected), (label, override["ID"], column)
    assert table.rows[920089]["SpellVisualID[0]"] == 950003
    assert table.rows[920089]["EffectTriggerSpell[0]"] == 920090
    assert table.rows[920089]["EffectAuraPeriod[0]"] == 400
    assert table.rows[920090]["SpellVisualID[0]"] == 950002
    assert table.rows[920090]["Effect[1]"] == 2
    assert table.rows[920090]["EffectRealPointsPerLevel[1]"] == 0
    changes = {"EffectBasePoints[1]": 649, "EffectDieSides[1]": 1}
    fields = {f[0]: (i * 4, f[2]) for i, f in enumerate(table.fields)}
    result, allowed = bytearray(raw), set()
    for start in range(20, 20 + len(table.records) * table.size, table.size):
        if struct.unpack_from("<I", raw, start)[0] != 920090:
            continue
        for name, value in changes.items():
            offset, fmt = fields[name]
            struct.pack_into("<" + fmt, result, start + offset, value)
            allowed.update(range(start + offset, start + offset + 4))
    assert allowed and len(raw) == len(result)
    assert {i for i, (a, b) in enumerate(zip(raw, result)) if a != b} <= allowed
    result = bytes(result)
    final = common.DBC("Spell", result)
    assert final.rows[920090] == dict(table.rows[920090], **changes)
    path = ROOT / "DBCs" / ("Spell_" + common.sha(result) + ".dbc")
    common.publisher.install_bytes(path, result)
    return dict(label=label, kind=kind, name="Spell", member="DBFilesClient\\Spell.dbc", path=str(path),
                target=str(target), before_sha256=common.sha(raw), sha256=common.sha(result),
                allowed_byte_offsets=sorted(allowed), unrelated_records_preserved=True,
                rows={i: final.rows[i] for i in IDS})


def prepare():
    ROOT.mkdir(parents=True, exist_ok=True)
    with common.connect() as connection, connection.cursor() as cursor:
        cursor.execute("SHOW COLUMNS FROM spell_dbc")
        columns = [r["Field"] for r in cursor.fetchall()]
        cursor.execute("SELECT * FROM spell_dbc WHERE ID IN (" + ",".join(map(str, IDS)) + ")")
        overrides = cursor.fetchall()
        cursor.execute("SELECT ID FROM spell_dbc WHERE Name_Lang_enUS LIKE '%Glacial Ray%'")
        assert {r["ID"] for r in cursor.fetchall()} <= set(IDS), "Review another Glacial Ray override"
    common.save(ROOT / "Overrides_Before.json", overrides)
    plan, protected, dependencies = [], [], []
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as effective:
            raw, source = effective.read("DBFilesClient\\Spell.dbc")
            assert Path(source).name.lower() == "patch-i.mpq"
            plan.append(patch(raw, label, "client", root / "Data/Patch-I.mpq", overrides, columns))
            for name in ("CreatureDisplayInfo", "SpellVisual"):
                raw, source = effective.read("DBFilesClient\\" + name + ".dbc")
                if name == "SpellVisual":
                    visual = common.DBC(name, raw)
                    assert visual.rows[950003]["ChannelKit"] == 950008
                    plan.append(patch_visual(raw, label, "client", root / "Data/Patch-I.mpq"))
                    kit = common.DBC("SpellVisualKit", effective.read("DBFilesClient\\SpellVisualKit.dbc")[0])
                    fx = common.DBC("SpellVisualEffectName", effective.read("DBFilesClient\\SpellVisualEffectName.dbc")[0])
                    assert kit.rows[214]["ChestEffect"] == 214
                    assert fx.rows[214]["FileName"].lower() == "spells\\ice_impactdd_med_chest.mdx"
                    # Native .mdx DBC paths resolve to their .m2 archive member in the 3.3.5a client.
                    model, model_source = effective.read("Spells\\Ice_ImpactDD_Med_Chest.m2")
                    if model is None and label == "ashes_updates":
                        # The delta-only update folder inherits stock/earlier assets from the complete client.
                        with common.Effective(common.CLIENTS["ashes_client"]) as complete:
                            model, model_source = complete.read("Spells\\Ice_ImpactDD_Med_Chest.m2")
                    assert model and model[:4] == b"MD20"
                    dependencies.append(dict(label=label, beam=visual.rows[950003], impact_kit=kit.rows[214],
                                             impact_effect=fx.rows[214], model_source=str(model_source),
                                             model_sha256=common.sha(model)))
                    continue
                protected.append(dict(label=label, kind="client", name=name,
                                      member="DBFilesClient\\" + name + ".dbc", path=str(source),
                                      sha256=common.sha(raw)))
            for name in ("SpellDuration", "SpellCastTimes"):
                raw, _ = effective.read("DBFilesClient\\" + name + ".dbc")
                table = common.DBC(name, raw)
                common.save(ROOT / (label + "_" + name + "_reference.json"), table.rows[32 if name == "SpellDuration" else 19])
    for label, root in common.SERVERS.items():
        path = root / "Data/dbc/Spell.dbc"
        plan.append(patch(path.read_bytes(), label, "server", path, overrides, columns))
        for name in ("CreatureDisplayInfo", "SpellVisual"):
            path = root / "Data/dbc" / (name + ".dbc")
            if name == "SpellVisual":
                plan.append(patch_visual(path.read_bytes(), label, "server", path))
                continue
            protected.append(dict(label=label, kind="server", name=name, path=str(path), sha256=common.digest(path)))
    common.save(ROOT / "Plan.json", dict(tables=plan, protected=protected, dependencies=dependencies,
                sql=str(REPO / SQL), sql_sha256=common.digest(REPO / SQL)))
    print("Prepared six client/server pairs: 650 base damage, beam 950003, native chest impact on 950002",
          flush=True)


def patch_visual(raw, label, kind, target):
    table = common.DBC("SpellVisual", raw)
    row = table.rows[950002]
    assert (row["ImpactKit"], row["StateKit"]) in ((0, 950005), (214, 0))
    changes = {"ImpactKit": 214, "StateKit": 0}
    fields = {f[0]: (i * 4, f[2]) for i, f in enumerate(table.fields)}
    result, allowed = bytearray(raw), set()
    for start in range(20, 20 + len(table.records) * table.size, table.size):
        if struct.unpack_from("<I", raw, start)[0] != 950002:
            continue
        for name, value in changes.items():
            offset, fmt = fields[name]
            struct.pack_into("<" + fmt, result, start + offset, value)
            allowed.update(range(start + offset, start + offset + 4))
    assert allowed and {i for i, (a, b) in enumerate(zip(raw, result)) if a != b} <= allowed
    result = bytes(result)
    final = common.DBC("SpellVisual", result)
    assert final.rows[950002] == dict(row, **changes)
    assert final.records[950003] == table.records[950003]
    path = ROOT / "DBCs" / ("SpellVisual_" + common.sha(result) + ".dbc")
    common.publisher.install_bytes(path, result)
    return dict(label=label, kind=kind, name="SpellVisual", member="DBFilesClient\\SpellVisual.dbc", path=str(path),
                target=str(target), before_sha256=common.sha(raw), sha256=common.sha(result),
                allowed_byte_offsets=sorted(allowed), unrelated_records_preserved=True,
                rows={950002: final.rows[950002], 950003: final.rows[950003]})


def publish():
    # The existing publisher verifies unrelated archive blocks and all source/DBC preimages before replacement.
    delivery.publish()
    plan = common.load(ROOT / "Plan.json")
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as effective:
            for row in plan["protected"]:
                if row["kind"] == "client" and row["label"] == label:
                    assert common.sha(effective.read(row["member"])[0]) == row["sha256"]
    print("CreatureDisplayInfo tables and parent beam 950003 remain unchanged in every deployment", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "verify", "stage", "build", "publish"))
    mode = parser.parse_args().mode
    if mode == "verify":
        import ray_chain_verify
        ray_chain_verify.main()
    else:
        {"prepare": prepare, "stage": delivery.stage, "build": delivery.build, "publish": publish}[mode]()
