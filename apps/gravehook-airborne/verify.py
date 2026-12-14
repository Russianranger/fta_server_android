"""Exercise production cast callbacks with airborne players and check visual isolation."""
from pathlib import Path
import json
import sys
import task
import control_verify as fixtures


def server():
    source = task.SOURCE.read_text()
    extract = fixtures.extract
    fixture = (task.REPO / "apps/dk-control-revision2/server_fixture.cpp.in").read_text()
    fixture = fixture.replace("#include <cassert>", "#include <cassert>\n#include <crtdbg.h>\n#include <cstdlib>")
    fixture = fixture.replace("int main()\n{", "int main()\n{\n"
        "    _set_error_mode(_OUT_TO_STDERR);\n"
        "    _CrtSetReportMode(_CRT_ASSERT, _CRTDBG_MODE_FILE);\n"
        "    _CrtSetReportFile(_CRT_ASSERT, _CRTDBG_FILE_STDERR);\n"
        "    _set_abort_behavior(0, _WRITE_ABORT_MSG | _CALL_REPORTFAULT);\n")
    fixture = fixture.replace("@CONSTANTS@", source[source.index("enum DeathKnightControlSpells"):
                                                   source.index("SpellCastResult CheckControlCaster")])
    boss = (task.REPO / "src/server/scripts/Spells/DeathGripTarget.h").read_text()
    fixture = fixture.replace("@BOSS@", extract(boss, "inline bool IsBossImmune("))
    fixture = fixture.replace("@FUNCTIONS@", "\n".join(extract(source, f) for f in
                            ("SpellCastResult CheckControlCaster(", "bool CanGrasp(")))
    for token, marker, methods in (
        ("@GRASP@", "class spell_dk_gorefiends_grasp_custom", ("SpellCastResult CheckCast()", "void Pull()")),
        ("@HOOK@", "class spell_dk_gravehook :", ("SpellCastResult CheckCast()", "void DeferMovement(",
                                                 "void PullOnHit(")),
        ("@ARC@", "class spell_dk_gravehook_pull :", ("SpellCastResult CheckCast()", "void LaunchArc("))):
        code = source[source.index(marker):]
        fixture = fixture.replace(token, "\n".join(extract(code, method) for method in methods))
    extra = Path(__file__).with_name("airborne_cases.cpp.in").read_text()
    fixture = fixture.replace('    std::cout<<"PASS:', extra + '\n    std::cout<<"PASS: airborne checks;')
    fixtures.task.ROOT = task.ROOT
    result = fixtures.compile_fixture("Airborne", fixture)
    return dict(passed=True, result=result, source_sha256=task.digest(task.SOURCE), gameplay_verified=False)


def visual():
    plan = task.load(task.ROOT / "Plan.json")
    for row in plan["tables"]:
        assert task.digest(row["path"]) == row["sha256"] and row["unrelated_records_exact"]
        table = task.DBC(task.TABLE, Path(row["path"]).read_bytes())
        assert not task.REMOVED.intersection(table.rows)
        assert not any(r["ParentSpellVisualKitID"] == 950014 for r in table.rows.values())
    assert task.database() == task.load(task.ROOT / "Database_Before.json")
    return dict(passed=True, removed_attachments=sorted(task.REMOVED), candidates=len(plan["tables"]),
                ranks=sorted(task.RANKS), database_unchanged=True, gameplay_verified=False)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "server":
        print(json.dumps(server()))
    else:
        report = dict(server=server(), visual=visual())
        task.save(task.ROOT / "Verification/Checks.json", report)
        print(json.dumps(report))
