"""Prepare the narrow Gravehook airborne / Earthquake attachment correction."""
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra as common

ROOT = Path(r"G:\WoW Stuff\Tools-master\DK_Gravehook_Earthquake_20261009")
DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\DK_Gravehook_Earthquake_20261009")
SOURCE = REPO / "src/server/scripts/Custom/dk_control.cpp"
CLIENTS, SERVERS = common.CLIENTS, common.SERVERS
DBC, Effective, publisher, lease = common.DBC, common.Effective, common.publisher, common.lease
save, load, digest, sha, copy = common.save, common.load, common.digest, common.sha, common.copy
TABLE = "SpellVisualKitModelAttach"
MEMBER = "DBFilesClient\\" + TABLE + ".dbc"
REMOVED = {950000, 950001}
RANKS = set(range(883258, 883263))
EARTHQUAKES = RANKS | {883256, 883257}
VISUALS = {950006, 983257, 983258}
PROTECTED_TABLES = ("Spell", "SpellVisual", "SpellVisualKit", "SpellVisualEffectName", "SpellRange",
                    "SpellRuneCost", "CreatureDisplayInfo", "ItemDisplayInfo", "SpellIcon")


def database():
    with common.connect() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT * FROM spell_dbc WHERE ID BETWEEN 883256 AND 883262 OR ID IN (979613,979615) "
                       "ORDER BY ID")
        spells = cursor.fetchall()
        cursor.execute("SELECT * FROM spellvisual_dbc WHERE ID IN (950006,983257,983258) ORDER BY ID")
        visuals = cursor.fetchall()
        cursor.execute("SELECT * FROM spell_script_names WHERE spell_id IN (979613,979615) ORDER BY spell_id")
        scripts = cursor.fetchall()
        cursor.execute("SELECT * FROM spell_ranks WHERE first_spell_id=883258 ORDER BY `rank`")
        ranks = cursor.fetchall()
    assert {r["spell_id"] for r in ranks} == RANKS and [r["rank"] for r in ranks] == list(range(1, 6))
    return dict(spells=spells, visuals=visuals, scripts=scripts, ranks=ranks)


def audit(tables, db):
    spells, visuals, kits, effects = (tables[n].rows for n in PROTECTED_TABLES[:4])
    users = {r["ID"] for r in visuals.values() if any(v == 950014 for k, v in r.items() if "Kit" in k)}
    assert users == VISUALS, ("Shared casting kit", users)
    users = {r["ID"] for r in spells.values() if any(r[f"SpellVisualID[{i}]"] in VISUALS for i in (0, 1))}
    assert users == EARTHQUAKES, ("Unexpected spell users", users)
    assert {r["ID"] for r in spells.values() if r["SpellClassSet"] == 11
            and "earthquake" in r["Name_Lang[0]"].lower()} == EARTHQUAKES
    for row in db["spells"]:
        if row["ID"] in EARTHQUAKES:
            assert row["SpellVisualID_1"] == spells[row["ID"]]["SpellVisualID[0]"]
    for row in db["visuals"]:
        assert row == visuals[row["ID"]]
    assert all(spells[i]["SpellVisualID[0]"] == 983258 for i in RANKS)
    assert all(visuals[i]["PrecastKit"] == 950014 and visuals[i]["CastKit"] == 950015 for i in VISUALS)
    assert kits[950014]["LeftHandEffect"] == kits[950014]["RightHandEffect"] == 950011
    assert effects[950011]["FileName"].lower() == r"spells\nature_precast_low_hand.mdx"
    assert abs(effects[950011]["Scale"] - 0.6) < 1e-6 and effects[950012]["Scale"] == 0.25
    assert visuals[983258]["PersistentAreaKit"] == 983258 and kits[983258]["WorldEffect"] == 983258


def patch(label, kind, raw, target, missing=False):
    table = DBC(TABLE, raw)
    assert {r["ID"] for r in table.rows.values() if r["ParentSpellVisualKitID"] == 950014} == REMOVED
    removed = {i: table.rows[i] for i in REMOVED}
    assert removed[950000]["SpellVisualEffectNameID"] == 950014
    assert removed[950001]["SpellVisualEffectNameID"] == 950015
    for identity in REMOVED:
        del table.records[identity]
        del table.rows[identity]
    output = table.encode()
    check = DBC(TABLE, output)
    assert set(table.original_records) - set(check.records) == REMOVED
    assert all(check.records[i] == r for i, r in table.original_records.items() if i not in REMOVED)
    assert check.strings == table.strings and len(output) == len(raw) - 2 * table.size
    path = ROOT / "DBCs" / (TABLE + "_" + sha(output) + ".dbc")
    publisher.install_bytes(path, output)
    return dict(label=label, kind=kind, table=TABLE, member=MEMBER, path=str(path), target=str(target),
                sha256=sha(output), before_sha256=None if missing else sha(raw), removed=removed,
                unrelated_records_exact=True)


def prepare():
    assert not (ROOT / "Plan.json").exists(), "Preserve the reviewed baseline"
    db = database()
    tables, protected, binaries, mirrors = [], [], [], []
    with lease("client-archive-write"), lease("server-dbc-write"):
        seed = None
        for label, root in CLIENTS.items():
            with Effective(root) as effective:
                graph = {}
                for name in PROTECTED_TABLES:
                    member = "DBFilesClient\\" + name + ".dbc"
                    raw, source = effective.read(member)
                    assert raw is not None, member
                    protected.append(dict(label=label, member=member, sha256=sha(raw)))
                    if name in PROTECTED_TABLES[:4]:
                        graph[name] = DBC(name, raw)
                audit(graph, db)
                raw, source = effective.read(MEMBER)
                assert Path(source).name.lower() == "patch-i.mpq"
                seed = raw if seed is None else seed
                tables.append(patch(label, "client", raw, root / "Data/Patch-I.mpq"))
                member = r"Spells\FTA_Earthquake_Third\shaman_earthquake_new.m2"
                protected.append(dict(label=label, member=member, sha256=sha(effective.read(member)[0])))
            for name in ("Wow.exe", "WarcraftXL.dll"):
                path = root / name
                if path.exists():
                    protected.append(dict(path=str(path), sha256=digest(path)))
        for label, root in SERVERS.items():
            path = root / "Data/dbc" / (TABLE + ".dbc")
            tables.append(patch(label, "server", path.read_bytes() if path.exists() else seed,
                                path, not path.exists()))
            for name in PROTECTED_TABLES:
                path = root / "Data/dbc" / (name + ".dbc")
                if path.exists():
                    protected.append(dict(path=str(path), sha256=digest(path)))
            path = root / "worldserver.exe"
            binaries.append(dict(path=str(path), sha256=digest(path)))
            path = root / "Source/AzerothCore" / SOURCE.relative_to(REPO)
            mirrors.append(dict(path=str(path), sha256=digest(path)))
    save(ROOT / "Database_Before.json", db)
    save(ROOT / "Plan.json", dict(tables=tables, protected=protected, before_binaries=binaries,
        source_mirrors=mirrors, source_sha256=digest(SOURCE), gameplay_verified=False))
    print("Prepared six attachment tables; all five player ranks and both legacy variants verified", flush=True)


def build():
    recipe = common.module("airborne_build", REPO / "apps/dk-tier6/build_server.py")
    recipe.ROOT = DELIVERY / "Server"
    recipe.save = lambda name, value: save(recipe.ROOT / name, value)
    recipe.main()


if __name__ == "__main__":
    {"prepare": prepare, "build": build}[sys.argv[1]]()
