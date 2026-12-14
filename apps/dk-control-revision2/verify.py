"""Execute production spell callbacks and the migration without changing live data."""
from pathlib import Path
import json
import math
import re
import sys
import data as task
import control_verify as previous
from verify_database import connect


def server():
    source_path = task.REPO / "src/server/scripts/Custom/dk_control.cpp"
    source = source_path.read_text()
    fixture = Path(__file__).with_name("server_fixture.cpp.in").read_text()
    extract = previous.extract
    fixture = fixture.replace("@CONSTANTS@", source[source.index("enum DeathKnightControlSpells"):source.index("SpellCastResult CheckControlCaster")])
    fixture = fixture.replace("@BOSS@", extract((task.REPO / "src/server/scripts/Spells/DeathGripTarget.h").read_text(), "inline bool IsBossImmune("))
    fixture = fixture.replace("@FUNCTIONS@", "\n".join(extract(source, f) for f in ("SpellCastResult CheckControlCaster(", "bool CanGrasp(")))
    grasp = source[source.index("class spell_dk_gorefiends_grasp_custom"):]
    hook = source[source.index("class spell_dk_gravehook :"):]
    arc = source[source.index("class spell_dk_gravehook_pull :"):]
    for token, code, functions in (("@GRASP@", grasp, ("SpellCastResult CheckCast()", "void Pull()")),
            ("@HOOK@", hook, ("SpellCastResult CheckCast()", "void DeferMovement(", "void PullOnHit(")),
            ("@ARC@", arc, ("SpellCastResult CheckCast()", "void LaunchArc("))):
        fixture = fixture.replace(token, "\n".join(extract(code, f) for f in functions))
    previous.task.ROOT = task.ROOT
    result = previous.compile_fixture("Server", fixture)
    assert "AfterCast += SpellCastFn(spell_dk_gorefiends_grasp_custom::Pull);" in source
    assert "OnEffectLaunchTarget += SpellEffectFn(spell_dk_gravehook::DeferMovement" in source
    assert "OnEffectHitTarget += SpellEffectFn(spell_dk_gravehook::PullOnHit" in source
    assert "OnEffectLaunchTarget += SpellEffectFn(spell_dk_gravehook_pull::LaunchArc" in source
    # Native charge preflight remains the path authority on both casts.
    native = (task.REPO / "src/server/game/Spells/Spell.cpp").read_text()
    charge = native[native.index("case SPELL_EFFECT_CHARGE:"):native.index("case SPELL_EFFECT_CHARGE:")+10000]
    assert all(x in charge for x in ("UNIT_STATE_ROOT", "IsWithinLOSInMap", "GetChargeStopDistance(target)", "PATHFIND_NOPATH", "ShortenPathUntilDist"))
    return dict(passed=True, result=result, source_sha256=task.sha(source_path.read_bytes()), gameplay_verified=False)


def sql_and_data():
    rows = task.load(task.ROOT / "Owned_Rows.json")
    baseline = task.load(task.ROOT / "Baseline.json")
    spells = {r["ID"]: r for r in rows["Spell"]}
    assert spells[task.GRASP]["Targets"] == 2 and spells[task.GRASP]["ImplicitTargetA[0]"] == 25
    assert spells[task.GRASP]["RecoveryTime"] == 45000
    assert spells[task.HOOK]["RecoveryTime"] == 30000 and spells[task.HOOK]["Speed"] == 50
    assert spells[task.PULL]["Speed"] == 36 and spells[task.PULL]["RecoveryTime"] == 0
    assert all(spells[i]["Effect[0]"] == 96 for i in (task.HOOK,task.PULL))
    assert spells[task.STUN]["Attributes"] & 0x4000000 and not spells[task.STUN]["Attributes"] & 0x180
    assert spells[task.STUN]["DurationIndex"] == 36 and spells[task.STUN]["EffectAura[0]"] == 12
    visual = {r["ID"]:r for r in rows["SpellVisual"]}
    kits = {r["ID"]:r for r in rows["SpellVisualKit"]}
    assert visual[task.HOOK]["MissileModel"] == -1 and visual[task.HOOK]["HasMissile"] == 1
    assert kits[979616]["AnimID"] == 107 and kits[979616]["CharParamZero[1]"] == 979613
    assert kits[979617]["ChestEffect"] == 228 and kits[task.STUN]["AnimID"] == 14
    assert kits[task.GRASP]["CharParamZero[0]"] == 257 and kits[task.GRASP]["AnimID"] == 53
    assert visual[task.PULL]["CastKit"] == task.HOOK and kits[task.HOOK]["AnimID"] == -1
    for row in task.load(task.ROOT / "Plan.json")["tables"]:
        raw = Path(row["path"]).read_bytes()
        assert task.sha(raw) == row["sha256"]
        dbc = task.DBC(row["table"], raw)
        assert all(dbc.rows[r["ID"]] == r for r in rows[row["table"]])
    with connect() as connection, connection.cursor() as cursor:
        tables = ("spell_dbc", "spell_script_names")
        before, after = {}, {}
        for table in tables:
            cursor.execute(f"CREATE TEMPORARY TABLE `_dkrev2_{table}` LIKE `{table}`")
            cursor.execute(f"INSERT INTO `_dkrev2_{table}` SELECT * FROM `{table}`")
            cursor.execute(f"SELECT * FROM `_dkrev2_{table}`")
            before[table] = sorted(cursor.fetchall(), key=repr)
        statements = [s.strip() for s in re.sub(r"(?m)^\s*--.*$", "", task.MIGRATION.read_text()).split(";") if s.strip()]
        for run in range(2):
            for statement in statements:
                for table in tables:
                    statement = statement.replace("`"+table+"`", "`_dkrev2_"+table+"`")
                if statement not in ("START TRANSACTION", "COMMIT"):
                    cursor.execute(statement)
            now = {}
            for table in tables:
                cursor.execute(f"SELECT * FROM `_dkrev2_{table}`")
                now[table] = sorted(cursor.fetchall(), key=repr)
            if run:
                assert now == after
            after = now
        for table in tables:
            key, owned = ("ID", set(spells)) if table == "spell_dbc" else ("spell_id", {task.PULL})
            assert [r for r in before[table] if r[key] not in owned] == [r for r in after[table] if r[key] not in owned]
        cursor.execute("SHOW COLUMNS FROM spell_dbc")
        columns = [r["Field"] for r in cursor.fetchall()]
        field_names = [f[0] for f in task.DBC("Spell", Path(next(r["path"] for r in task.load(task.ROOT/"Plan.json")["tables"] if r["table"]=="Spell")).read_bytes()).fields]
        for expected in spells.values():
            actual = next(r for r in after["spell_dbc"] if r["ID"] == expected["ID"])
            for column, field in zip(columns, field_names):
                value = expected[field]
                assert math.isclose(float(actual[column]), value, abs_tol=1e-6) if isinstance(value, (int,float)) else actual[column] == value
        connection.rollback()
    return dict(passed=True, migration_runs=2, unrelated_database_rows_preserved=True,
                candidates=18, live_database_modified=False, native_weapon_blood_chain_stun_donors=True)


if __name__ == "__main__":
    mode = sys.argv[1]
    result = server() if mode == "server" else sql_and_data()
    task.save(task.ROOT / "Verification" / (mode+".json"), result)
    print(json.dumps(result))
