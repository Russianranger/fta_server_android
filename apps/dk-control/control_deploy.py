"""Deploy the reviewed DK release with shared leases, narrow merges and hash readback."""
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
import argparse
import math
import os
import shutil
import subprocess
import control_data as task
import control_build as build
import control_verify as verify
from verify_database import connect

CURRENT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\WarcraftXL_CURRENT_RELEASE.json")
SERVER_COMMIT = "950fc2af9f"
CLIENT_CPP = Path("scripts/wxl-character-animation-lab/src/CharacterAnimationLab.cpp")
MERGED = [Path(p) for p in (
    "src/server/game/Spells/Spell.h", "src/server/game/Spells/Spell.cpp",
    "src/server/game/Spells/SpellEffects.cpp", "src/server/scripts/Spells/spell_dk.cpp",
    "src/server/scripts/Custom/custom_script_loader.cpp", "apps/wraith-walk/README.md")]
NEW = [Path(p) for p in ("src/server/scripts/Custom/dk_control.cpp",
                         "src/server/scripts/Spells/DeathGripTarget.h")]
NEW += [task.MIGRATION.relative_to(task.REPO)]
NEW += [p.relative_to(task.REPO) for p in Path(__file__).parent.iterdir() if p.is_file()]
SELECTORS = {
    "spell_dbc": "ID IN (979600,979610,979611,979612,979613,979614)",
    "spell_script_names": "spell_id IN (979600,979610,979611,979613)",
    "spell_charge_cooldowns": "spell=979600",
    "playercreateinfo_spell_custom": "Spell IN (979610,979613) AND classmask=32",
}


def digest(path):
    return task.publisher.digest(path)


def copy(source, target):
    source, target = Path(source), Path(target)
    expected = digest(source)
    if not target.exists() or digest(target) != expected:
        temporary = target.with_name(target.name + ".dk-control-tmp")
        assert not temporary.exists(), temporary
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, temporary)
        assert digest(temporary) == expected
        os.replace(temporary, target)
    assert digest(target) == expected
    return dict(path=str(target), sha256=expected)


def ready(server_required=True):
    plan = task.load(task.ROOT / "Plan.json")
    data = task.load(task.ROOT / "Verification/data.json")
    callbacks = task.load(task.ROOT / "Verification/server.json")
    client_callbacks = task.load(task.ROOT / "Verification/client.json")
    assert data["data"]["passed"] and data["sql"]["passed"] and callbacks["passed"]
    assert client_callbacks["passed"] and digest(build.CLIENT_SOURCE / CLIENT_CPP) == client_callbacks["source_sha256"]
    assert digest(task.REPO / NEW[0]) == callbacks["source_sha256"]
    assert digest(task.REPO / NEW[1]) == callbacks["header_sha256"]
    assert all(digest(path) == sha for path, sha in callbacks["core_sha256"].items())
    assert digest(task.MIGRATION) == plan["sql_sha256"]
    assert all(digest(row["path"]) == row["sha256"] for row in plan["tables"] + plan["assets"])
    client = task.load(build.CLIENT_OUT / "build-receipt.json")
    manifest = task.load(build.CLIENT_OUT / "source-manifest.json")
    assert client["passed"] and digest(client["path"]) == client["sha256"]
    assert digest(build.CLIENT_OUT / "source-manifest.json") == client["source_manifest_sha256"]
    server = None
    if server_required:
        server = task.load(build.SERVER_BUILD / "Receipt.json")
        assert server["passed"] and server["source_unchanged"]
        assert server["source_head"].startswith(SERVER_COMMIT)
        assert all(digest(row["path"]) == row["sha256"] for row in
                   task.load(build.SERVER_BUILD / "Inputs.json")["files"]), "Server source drift"
        assert all(digest(row["path"]) == row["sha256"] for row in server["products"].values())
    return plan, server, client, manifest


def candidate(row, raw, source):
    if task.sha(raw) in (row["before_sha256"], row["sha256"]):
        return row
    owned = task.load(task.ROOT / "Owned_Rows.json")[row["table"]]
    return task.merge(row["label"], row["table"], raw, owned, source, row["target"], row["kind"])


def source_plan():
    result = []
    for label, root in task.SERVERS.items():
        for relative in MERGED:
            target = root / "Source/AzerothCore" / relative
            if not target.exists():
                source = task.REPO / relative
                result.append(dict(path=str(source), target=str(target), before_sha256=None,
                                   sha256=digest(source)))
                continue
            raw = target.read_bytes()
            text = raw.decode("utf-8-sig").replace("\r\n", "\n")
            base = subprocess.check_output(["git", "show", SERVER_COMMIT + "^:" + relative.as_posix()],
                                           cwd=task.REPO).decode().replace("\r\n", "\n")
            final = (task.REPO / relative).read_text(encoding="utf-8-sig")
            before, after = base.splitlines(True), final.splitlines(True)
            replacements = []
            if relative.name == "custom_script_loader.cpp":
                for prefix in ("void ", "    "):
                    old = prefix + "AddSC_dk_wraith_walk();\n"
                    new = prefix + "AddSC_dk_control();\n"
                    if new not in text:
                        replacements.append((old, old + new))
            else:
                for group in SequenceMatcher(a=before, b=after, autojunk=False).get_grouped_opcodes(3):
                    replacements.append(("".join(before[group[0][1]:group[-1][2]]),
                                         "".join(after[group[0][3]:group[-1][4]])))
            for old, new in replacements:
                if text.count(old) == 1:
                    text = text.replace(old, new, 1)
                else:
                    assert text.count(new) == 1, (label, str(relative), "Source context drift")
            encoded = text.replace("\n", "\r\n").encode() if b"\r\n" in raw else text.encode()
            if raw.startswith(b"\xef\xbb\xbf"):
                encoded = b"\xef\xbb\xbf" + encoded
            path = task.DELIVERY / "Merged_Sources" / label / relative
            task.publisher.install_bytes(path, encoded)
            result.append(dict(path=str(path), target=str(target), before_sha256=task.sha(raw),
                               sha256=task.sha(encoded)))
    return result


def database_rows(cursor):
    result = {}
    for table, where in SELECTORS.items():
        cursor.execute(f"SELECT * FROM `{table}` WHERE {where}")
        result[table] = cursor.fetchall()
    return result


def assert_spell(actual, expected, columns, fields):
    for column, field in zip(columns, fields):
        value = expected[field[0]]
        if isinstance(value, (int, float)):
            assert math.isclose(float(actual[column]), value, rel_tol=1e-6, abs_tol=1e-6), column
        else:
            assert actual[column] == value, column


def database(apply=False):
    rows = task.load(task.ROOT / "Owned_Rows.json")["Spell"]
    plan = task.load(task.ROOT / "Plan.json")
    spell = next(r for r in plan["tables"] if r["table"] == "Spell")
    fields = task.DBC("Spell", Path(spell["path"]).read_bytes()).fields
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute("SHOW COLUMNS FROM spell_dbc")
        columns = [r["Field"] for r in cursor.fetchall()]
        before = database_rows(cursor)
        old_wraith = task.load(task.ROOT / "Revision_Baseline.json")["Spell"][str(task.WRAITH)]
        for row in before["spell_dbc"]:
            current = next(r for r in rows if r["ID"] == row["ID"])
            if row["ID"] == task.WRAITH and row["RecoveryTime"] != current["RecoveryTime"]:
                assert_spell(row, old_wraith, columns, fields)
            else:
                assert_spell(row, current, columns, fields)
        assert sum(r["ID"] == task.WRAITH for r in before["spell_dbc"]) == 1
        if not apply:
            return dict(passed=True, owned_existing={k:len(v) for k,v in before.items()})
        task.save(task.DELIVERY / "Database_Preimage.json", before)
        try:
            for statement in verify.statements():
                if statement not in ("START TRANSACTION", "COMMIT"):
                    cursor.execute(statement)
            after = database_rows(cursor)
            for expected in rows:
                actual = next(r for r in after["spell_dbc"] if r["ID"] == expected["ID"])
                assert_spell(actual, expected, columns, fields)
            assert not after["spell_charge_cooldowns"]
            assert [(r["spell_id"],r["ScriptName"]) for r in after["spell_script_names"] if r["spell_id"] == task.WRAITH] == [
                (r["spell_id"],r["ScriptName"]) for r in before["spell_script_names"] if r["spell_id"] == task.WRAITH]
            assert {(r["racemask"],r["classmask"],r["Spell"]) for r in after["playercreateinfo_spell_custom"]} == {
                (0,32,task.GRASP), (0,32,task.HOOK)}
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
    task.save(task.DELIVERY / "Database.json", dict(passed=True, rows=after,
        migration_sha256=digest(task.MIGRATION), utc=datetime.now(timezone.utc).isoformat()))


def preflight():
    ready(False)
    with task.lease("server-publish"):
        sources = source_plan()
    result = dict(passed=True, database=database(), source_merges=len(sources))
    task.save(task.DELIVERY / "Preflight.json", result)
    print(result, flush=True)


def clients():
    # The independently built client can be published while worldserver finishes compiling.
    plan, _, client_build, manifest = ready(False)
    rows, receipts, files, protected = [], [], [], []
    with task.lease("client-archive-write"), task.lease("wxl-runtime-write"):
        task.publisher.closed(("WoW", "WarcraftXLHost"))
        current_bytes = CURRENT.read_bytes()
        current = task.load(CURRENT)
        assert current["source_manifest_sha256"] == manifest["baseline_source_manifest_sha256"]
        for label, root in task.CLIENTS.items():
            assert digest(root / "WarcraftXL.dll") in (current["core_sha256"],client_build["sha256"])
            assert digest(root / "Utils/WarcraftXLHost.exe") == client_build["retained_host_sha256"]
            assert digest(root / "Utils/WarcraftXL/visuals/WarcraftXLVisuals.dll") == client_build["retained_companion_sha256"]
            for relative in ("d3d9.dll", "Utils/WarcraftXLHost.exe", "WarcraftXL.cfg", "WTF/Config.wtf",
                "Utils/WarcraftXL/visuals/WarcraftXLVisuals.dll", "Utils/WarcraftXL/backends/dxvk/d3d9.dll", "WTF/WXL/Environment.ini"):
                path = root / relative
                if path.is_file():
                    protected.append(dict(path=str(path), sha256=digest(path)))
            with task.Effective(root) as effective:
                for row in (r for r in plan["tables"] if r["kind"] == "client" and r["label"] == label):
                    raw, source = effective.read(row["member"])
                    assert Path(source).name.lower() == "patch-i.mpq", "Effective archive drift"
                    rows.append(candidate(row,raw,source))
                for row in (r for r in plan["protected"] if r["label"] == label):
                    raw, source = effective.read(row["member"])
                    protected.append(dict(label=label,member=row["member"],source=source,sha256=task.sha(raw)))
                for row in plan["assets"]:
                    raw, _ = effective.read(row["member"])
                    assert raw is None or task.sha(raw) == row["sha256"], "Private sound collision"
        task.save(task.DELIVERY / "Client_Plan.json", dict(tables=rows,protected=protected))
        task.publisher.ROOT = task.DELIVERY
        task.publisher.save = lambda name, value: task.save(task.DELIVERY/name, value)
        for label, root in task.CLIENTS.items():
            tables = [r for r in rows if r["label"] == label]
            receipts.append(task.publisher.publish_archive(label+"_assets",root/"Data/patch-ZB.mpq",plan["assets"]))
            receipts.append(task.publisher.publish_archive(label+"_dbc",root/"Data/Patch-I.mpq",tables))
            files.append(copy(client_build["path"],root/"WarcraftXL.dll"))
            with task.Effective(root) as effective:
                for row in tables+plan["assets"]+[r for r in protected if r.get("label") == label]:
                    raw, _ = effective.read(row["member"])
                    assert task.sha(raw) == row["sha256"], row["member"]
        assert all(digest(r["path"]) == r["sha256"] for r in protected if "path" in r)
        for root in list(task.SERVERS.values())[1:]:
            files.append(copy(build.CLIENT_SOURCE/CLIENT_CPP, root/"Source/WarcraftXL"/CLIENT_CPP))
        files.append(copy(build.CLIENT_SOURCE/CLIENT_CPP,task.ROOT/"Source/WarcraftXL"/CLIENT_CPP))
        assert CURRENT.read_bytes() == current_bytes
        task.publisher.install_bytes(task.DELIVERY/"Client_Previous_Release.json",current_bytes)
        task.save(task.DELIVERY/"Clients.json",dict(passed=True,archives=receipts,files=files,protected=protected,
            core_sha256=client_build["sha256"],source_commit=manifest["source_commit_after"],gameplay_verified=False))
        current["previous_dk_control_release"] = {k:current.get(k) for k in
            ("commit","core_sha256","receipt","source_manifest","source_manifest_sha256","gameplay_status")}
        current.update(utc=datetime.now(timezone.utc).isoformat(),commit=manifest["source_commit_after"],
            core_sha256=client_build["sha256"],receipt=str(task.DELIVERY/"Clients.json"),
            receipt_sha256=digest(task.DELIVERY/"Clients.json"),source_manifest=str(build.CLIENT_OUT/"source-manifest.json"),
            source_manifest_sha256=digest(build.CLIENT_OUT/"source-manifest.json"),
            build_receipt=str(build.CLIENT_OUT/"build-receipt.json"),build_receipt_sha256=digest(build.CLIENT_OUT/"build-receipt.json"),
            status="DK control and Wraith Walk revision deployed and readback verified in all three clients",
            gameplay_verified=False,gameplay_scope="DK control; Wraith Walk hover, sound, attack cancellation and cooldown",
            gameplay_status="Pending fresh-client DK spell gameplay checks; prior feature acceptance retained",
            gameplay_report=str(task.DELIVERY/"Clients.json"))
        task.save(CURRENT,current)
    print("All three clients verified",flush=True)


def sources(merges=None):
    files = []
    for row in source_plan() if merges is None else merges:
        current = digest(row["target"]) if Path(row["target"]).exists() else None
        assert current in (row["before_sha256"],row["sha256"])
        files.append(copy(row["path"],row["target"]))
    for root in task.SERVERS.values():
        for relative in NEW:
            files.append(copy(task.REPO/relative,root/"Source/AzerothCore"/relative))
        files.append(copy(task.MIGRATION,root/"Data/data/sql/updates/pending_db_world"/task.MIGRATION.name))
    for relative in MERGED+NEW:
        files.append(copy(task.REPO/relative,task.ROOT/"Source/AzerothCore"/relative))
    files.append(copy(Path(__file__).with_name("README.md"),task.ROOT/"Findings.md"))
    task.save(task.DELIVERY/"Source_Mirrors.json",dict(passed=True,files=files))
    return files


def servers():
    plan, server, _, _ = ready()
    with task.lease("server-publish"), task.lease("server-dbc-write"):
        task.publisher.closed(("worldserver",))
        merges = source_plan()
        database()
        rows, files, protected = [], [], []
        for row in (r for r in plan["tables"] if r["kind"] == "server"):
            source = Path(row["target"])
            if not source.exists():
                assert not row["target_existed"]
                source = Path(row["source"])
            rows.append(candidate(row,source.read_bytes(),str(source)))
        for root in task.SERVERS.values():
            for name in ("CreatureDisplayInfo.dbc","ItemDisplayInfo.dbc","SpellIcon.dbc"):
                path = root/"Data/dbc"/name
                protected.append(dict(path=str(path),sha256=digest(path)))
        task.save(task.DELIVERY/"Server_Plan.json",dict(tables=rows,protected=protected))
        for row in rows:
            files.append(copy(row["path"],row["target"]))
        files += sources(merges)
        database(True)
        for root in task.SERVERS.values():
            for suffix, product in server["products"].items():
                files.append(copy(product["path"],root/("worldserver."+suffix)))
        assert all(digest(r["path"]) == r["sha256"] for r in protected)
        task.save(task.DELIVERY/"Servers.json",dict(passed=True,files=files,protected=protected,tables=rows,
            build_receipt=str(build.SERVER_BUILD/"Receipt.json"),gameplay_verified=False))
        command = "$p=Start-Process -FilePath 'F:\\Desktop\\Dinklepack\\worldserver.exe' " \
            "-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\\Desktop\\Dinklepack' " \
            "-WindowStyle Hidden -PassThru; $p.Id"
        result = subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",command],
            stdin=subprocess.DEVNULL,check=True,capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
        task.save(task.DELIVERY/"Started.json",dict(pid=int(result.stdout.strip()),
            utc=datetime.now(timezone.utc).isoformat(),executable=server["products"]["exe"]))
    print("Server data, SQL, binaries and source mirrors deployed; worldserver started",flush=True)


if __name__ == "__main__":
    assert __debug__
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",choices=("preflight","clients","servers","sources"))
    mode = parser.parse_args().mode
    if mode == "sources":
        with task.lease("server-publish"):
            sources()
    else:
        {"preflight":preflight,"clients":clients,"servers":servers}[mode]()
