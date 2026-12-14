"""Author only Cobra Shot's range and Hawk Eye's inclusion of its private family flag."""
from pathlib import Path
import json
import struct
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/dk-wraith-scourge"))
import data as shared
from control_build import module
from control_deploy import assert_spell, copy, digest
from verify_database import connect

ROOT = Path(r"G:\WoW Stuff\Tools-master\Hunter_Cobra_Range_20261009")
DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Hunter_Cobra_Range_20261009")
MIGRATION = REPO / "data/sql/updates/pending_db_world/rev_20261009230000_cobra_shot_range_zz_custom.sql"
BOT = REPO / "src/server/game/AI/NpcBots/bot_hunter_ai.cpp"
WXL = Path(r"F:\Desktop\Dinklepack\Source\WarcraftXL")
COBRA, AIMED, FLAG = 601650, 19434, 0x00200000
HOOK = 979613
HOOK_DESCRIPTION = ("Hurl your chained weapon at an enemy, stunning them for 1 sec and pulling yourself toward them.")
HAWK_EYE = (19498, 19499, 19500)
OWNED = (COBRA,) + HAWK_EYE + (HOOK,)
MEMBER = r"DBFilesClient\Spell.dbc"
DBC, Effective, CLIENTS, SERVERS = shared.DBC, shared.Effective, shared.CLIENTS, shared.SERVERS
save, load, sha, lease, publisher = shared.save, shared.load, shared.sha, shared.lease, shared.publisher


def patch(label, kind, raw, target):
    table = DBC("Spell", raw)
    assert all(f[2] in ("I", "i", "f") for f in table.fields)
    offsets = {f[0]: 4 * i for i, f in enumerate(table.fields)}
    assert table.rows[AIMED]["RangeIndex"] == 114
    cobra = table.rows[COBRA]
    assert cobra["SpellClassSet"] == 9 and cobra["DefenseType"] == 3
    assert [cobra[f"SpellClassMask[{i}]"] for i in range(3)] == [0, 0, FLAG]
    changes = {COBRA: {"RangeIndex": 114}, HOOK: {"RangeIndex": HOOK}}
    for identity in HAWK_EYE:
        row = table.rows[identity]
        assert row["EffectAura[0]"] == 107 and row["EffectMiscValue[0]"] == 5
        assert row["EffectSpellClassMaskA[2]"] in (0x401, 0x00200401)
        changes[identity] = {"EffectSpellClassMaskA[2]": row["EffectSpellClassMaskA[2]"] | FLAG}
    output, allowed, rows = bytearray(raw), set(), {}
    before_rows = {i: table.rows[i] for i in OWNED}
    for offset in range(20, 20 + len(table.records) * table.size, table.size):
        identity = struct.unpack_from("<I", raw, offset)[0]
        if identity not in changes:
            continue
        rows[identity] = dict(table.rows[identity], **changes[identity])
        if identity == COBRA:
            assert table.rows[identity]["RangeIndex"] in (36, 114)
        if identity == HOOK:
            assert table.rows[identity]["RangeIndex"] in (35, HOOK)
            if table.rows[identity]["Description_Lang[0]"] != HOOK_DESCRIPTION:
                start = offset + offsets["Description_Lang[0]"]
                struct.pack_into("<I", output, start, len(table.strings))
                output.extend(HOOK_DESCRIPTION.encode("utf-8") + b"\0")
                struct.pack_into("<I", output, 16, len(table.strings) + len(HOOK_DESCRIPTION.encode("utf-8")) + 1)
                allowed.update(range(start, start + 4))
                allowed.update(range(16, 20))
            rows[identity]["Description_Lang[0]"] = HOOK_DESCRIPTION
        for name, value in changes[identity].items():
            start = offset + offsets[name]
            struct.pack_into("<I", output, start, value)
            allowed.update(range(start, start + 4))
    assert set(rows) == set(OWNED)
    changed = {i for i, (a, b) in enumerate(zip(raw, output)) if a != b}
    assert changed <= allowed
    assert output[20 + len(table.records) * table.size:len(raw)] == table.strings
    output = bytes(output)
    path = ROOT / "DBCs" / ("Spell_" + sha(output) + ".dbc")
    publisher.install_bytes(path, output)
    if label == "dinklepack":
        save(ROOT / "Baseline_Rows.json", before_rows)
    return dict(label=label, kind=kind, member=MEMBER, table="Spell", path=str(path), target=str(target),
        sha256=sha(output), before_sha256=sha(raw), changed_bytes=len(changed),
        unrelated_records_exact=True), rows, table.fields


def range_patch(label, kind, raw, target, missing=False):
    table = DBC("SpellRange", raw)
    reference = table.rows[114]
    assert reference["Flags"] == 2 and reference["RangeMax[0]"] == reference["RangeMax[1]"] == 35
    row = dict(table.rows[35], ID=HOOK)
    row.update({"RangeMin[0]": 8.0, "RangeMin[1]": 8.0, "DisplayName_Lang[0]": "Gravehook",
                "DisplayNameShort_Lang[0]": "Gravehook"})
    assert row["RangeMax[0]"] == row["RangeMax[1]"] == 35 and row["Flags"] == 0
    assert HOOK not in table.rows or table.rows[HOOK] == row
    if HOOK not in table.rows:
        table.put(row)
    table.verify_preserved()
    output = table.encode()
    check = DBC("SpellRange", output)
    assert check.rows[HOOK] == row and bytes(check.strings).startswith(bytes(DBC("SpellRange", raw).strings))
    path = ROOT / "DBCs" / ("SpellRange_" + sha(output) + ".dbc")
    publisher.install_bytes(path, output)
    save(ROOT / "Owned_Range.json", row)
    return dict(label=label, kind=kind, member=r"DBFilesClient\SpellRange.dbc", table="SpellRange", path=str(path),
        target=str(target), sha256=sha(output), before_sha256=None if missing else sha(raw),
        unrelated_records_exact=True)


def sql_statements():
    import re
    sql = re.sub(r"(?m)^\s*--.*$", "", MIGRATION.read_text(encoding="utf-8"))
    return [s.strip() for s in sql.split(";") if s.strip() and s.strip() not in ("START TRANSACTION", "COMMIT")]


def prepare():
    if (ROOT / "Plan.json").exists():
        original = load(ROOT / "Owned_Rows.json")
        assert str(HOOK) not in original, "Keep the reviewed baseline"
        save(ROOT / "Audit/Cobra_Only_Preparation.json", dict(plan=load(ROOT / "Plan.json"), rows=original))
    changes, protected = [], []
    prior = module("cobra_previous_deploy", REPO / "apps/dk-wraith-scourge/deploy.py")
    runtime = prior.runtime_protection()
    before_binaries = [r for r in runtime if Path(r["path"]).name == "worldserver.exe"]
    protected += [r for r in runtime if r not in before_binaries]
    with lease("client-archive-write"), lease("server-dbc-write"):
        for label, root in CLIENTS.items():
            with Effective(root) as effective:
                raw, source = effective.read(MEMBER)
                assert Path(source).name.lower() == "patch-i.mpq"
                candidate, _, _ = patch(label, "client", raw, root / "Data/Patch-I.mpq")
                changes.append(candidate)
                changes.append(range_patch(label, "client", effective.read(r"DBFilesClient\SpellRange.dbc")[0],
                                           root / "Data/Patch-I.mpq"))
                for name in ("SpellRuneCost", "SpellVisual", "CreatureDisplayInfo"):
                    member = "DBFilesClient\\" + name + ".dbc"
                    raw = effective.read(member)[0]
                    protected.append(dict(label=label, member=member, sha256=sha(raw)))
        for label, root in SERVERS.items():
            path = root / "Data/dbc/Spell.dbc"
            candidate, rows, fields = patch(label, "server", path.read_bytes(), path)
            changes.append(candidate)
            if label == "dinklepack":
                save(ROOT / "Owned_Rows.json", rows)
            else:
                assert rows == {int(k): v for k, v in load(ROOT / "Owned_Rows.json").items()}
            path = root / "Data/dbc/SpellRange.dbc"
            source = path if path.exists() else SERVERS["dinklepack"] / "Data/dbc/SpellRange.dbc"
            changes.append(range_patch(label, "server", source.read_bytes(), path, not path.exists()))
            for name in ("SpellRuneCost",):
                path = root / "Data/dbc" / (name + ".dbc")
                if path.exists():
                    protected.append(dict(path=str(path), sha256=digest(path)))
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute("SHOW COLUMNS FROM spell_dbc")
        columns = [r["Field"] for r in cursor.fetchall()]
        cursor.execute("SELECT * FROM spell_dbc WHERE ID IN (601650,19498,19499,19500,979613)")
        before = cursor.fetchall()
        assert len(before) == 1 and before[0]["ID"] == HOOK
        assert_spell(before[0], load(ROOT / "Baseline_Rows.json")[str(HOOK)], columns, fields)
        save(ROOT / "Database_Before.json", before)
    assert len(columns) == len(fields)
    sql = "-- Cobra Shot uses Aimed Shot's hunter range; Hawk Eye includes its existing private spell flag.\n"
    sql += "-- Original damage, scripts, identity, talent amounts and all other spell fields are preserved.\n"
    sql += "-- Gravehook gains an 8-yard minimum, retains 35-yard maximum, and gets a concise tooltip.\n"
    sql += "START TRANSACTION;\nDELETE FROM `spell_dbc` WHERE `ID` IN (601650,19498,19499,19500,979613);\n"
    sql += "INSERT INTO `spell_dbc` (\n" + shared.sql_list(["`" + c + "`" for c in columns]) + "\n) VALUES\n"
    sql += ",\n".join("(\n" + shared.sql_list([shared.sql_literal(rows[i][f[0]]) for f in fields]) + "\n)"
                       for i in OWNED) + ";\nCOMMIT;\n"
    assert all(len(line) <= 120 for line in sql.splitlines())
    publisher.install_bytes(MIGRATION, sql.encode("utf-8"))
    save(ROOT / "Plan.json", dict(tables=changes, protected=protected, before_binaries=before_binaries,
        fields=fields, columns=columns, sql_sha256=digest(MIGRATION), bot_sha256=digest(BOT), gameplay_verified=False))
    print("Prepared twelve DBC patches and five SQL overrides for Cobra/Hawk Eye and Gravehook", flush=True)


def build():
    recipe = module("cobra_server_build", REPO / "apps/dk-tier6/build_server.py")
    recipe.ROOT = DELIVERY / "Server"
    recipe.save = lambda name, value: save(recipe.ROOT / name, value)
    recipe.main()


if __name__ == "__main__":
    {"prepare": prepare, "build": build}[sys.argv[1]]()
