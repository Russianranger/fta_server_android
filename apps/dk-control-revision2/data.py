"""Narrow revision of DK control visuals/data; preserve each deployment's unrelated rows."""
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/dk-control"))
import control_data as original

ROOT = Path(r"G:\WoW Stuff\Tools-master\DK_Control_Revision2_20261009")
DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\DK_Control_Revision2_20261009")
MIGRATION = REPO / "data/sql/updates/pending_db_world/rev_20261009210000_dk_control_revision2_zz_custom.sql"
DBC, Effective = original.DBC, original.Effective
CLIENTS, SERVERS = original.CLIENTS, original.SERVERS
save, load, sha = original.save, original.load, original.sha
publisher, lease, shared = original.publisher, original.lease, original.shared
GRASP, HOOK, STUN, PULL = 979610, 979613, 979614, 979615
TABLES = ("Spell", "SpellVisual", "SpellVisualKit")
BASE = "21310c37e0"


def author(tables):
    spells, visuals, kits = (tables[n].rows for n in TABLES)
    grasp = dict(spells[GRASP], Targets=2, AttributesExC=0x70000)
    grasp["SpellVisualID[0]"] = GRASP
    grasp["Description_Lang[0]"] = (
        "Shadowy tendrils pull enemies within 20 yards to a hostile or friendly target. "
        "Target yourself to gather them at your position. Requires line of sight. "
        "Bosses and enemies immune to Death Grip cannot be pulled.")
    hook = dict(spells[HOOK], Speed=50.0)
    hook["Description_Lang[0]"] = (
        "Throw your chained weapon at an enemy up to 35 yards away. On impact, stun them for 1 sec "
        "if possible and pull yourself through a low arc, landing on the approach side. "
        "Requires line of sight and a clear path.")
    stun = dict(spells[STUN], Attributes=0x04000010)
    stun["Name_Lang[0]"] = "Gravehook"
    stun["SpellVisualID[0]"] = STUN
    movement = dict(spells[HOOK], ID=PULL, Attributes=0x180, RecoveryTime=0, Speed=36.0,
                    StartRecoveryCategory=0, StartRecoveryTime=0)
    movement["Name_Lang[0]"] = "Gravehook - Chain Pull"
    movement["Description_Lang[0]"] = ""
    movement["SpellVisualID[0]"] = PULL
    # Dedicated composite visuals; stock Death Grip, Heroic Throw, Garrote and Bash are untouched.
    grasp_visual = dict(visuals[10906], ID=GRASP, CastKit=GRASP, StateKit=0)
    throw_visual = dict(visuals[13222], ID=HOOK, PrecastKit=0, CastKit=979616, ImpactKit=979617)
    pull_visual = dict(visuals[HOOK], ID=PULL)
    stun_visual = dict(visuals[679], ID=STUN, CastKit=0, ImpactKit=0, TargetImpactKit=0, StateKit=STUN)
    cast_kit = dict(kits[10054], ID=GRASP)
    chain_kit = dict(kits[HOOK], AnimID=-1)
    throw_kit = dict(kits[172], ID=979616)
    # The native chain is caster-to-target, concurrent with the equipped-weapon missile.
    # It is not a simulated tether attached to the moving missile object.
    for stem in ("CharProc", "CharParamZero", "CharParamOne", "CharParamTwo", "CharParamThree"):
        throw_kit[stem+"[1]"] = kits[HOOK][stem+"[0]"]
    return dict(Spell=[grasp, hook, stun, movement],
                SpellVisual=[grasp_visual, throw_visual, pull_visual, stun_visual],
                SpellVisualKit=[cast_kit, chain_kit, dict(kits[33], ID=STUN), throw_kit,
                                dict(kits[220], ID=979617)])


def merge(label, name, raw, rows, source, target, kind):
    table = DBC(name, raw)
    before = load(ROOT / "Baseline.json")[name]
    for row in rows:
        identity = row["ID"]
        assert table.rows.get(identity) in (before.get(str(identity)), row), (label, name, identity, "drift")
        if table.rows.get(identity) != row:
            table.put(row)
    encoded = table.encode()
    check = DBC(name, encoded)
    owned = {r["ID"] for r in rows}
    assert all(check.records[i] == record for i, record in table.original_records.items() if i not in owned)
    assert bytes(check.strings).startswith(bytes(DBC(name, raw).strings))
    assert all(check.rows[r["ID"]] == r for r in rows)
    path = ROOT / "DBCs" / (name + "_" + sha(encoded) + ".dbc")
    publisher.install_bytes(path, encoded)
    return dict(label=label, table=name, kind=kind, source=str(source), target=str(target),
                member="DBFilesClient\\" + name + ".dbc", before_sha256=sha(raw), sha256=sha(encoded),
                path=str(path), owned_ids=sorted(owned), unrelated_records_exact=True)


def main():
    assert not (ROOT / "Plan.json").exists(), "Never overwrite reviewed evidence"
    assert not shared.query(f"SELECT ID FROM spell_dbc WHERE ID={PULL}"), "New helper ID collision"
    changes, protected = [], []
    with lease("client-archive-write"), lease("server-dbc-write"):
        for label, client in CLIENTS.items():
            with Effective(client) as effective:
                tables = {n: DBC(n, effective.read("DBFilesClient\\"+n+".dbc")[0]) for n in TABLES}
                if label == "chromiecraft":
                    rows = author(tables)
                    for name, records in rows.items():
                        for row in records:
                            if row["ID"] not in ({GRASP,HOOK,STUN} if name == "Spell" else {HOOK}):
                                assert row["ID"] not in tables[name].rows, (name, row["ID"], "new ID collision")
                    save(ROOT / "Baseline.json", {n: {r["ID"]: tables[n].rows.get(r["ID"])
                                                      for r in records} for n, records in rows.items()})
                    fields = tables["Spell"].fields
                for name in TABLES:
                    raw, source = effective.read("DBFilesClient\\"+name+".dbc")
                    changes.append(merge(label, name, raw, rows[name], source, client/"Data/Patch-I.mpq", "client"))
                for member in (r"DBFilesClient\CreatureDisplayInfo.dbc", r"DBFilesClient\ItemDisplayInfo.dbc",
                               r"DBFilesClient\SpellIcon.dbc", r"DBFilesClient\SpellChainEffects.dbc"):
                    raw, _ = effective.read(member)
                    protected.append(dict(label=label, member=member, sha256=sha(raw)))
        for label, server in SERVERS.items():
            for name in TABLES:
                path = server / "Data/dbc" / (name+".dbc")
                changes.append(merge(label, name, path.read_bytes(), rows[name], path, path, "server"))
    columns = [r["Field"] for r in shared.query("SHOW COLUMNS FROM spell_dbc")]
    assert len(columns) == len(fields) == 234
    text = "-- DK control: explicit anchors, equipped-weapon throw and impact-triggered arcing pull.\nSTART TRANSACTION;\n"
    text += "DELETE FROM `spell_dbc` WHERE `ID` IN (979610,979613,979614,979615);\n"
    text += "INSERT INTO `spell_dbc` (" + ", ".join("`"+c+"`" for c in columns) + ") VALUES\n"
    text += ",\n".join("(" + ", ".join(shared.literal(r[f[0]]) for f in fields) + ")" for r in rows["Spell"]) + ";\n"
    text += "DELETE FROM `spell_script_names` WHERE `spell_id` = 979615;\n"
    text += "INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES\n"
    text += "(979615, 'spell_dk_gravehook_pull');\nCOMMIT;\n"
    publisher.install_bytes(MIGRATION, text.encode())
    save(ROOT / "Owned_Rows.json", rows)
    save(ROOT / "Plan.json", dict(tables=changes, protected=protected, assets=[], sql=str(MIGRATION),
                                  sql_sha256=sha(MIGRATION.read_bytes()), gameplay_verified=False))
    print("Prepared", len(changes), "DBC merges; stock spells, Wraith Walk and unrelated rows preserved")


if __name__ == "__main__":
    main()
