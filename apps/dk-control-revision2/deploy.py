"""Guarded DBC/addon/server publication and maintained source-mirror updates."""
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
import json
import math
import re
import subprocess
import sys
import data as task
import control_deploy as previous
from verify_database import connect

digest, copy = previous.digest, previous.copy
WXL = Path(r"F:\Desktop\Dinklepack\Source\WarcraftXL")
WXL_BASE = "517e026a0d98bf8db3f0ad826b745bf2e66acf95"
WXL_COMMIT = "8cf6677"
SERVER_COMMIT = "ae6dd2e8e3"
ADDON = Path("scripts/wxl-npcbot-enchant/addon/NPCBotPaperdoll/NPCBotPaperdoll.lua")
OWNED_CORE = [Path(p) for p in ("src/server/game/Spells/Spell.h", "src/server/scripts/Custom/dk_control.cpp",
    "src/server/scripts/Custom/Custom_Npc_Bots/NPCBotPaperdollBridge.cpp")]


def ready(server=False):
    for kind in ("data", "server", "addon"):
        assert task.load(task.ROOT / "Verification" / (kind+".json"))["passed"], kind
    assert digest(task.REPO / OWNED_CORE[1]) == task.load(task.ROOT/"Verification/server.json")["source_sha256"]
    assert digest(WXL/ADDON) == task.load(task.ROOT/"Verification/addon.json")["source_sha256"]
    plan = task.load(task.ROOT/"Plan.json")
    assert digest(task.MIGRATION) == plan["sql_sha256"]
    assert all(digest(r["path"]) == r["sha256"] for r in plan["tables"])
    if server:
        receipt = task.load(task.DELIVERY/"Server/Delivery/Build/Receipt.json")
        assert receipt["passed"] and receipt["source_unchanged"] and receipt["source_head"].startswith(SERVER_COMMIT)
        assert all(digest(r["path"]) == r["sha256"] for r in task.load(receipt["inputs"])["files"])
        assert all(digest(r["path"]) == r["sha256"] for r in receipt["products"].values())
    return plan


def merge_source(repo, baseline, relative, target, label):
    source = repo/relative
    final = source.read_text(encoding="utf-8-sig")
    raw = target.read_bytes() if target.exists() else b""
    if not raw:
        encoded = source.read_bytes()
    else:
        before = subprocess.check_output(["git", "show", baseline+":"+relative.as_posix()], cwd=repo).decode()
        before = before.replace("\r\n", "\n")
        current = raw.decode("utf-8-sig").replace("\r\n", "\n")
        old_lines, new_lines = before.splitlines(True), final.splitlines(True)
        for group in SequenceMatcher(a=old_lines, b=new_lines, autojunk=False).get_grouped_opcodes(3):
            old = "".join(old_lines[group[0][1]:group[-1][2]])
            new = "".join(new_lines[group[0][3]:group[-1][4]])
            if current.count(new) == 1:
                continue
            assert current.count(old) == 1, (str(target), "source context conflict")
            current = current.replace(old, new, 1)
        encoded = (current.replace("\n", "\r\n") if b"\r\n" in raw else current).encode()
        if raw.startswith(b"\xef\xbb\xbf"):
            encoded = b"\xef\xbb\xbf" + encoded
    path = task.DELIVERY / "Merged_Sources" / label / relative
    task.publisher.install_bytes(path, encoded)
    return dict(path=str(path), target=str(target), before_sha256=task.sha(raw) if raw else None,
                sha256=task.sha(encoded))


def source_plan():
    result = []
    for label, root in task.SERVERS.items():
        for relative in OWNED_CORE:
            result.append(merge_source(task.REPO, task.BASE, relative, root/"Source/AzerothCore"/relative, label))
        if label != "dinklepack":
            result.append(merge_source(WXL, WXL_BASE, ADDON, root/"Source/WarcraftXL"/ADDON, label+"_wxl"))
            relative = Path("scripts/wxl-npcbot-enchant/tests/test_hire_visibility.py")
            result.append(merge_source(WXL, WXL_BASE, relative, root/"Source/WarcraftXL"/relative, label+"_wxl"))
    for label, root in task.CLIENTS.items():
        result.append(merge_source(WXL, WXL_BASE, ADDON, root/"Interface/AddOns/NPCBotPaperdoll/NPCBotPaperdoll.lua", label+"_addon"))
    return result


def candidate(row, raw, source):
    if task.sha(raw) in (row["before_sha256"], row["sha256"]):
        return row
    return task.merge(row["label"], row["table"], raw, task.load(task.ROOT/"Owned_Rows.json")[row["table"]],
                      source, row["target"], row["kind"])


def database_rows(cursor):
    result = {}
    for table, where in (("spell_dbc", "ID IN (979610,979613,979614,979615)"),
                         ("spell_script_names", "spell_id IN (979610,979611,979613,979615)")):
        cursor.execute(f"SELECT * FROM `{table}` WHERE {where}")
        result[table] = cursor.fetchall()
    return result


def database(apply=False):
    plan = task.load(task.ROOT/"Plan.json")
    expected = task.load(task.ROOT/"Owned_Rows.json")["Spell"]
    baseline = task.load(task.ROOT/"Baseline.json")["Spell"]
    table = task.DBC("Spell", Path(next(r["path"] for r in plan["tables"] if r["table"]=="Spell")).read_bytes())
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute("SHOW COLUMNS FROM spell_dbc")
        columns = [r["Field"] for r in cursor.fetchall()]
        before = database_rows(cursor)
        for actual in before["spell_dbc"]:
            old = baseline[str(actual["ID"])]
            new = next(r for r in expected if r["ID"] == actual["ID"])
            try:
                previous.assert_spell(actual, new, columns, table.fields)
            except AssertionError:
                assert old is not None
                previous.assert_spell(actual, old, columns, table.fields)
        if not apply:
            return dict(passed=True, owned_rows=len(before["spell_dbc"]))
        task.save(task.DELIVERY/"Database_Preimage.json", before)
        try:
            statements = [s.strip() for s in re.sub(r"(?m)^\s*--.*$", "", task.MIGRATION.read_text()).split(";") if s.strip()]
            for statement in statements:
                if statement not in ("START TRANSACTION", "COMMIT"):
                    cursor.execute(statement)
            after = database_rows(cursor)
            for row in expected:
                previous.assert_spell(next(r for r in after["spell_dbc"] if r["ID"]==row["ID"]), row, columns, table.fields)
            assert sorted([r for r in after["spell_script_names"] if r["spell_id"]!=task.PULL],key=repr) == sorted(
                [r for r in before["spell_script_names"] if r["spell_id"]!=task.PULL],key=repr)
            assert any(r["spell_id"]==task.PULL and r["ScriptName"]=="spell_dk_gravehook_pull" for r in after["spell_script_names"])
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
    task.save(task.DELIVERY/"Database.json", dict(passed=True, rows=after, migration_sha256=digest(task.MIGRATION)))


def sources(merges=None, addons=True):
    files = []
    for row in source_plan() if merges is None else merges:
        is_addon = "Interface/AddOns" in Path(row["target"]).as_posix()
        if is_addon and not addons:
            continue
        current = digest(row["target"]) if Path(row["target"]).exists() else None
        assert current in (row["before_sha256"], row["sha256"]), row["target"]
        files.append(copy(row["path"], row["target"]))
    for label, root in task.SERVERS.items():
        for source in sorted(Path(__file__).parent.glob("*")):
            if source.is_file():
                files.append(copy(source, root/"Source/AzerothCore"/source.relative_to(task.REPO)))
        files.append(copy(task.MIGRATION, root/"Source/AzerothCore"/task.MIGRATION.relative_to(task.REPO)))
        files.append(copy(task.MIGRATION, root/"Data/data/sql/updates/pending_db_world"/task.MIGRATION.name))
        if label != "dinklepack":
            relative = Path("scripts/wxl-npcbot-enchant/tests/test_empty_roster.py")
            files.append(copy(WXL/relative, root/"Source/WarcraftXL"/relative))
    if Path(__file__).with_name("README.md").exists():
        files.append(copy(Path(__file__).with_name("README.md"), task.ROOT/"Findings.md"))
    task.save(task.DELIVERY/"Source_Mirrors.json", dict(passed=True, files=files))
    return files


def clients():
    plan = ready()
    receipts, files, protected = [], [], []
    with task.lease("client-archive-write"), task.lease("wxl-runtime-write"):
        task.publisher.closed(("WoW", "WarcraftXLHost"))
        merges = [r for r in source_plan() if "Interface/AddOns" in Path(r["target"]).as_posix()]
        task.publisher.ROOT = task.DELIVERY
        task.publisher.save = lambda name,value: task.save(task.DELIVERY/name,value)
        for label, root in task.CLIENTS.items():
            tables = []
            with task.Effective(root) as effective:
                for row in (r for r in plan["tables"] if r["kind"]=="client" and r["label"]==label):
                    raw, source = effective.read(row["member"])
                    assert Path(source).name.lower()=="patch-i.mpq"
                    tables.append(candidate(row, raw, source))
                for row in (r for r in plan["protected"] if r["label"]==label):
                    raw, _ = effective.read(row["member"])
                    assert task.sha(raw)==row["sha256"]
                    protected.append(row)
            for relative in ("WarcraftXL.dll", "Utils/WarcraftXLHost.exe", "Utils/WarcraftXL/visuals/WarcraftXLVisuals.dll"):
                path = root/relative
                protected.append(dict(path=str(path),sha256=digest(path)))
            receipts.append(task.publisher.publish_archive(label+"_dbc",root/"Data/Patch-I.mpq",tables))
            with task.Effective(root) as effective:
                for row in tables:
                    raw, _ = effective.read(row["member"])
                    assert task.sha(raw)==row["sha256"]
        for row in merges:
            assert digest(row["target"]) in (row["before_sha256"], row["sha256"])
            files.append(copy(row["path"], row["target"]))
        assert all(digest(r["path"])==r["sha256"] for r in protected if "path" in r)
        task.save(task.DELIVERY/"Clients.json", dict(passed=True, archives=receipts, files=files, protected=protected,
            addon_source_commit=WXL_COMMIT, runtime_binaries_unchanged=True, gameplay_verified=False))
    print("Three client DBC archives and paperdoll addons published and read back",flush=True)


def servers():
    plan = ready(True)
    build = task.load(task.DELIVERY/"Server/Delivery/Build/Receipt.json")
    with task.lease("server-publish"), task.lease("server-dbc-write"):
        task.publisher.closed(("worldserver",))
        merges = source_plan()
        database()
        rows, files, protected = [], [], []
        for row in (r for r in plan["tables"] if r["kind"]=="server"):
            rows.append(candidate(row,Path(row["target"]).read_bytes(),row["target"]))
        for root in task.SERVERS.values():
            for name in ("CreatureDisplayInfo.dbc", "ItemDisplayInfo.dbc", "SpellIcon.dbc"):
                path = root/"Data/dbc"/name
                protected.append(dict(path=str(path),sha256=digest(path)))
        for row in rows:
            files.append(copy(row["path"],row["target"]))
        files += sources(merges, addons=False)
        database(True)
        for root in task.SERVERS.values():
            for suffix, product in build["products"].items():
                files.append(copy(product["path"], root/("worldserver."+suffix)))
        assert all(digest(r["path"])==r["sha256"] for r in protected)
        task.save(task.DELIVERY/"Servers.json",dict(passed=True,files=files,protected=protected,tables=rows,
            build_receipt=str(task.DELIVERY/"Server/Delivery/Build/Receipt.json"),gameplay_verified=False))
        command = "$p=Start-Process -FilePath 'F:\\Desktop\\Dinklepack\\worldserver.exe' " \
            "-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\\Desktop\\Dinklepack' " \
            "-WindowStyle Hidden -PassThru; $p.Id"
        result = subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",command],
            stdin=subprocess.DEVNULL,check=True,capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
        task.save(task.DELIVERY/"Started.json",dict(pid=int(result.stdout.strip()),utc=datetime.now(timezone.utc).isoformat()))
    print("Server binaries, data, SQL and source mirrors published; active worldserver started",flush=True)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "preflight":
        ready()
        report = dict(passed=True,source_merges=len(source_plan()),database=database())
        task.save(task.DELIVERY/"Preflight.json",report)
        print(json.dumps(report))
    elif mode == "sources":
        with task.lease("server-publish"):
            sources(addons=False)
    else:
        {"clients":clients,"servers":servers}[mode]()
