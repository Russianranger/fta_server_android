"""Check candidate data, real SQL and the existing production range paths."""
from pathlib import Path
import json
import runpy
import sys
import cobra as task
import control_verify


def sql():
    plan = task.load(task.ROOT / "Plan.json")
    rows = task.load(task.ROOT / "Owned_Rows.json")
    with task.connect() as connection, connection.cursor() as cursor:
        cursor.execute("CREATE TEMPORARY TABLE `_cobra_spell` LIKE `spell_dbc`")
        cursor.execute("INSERT INTO `_cobra_spell` SELECT * FROM `spell_dbc`")
        cursor.execute("SELECT * FROM `_cobra_spell` ORDER BY ID")
        before = cursor.fetchall()
        previous = None
        for _ in range(2):
            for statement in task.sql_statements():
                cursor.execute(statement.replace("`spell_dbc`", "`_cobra_spell`"))
            cursor.execute("SELECT * FROM `_cobra_spell` ORDER BY ID")
            after = cursor.fetchall()
            assert [r for r in before if r["ID"] not in task.OWNED] == [r for r in after if r["ID"] not in task.OWNED]
            for row in after:
                if row["ID"] in task.OWNED:
                    task.assert_spell(row, rows[str(row["ID"])], plan["columns"], plan["fields"])
            if previous is not None:
                assert after == previous
            previous = after
        cursor.execute("SELECT * FROM spell_dbc ORDER BY ID")
        assert cursor.fetchall() == before
        connection.rollback()
    return dict(passed=True, actual_migration_runs=2, unrelated_rows_exact=True, live_modified=False)


def ranges():
    rows = task.load(task.ROOT / "Owned_Rows.json")
    plan = task.load(task.ROOT / "Plan.json")
    assert all(task.digest(r["path"]) == r["sha256"] and r["unrelated_records_exact"] for r in plan["tables"])
    before = task.load(task.ROOT / "Baseline_Rows.json")
    for key, row in rows.items():
        changed = {f for f in row if row[f] != before[key][f]}
        wanted = {"RangeIndex"} if int(key) == task.COBRA else {"EffectSpellClassMaskA[2]"}
        if int(key) == task.HOOK:
            wanted = {"RangeIndex", "Description_Lang[0]"}
        assert changed == wanted
    hook_range = task.load(task.ROOT / "Owned_Range.json")
    assert hook_range["RangeMin[0]"] == 8 and hook_range["RangeMax[0]"] == 35 and hook_range["Flags"] == 0
    source = (task.REPO / "src/server/game/Spells/Spell.cpp").read_text()
    check = control_verify.extract(source, "SpellCastResult Spell::CheckRange(bool strict)")
    # Exercise the complete unit-target branch. GameObject/destination targeting is not changed here.
    check = check[:check.index("    if (GameObject* goTarget")] + "    return SPELL_CAST_OK;\n}\n"
    info = (task.REPO / "src/server/game/Spells/SpellInfo.cpp").read_text()
    affected = control_verify.extract(info, "bool SpellInfo::IsAffected(uint32 familyName")
    bot = task.BOT.read_text()
    bot_range = control_verify.extract(bot, "void ApplyClassSpellRangeMods(")
    client_path = task.WXL / "scripts/wxl-lone-wolf/src/LoneWolf.cpp"
    client = client_path.read_text()
    functions = "\n".join(control_verify.extract(client, name) for name in
                          ("bool IsHunterShot(", "void __cdecl Calculate("))
    data = "cobra.RangeEntry = &nativeRange;\n"
    cobra = rows[str(task.COBRA)]
    data += f"cobra.SpellFamilyName = {cobra['SpellClassSet']}; cobra.DmgClass = {cobra['DefenseType']};\n"
    data += f"cobra.FacingCasterFlags = {cobra['FacingCasterFlags']};\n"
    masks = ["{{" + ",".join(str(rows[str(i)][f'EffectSpellClassMaskA[{j}]']) for j in range(3)) + "}}"
             for i in task.HAWK_EYE]
    amounts = [rows[str(i)]["EffectBasePoints[0]"] + rows[str(i)]["EffectDieSides[0]"] for i in task.HAWK_EYE]
    data += "std::array<flag96,3> masks = {{" + ",".join(masks) + "}};\n"
    data += "std::array<float,3> amounts = {" + ",".join(map(str, amounts)) + "};\n"
    data += f"graveRange.minimum = {hook_range['RangeMin[0]']}f; gravehook.maxRange = 35;\n"
    data += f"gravehook.SpellFamilyName = {rows[str(task.HOOK)]['SpellClassSet']};\n"
    fixture = Path(__file__).with_name("range_fixture.cpp.in").read_text()
    for key, value in dict(AFFECTED=affected, CHECK_RANGE=check, BOT_RANGE=bot_range,
                           CLIENT_FUNCTIONS=functions, CANDIDATE_DATA=data).items():
        fixture = fixture.replace("@" + key + "@", value)
    old_root = control_verify.task.ROOT
    control_verify.task.ROOT = task.ROOT
    try:
        result = control_verify.compile_fixture("Range", fixture)
    finally:
        control_verify.task.ROOT = old_root
    return dict(passed=True, result=result, bot_sha256=task.digest(task.BOT),
        server_range_sha256=task.sha(source.encode()), client_range_sha256=task.digest(client_path),
        unit_target_branch=True, native_client_runtime_verified=False, gameplay_verified=False)


def client():
    current = task.load(Path(r"G:\Codex_Workspace\DeploymentArtifacts\WarcraftXL_CURRENT_RELEASE.json"))
    manifest = task.load(current["source_manifest"])
    assert task.digest(current["source_manifest"]) == current["source_manifest_sha256"]
    # The unchanged range source must belong to the installed WarcraftXL build, not just the checkout.
    files = manifest["files"]["WarcraftXL"]
    lone_wolf = [r for r in files if str(r.get("path", "")).replace("\\", "/").endswith("LoneWolf.cpp")]
    assert len(lone_wolf) == 1
    assert task.digest(task.WXL / "scripts/wxl-lone-wolf/src/LoneWolf.cpp") == lone_wolf[0]["sha256"]
    assert all(task.digest(root / "WarcraftXL.dll") == current["core_sha256"] for root in task.CLIENTS.values())
    sys.path.insert(0, r"G:\WoW Stuff\Tools-master\SpellVisualAuthoring\vendor")
    sys.path.insert(0, str(task.ROOT / "Dependencies"))
    import pefile
    _ = pefile
    for test in ("check_client_binary.py", "check_aura_watcher.py"):
        old_args = sys.argv
        sys.argv = [test, str(task.CLIENTS["chromiecraft"] / "Wow.exe")]
        try:
            runpy.run_path(str(task.WXL / "scripts/wxl-lone-wolf/tests" / test), run_name="__main__")
        finally:
            sys.argv = old_args
    return dict(passed=True, installed_dll_sha256=current["core_sha256"], unchanged_lone_wolf_source_verified=True,
                client_hook_signatures=True, lua_aura_lifecycle=True, gameplay_verified=False)


if __name__ == "__main__":
    report = dict(sql=sql(), ranges=ranges(), client=client())
    task.save(task.ROOT / "Verification/Checks.json", report)
    print(json.dumps(report), flush=True)
