"""Scoped Azshara carrier, visual-aura and post-encounter timeway repair."""
from pathlib import Path
import argparse
import re
import struct
import sys

from palace_audit import REPO, common
import palace_stability as previous
import ray_revision as delivery

PRIOR_ROOT = previous.ROOT
ROOT = Path(r"G:\WoW Stuff\Tools-master\Well_Of_Eternity_Ray_Bomb_20261010")
SQL = Path("data/sql/updates/pending_db_world/rev_20261010110000_well_ray_bomb_conduit_zz_custom.sql")
BOSS = Path("src/server/scripts/Custom/WellOfEternity/boss_fta_azshara.cpp")
VISUAL = 939146
TABLES = ("Spell", "SpellVisual", "SpellVisualKit", "SpellVisualEffectName")
SOURCES = [BOSS, BOSS.with_name("instance_fta_well_of_eternity.cpp"), SQL] + [
    Path("apps/well-of-eternity-palace") / name for name in
    ("ray_chain_verify.py", "ray_bomb.py", "Ray_Bomb.md")]

delivery.ROOT = previous.ROOT = ROOT
delivery.DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Well_Of_Eternity_Ray_Bomb_20261010")
delivery.BASE = "0f2ef133ee51470843a2c910b5bd071b2bb9c76d"
delivery.SQL = previous.SQL = SQL
delivery.SOURCES = previous.SOURCES = SOURCES


def table(name, raw, label, kind, target):
    before, after = common.DBC(name, raw), common.DBC(name, raw)
    assert VISUAL not in before.rows, (label, name, "ID already allocated; review before preparing again")
    if name == "Spell":
        # Use the native Arcane Sphere passive, without its periodic damage trigger.
        row = dict(before.rows[44263], ID=VISUAL, **{
            "Name_Lang[0]": "Palace Arcane Bomb Visual", "EffectAura[0]": 4,
            "EffectAuraPeriod[0]": 0, "EffectTriggerSpell[0]": 0, "SpellVisualID[0]": VISUAL})
        assert row["Effect[0]"] == 6 and row["ImplicitTargetA[0]"] == 1 and row["DurationIndex"] == 21
    elif name == "SpellVisual":
        row = dict(before.rows[9914], ID=VISUAL, StateKit=VISUAL)
    elif name == "SpellVisualKit":
        row = dict(before.rows[8394], ID=VISUAL, ChestEffect=VISUAL)
        assert row["StartAnimID"] == row["AnimID"] == -1
    else:
        row = dict(before.rows[3773], ID=VISUAL, Name="Palace Arcane Bomb state",
                   FileName=previous.PRIVATE+"Sphere.mdx", Scale=1.0)
    after.put(row)
    final = after.encode()
    result = common.DBC(name, final)
    assert all(result.records[i] == record for i, record in before.records.items())
    assert result.strings.startswith(before.strings)
    path = ROOT / "DBCs" / (name+"_"+common.sha(final)+".dbc")
    common.publisher.install_bytes(path, final)
    return dict(name=name, label=label, kind=kind, member="DBFilesClient\\"+name+".dbc",
                target=str(target), path=str(path), before_sha256=common.sha(raw), sha256=common.sha(final))


def prepare():
    baseline = {}
    with common.connect() as connection, connection.cursor() as cursor:
        for name, predicate in (("gameobject", "guid=9390102"),
                                ("creature_template_model", "CreatureID=939036"),
                                ("creature_template_addon", "entry=939036"),
                                ("spell_dbc", "ID IN (920089,920090,939123,939146)")):
            cursor.execute(f"SELECT * FROM `{name}` WHERE {predicate}")
            baseline[name] = cursor.fetchall()
        assert not baseline["creature_template_addon"], "Preserve/review any newly authored bomb addon"
        assert {r["ID"] for r in baseline["spell_dbc"]} == {939123}
        assert baseline["creature_template_model"][0]["CreatureDisplayID"] == 939142
    common.save(ROOT / "Baseline.json", baseline)
    plan = []
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as effective:
            for name in TABLES:
                raw, source = effective.read("DBFilesClient\\"+name+".dbc")
                assert Path(source).name.lower() == "patch-i.mpq"
                plan.append(table(name, raw, label, "client", root / "Data/Patch-I.mpq"))
    for label, root in common.SERVERS.items():
        for name in TABLES:
            path = root / "Data/dbc" / (name+".dbc")
            plan.append(table(name, path.read_bytes(), label, "server", path))
    # Reuse the isolated stock Wrath art, including byte-exact textures/alpha and the accepted impact.
    assets = []
    for original in common.load(PRIOR_ROOT / "Plan.json")["assets"]:
        if not original["member"].startswith(previous.PRIVATE):
            continue
        row = dict(original)
        row["path"] = str(ROOT / "Loose" / row["member"])
        common.copy(original["path"], row["path"])
        row["before_sha256"] = row["sha256"]
        assets.append(row)
    common.save(ROOT / "Plan.json", dict(tables=plan, assets=assets, protected=[],
        sql=str(REPO / SQL), sql_sha256=common.digest(REPO / SQL)))
    print("Prepared harmless native visual aura for six DBC destinations; existing records are unchanged", flush=True)


def verify_sql():
    statements = [s.strip() for s in re.sub(r"(?m)^\s*--.*$", "", (REPO / SQL).read_text()).split(";") if s.strip()]
    names = {"gameobject": ("guid", 9390102), "creature_template_model": ("CreatureID", 939036),
             "creature_template_addon": ("entry", 939036)}
    baseline = common.load(ROOT / "Baseline.json")
    with common.connect() as connection, connection.cursor() as cursor:
        columns = {}
        for name in names:
            cursor.execute(f"SHOW COLUMNS FROM `{name}`")
            columns[name] = [r["Field"] for r in cursor.fetchall()]
            cursor.execute(f"CREATE TEMPORARY TABLE `_ray_bomb_{name}` LIKE `{name}`")
            cursor.execute(f"INSERT INTO `_ray_bomb_{name}` SELECT * FROM `{name}`")
        expected = dict(baseline)
        expected["gameobject"] = [dict(baseline["gameobject"][0], position_x=3456.81,
                                     position_y=-5240.0, position_z=230.57)]
        expected["creature_template_model"] = [dict(r, CreatureDisplayID=11686)
                                               for r in baseline["creature_template_model"]]
        expected["creature_template_addon"] = [dict(entry=939036, path_id=0, mount=0, bytes1=0,
                                                   bytes2=0, emote=0, visibilityDistanceType=0, auras=str(VISUAL))]
        for _ in range(2):
            for statement in statements:
                for name in names:
                    statement = statement.replace(f"`{name}`", f"`_ray_bomb_{name}`")
                cursor.execute(statement)
            for name, (key, identity) in names.items():
                cursor.execute(f"SELECT * FROM `_ray_bomb_{name}` WHERE `{key}`={identity}")
                assert cursor.fetchall() == expected[name], name
                equals = " AND ".join(f"(a.`{c}` <=> b.`{c}`)" for c in columns[name])
                join = f"a.`{key}`=b.`{key}`" + (" AND a.Idx=b.Idx" if name == "creature_template_model" else "")
                cursor.execute(f"SELECT COUNT(*) AS n FROM `{name}` a LEFT JOIN `_ray_bomb_{name}` b ON {join} "
                               f"WHERE a.`{key}`<>{identity} AND NOT ({equals})")
                assert cursor.fetchone()["n"] == 0
                cursor.execute(f"SELECT (SELECT COUNT(*) FROM `_ray_bomb_{name}`)"
                               f"-(SELECT COUNT(*) FROM `{name}`) AS n")
                assert cursor.fetchone()["n"] == int(name == "creature_template_addon")
                cursor.execute(f"SELECT * FROM `{name}` WHERE `{key}`={identity}")
                assert list(cursor.fetchall()) == baseline[name], "Live table changed during isolated test"
    common.save(ROOT / "SQL_Verification.json", dict(passed=True, isolated_runs=2,
        unrelated_rows_and_fields_preserved=True, no_spell_overrides=True))


def verify():
    import palace_verify
    import palace_stability_verify
    import ray_chain_verify
    palace_verify.ROOT = palace_stability_verify.ROOT = ray_chain_verify.ROOT = ROOT
    palace_verify.lint(sql_paths=[REPO / SQL], cpp_paths=[REPO / p for p in SOURCES if p.suffix == ".cpp"])
    verify_sql()
    plan = common.load(ROOT / "Plan.json")
    for row in plan["tables"]:
        if row["kind"] == "server":
            raw = Path(row["target"]).read_bytes()
        else:
            with common.Effective(common.CLIENTS[row["label"]]) as effective:
                raw = effective.read(row["member"])[0]
        assert common.sha(raw) == row["before_sha256"]
        before = common.DBC(row["name"], raw)
        after = common.DBC(row["name"], Path(row["path"]).read_bytes())
        assert set(after.rows)-set(before.rows) == {VISUAL}
        assert all(after.records[i] == r for i, r in before.records.items())
        assert after.strings.startswith(before.strings)
        if row["name"] == "Spell":
            spell = after.rows[VISUAL]
            assert [spell[f"Effect[{i}]"] for i in range(3)] == [6, 0, 0]
            assert spell["EffectAura[0]"] == 4 and spell["EffectAuraPeriod[0]"] == 0
            assert spell["EffectTriggerSpell[0]"] == 0 and spell["SpellVisualID[0]"] == VISUAL
            ray = after.rows[920090]
            assert ray["EffectBasePoints[1]"] == 649 and ray["EffectRadiusIndex[1]"] == 12
    assets = {r["member"].lower(): r for r in plan["assets"]}
    for row in assets.values():
        raw = Path(row["path"]).read_bytes()
        assert common.sha(raw) == row["sha256"]
        if row["member"].lower().endswith(".blp"):
            assert previous.blp_proof(raw) == row["alpha_mips"]
        elif row["member"].lower().endswith(".m2"):
            assert all(r["filename"].lower() in assets for r in previous.textures(raw) if r["type"] == 0)
    sphere = Path(assets[(previous.PRIVATE+"Sphere.m2").lower()]["path"]).read_bytes()
    assert struct.unpack_from("<II", sphere, 36) == (0, 0), "Audit assumption changed"
    source = (REPO / BOSS.with_name("instance_fta_well_of_eternity.cpp")).read_text()
    assert "PalaceConduit = { 3456.81f, -5240.0f, 230.57f, 0.0f }" in source
    assert "Palace = { 3487.29f, -5194.99f, 229.949f, 4.79f }" in source
    assert "instance->SummonGameObject(GO_TRANSIT_DEVICE, PalaceConduit," in source
    ray_chain_verify.native()
    palace_stability_verify.native()
    common.save(ROOT / "Verification.json", dict(passed=True, isolated_sql_runs=2,
        native_immunity_gate_and_all_effects=True, existing_dbc_records_byte_exact=True,
        private_native_art_and_alpha_preserved=True, no_new_spell_overrides=True,
        source_hashes={str(p): common.digest(REPO / p) for p in SOURCES}, in_game_verified=False))
    print("Passed targeting, projectile lifecycle, SQL, DBC and asset checks", flush=True)


def verify_installed():
    plan, receipt = common.load(ROOT / "Plan.json"), common.load(ROOT / "Published.json")
    assert all(common.digest(r["path"]) == r["sha256"] for r in receipt["files"])
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as effective:
            for row in [r for r in plan["tables"] if r["kind"] == "client" and r["label"] == label]+plan["assets"]:
                assert common.sha(effective.read(row["member"])[0]) == row["sha256"]
    with common.connect() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT position_x,position_y,position_z FROM gameobject WHERE guid=9390102")
        assert cursor.fetchone() == dict(position_x=3456.81, position_y=-5240.0, position_z=230.57)
        cursor.execute("SELECT CreatureDisplayID FROM creature_template_model WHERE CreatureID=939036 AND Idx=0")
        assert cursor.fetchone()["CreatureDisplayID"] == 11686
        cursor.execute("SELECT auras FROM creature_template_addon WHERE entry=939036")
        assert cursor.fetchone()["auras"] == str(VISUAL)
        cursor.execute("SELECT ID FROM spell_dbc WHERE ID IN (920089,920090,939146)")
        assert not cursor.fetchall()
    common.save(ROOT / "Final_Verification.json", dict(passed=True, live_sql_verified=True,
        installed_hashes_verified=True, gameplay_verified=False))
    print("Installed files, effective client members and live SQL verified", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "verify", "stage", "build", "publish", "verify-installed"))
    mode = parser.parse_args().mode
    {"prepare": prepare, "verify": verify, "stage": previous.stage, "build": delivery.build,
     "publish": previous.publish, "verify-installed": verify_installed}[mode]()
