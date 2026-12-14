"""Publish additive vehicle data and assets through the shared guarded deployment workflow."""
import argparse
from contextlib import ExitStack
from hashlib import sha1, sha256
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

APP = Path(__file__).resolve().parent
REPO = APP.parents[1]
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Lightforged_Warframe_20261012")
sys.path.insert(0, str(REPO / "apps/world-discoveries"))
spec = importlib.util.spec_from_file_location("warframe_archive_delivery", REPO / "apps/world-discoveries/deploy.py")
delivery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(delivery)
from common import Archive, CLIENTS, SERVERS, digest, load, save, semantic_merge
sys.path.insert(0, str(REPO / "apps/player-effect-bounds"))
spec = importlib.util.spec_from_file_location("warframe_effective", REPO / "apps/player-effect-bounds/prepare.py")
effective_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(effective_module)
Effective = effective_module.Effective
sys.path.insert(0, str(REPO / "apps/dk-tier6"))
from verify_database import connect

SCRIPT = Path("src/server/scripts/Custom/lightforged_warframe.cpp")
LOADER = Path("src/server/scripts/Custom/custom_script_loader.cpp")
CONFIG = Path("conf/dist/lightforged_warframe.conf.dist")
MIGRATION = Path("data/sql/updates/pending_db_world/rev_20261012000000_lightforged_warframe_zz_custom.sql")
BIN = Path(r"C:\AzerothCore\Burning_Legacy_Bins\bin\Release")
EDITOR = Path(r"G:\WoW Stuff\WoW Spell Editor\WoW-Spell-Editor")
CHANGELOG = Path(r"G:\Codex_Workspace\Changelogs\From_The_Ashes_Running_Changelog.md")
SCOPES = dict(creature_model_info="DisplayID=999130", creature_template="entry IN (999130,999131)",
    creature_template_model="CreatureID IN (999130,999131)",
    creature_template_movement="CreatureId IN (999130,999131)",
    creature_template_spell="CreatureID IN (999130,999131)",
    spell_script_names="ScriptName LIKE 'spell_lightforged_%'",
    spell_linked_spell="spell_trigger=251569 AND spell_effect=977102 AND type=2")


def statements():
    return [sql.strip() for sql in (REPO / MIGRATION).read_text(encoding="utf-8").split(";") if sql.strip()]


def sql_check():
    with connect() as connection, connection.cursor() as cursor:
        unrelated = {}
        for table, scope in SCOPES.items():
            cursor.execute(f"CREATE TEMPORARY TABLE `_warframe_{table}` LIKE `{table}`")
            cursor.execute(f"INSERT INTO `_warframe_{table}` SELECT * FROM `{table}` WHERE NOT ({scope}) LIMIT 20")
            cursor.execute(f"SELECT * FROM `_warframe_{table}`")
            unrelated[table] = cursor.fetchall()
        for run in range(2):
            for sql in statements():
                for table in SCOPES:
                    sql = sql.replace("`" + table + "`", "`_warframe_" + table + "`")
                cursor.execute(sql)
            for table, scope in SCOPES.items():
                cursor.execute(f"SELECT * FROM `_warframe_{table}` WHERE NOT ({scope})")
                assert cursor.fetchall() == unrelated[table], table
            for table, count in (("creature_model_info", 1), ("creature_template", 2), ("creature_template_model", 2),
                                 ("creature_template_movement", 2), ("creature_template_spell", 4),
                                 ("spell_script_names", 7), ("spell_linked_spell", 1)):
                cursor.execute(f"SELECT COUNT(*) AS n FROM `_warframe_{table}` WHERE {SCOPES[table]}")
                assert cursor.fetchone()["n"] == count, table
        connection.rollback()
    save(ROOT / "Reports/SQL_Check.json", dict(passed=True, idempotent=True,
        unrelated_rows_preserved=True, sql_sha256=digest(REPO / MIGRATION), spell_overrides_added=0))


def prepare():
    assert not (ROOT / "Reports/Deployment_Plan.json").exists(), "A deployment plan already exists"
    assert load(ROOT / "Reports/Asset_Validation.json")["passed"]
    assert load(ROOT / "Reports/Data_Validation.json")["passed"]
    additions = load(APP / "additions.json")
    plan = dict(archives=[], files=[], protected=[], installed=False)

    def file(label, target, raw):
        staged = ROOT / "Staged/Files" / label
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        backup = ROOT / "Rollback/Files" / label
        if target.exists():
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
        plan["files"].append(dict(target=str(target), staged=str(staged), backup=str(backup),
            before=digest(target) if target.exists() else None, after=digest(staged)))

    for label, client in CLIENTS.items():
        with Effective(client) as effective:
            for archive_name in ("patch-ZB.mpq", "Patch-I.mpq"):
                archive = client / "Data" / archive_name
                entries = []
                with Archive(archive) as current:
                    if archive_name == "patch-ZB.mpq":
                        for source in sorted((APP / "assets").rglob("*")):
                            if not source.is_file():
                                continue
                            member = str(source.relative_to(APP / "assets")).replace("/", "\\")
                            try:
                                effective.read(member)
                            except FileNotFoundError:
                                pass
                            else:
                                raise ValueError("Asset path already exists: " + member)
                            entries.append(dict(member=member, path=str(source), before=None, after=digest(source)))
                    else:
                        for name, rows in additions.items():
                            member = "DBFilesClient\\" + name + ".dbc"
                            raw, origin = effective.read(member)
                            output, proof = semantic_merge(name, raw, rows)
                            backup = ROOT / "Rollback/ArchiveMembers" / label / (name + ".dbc")
                            backup.parent.mkdir(parents=True, exist_ok=True)
                            backup.write_bytes(raw)
                            staged = ROOT / "Staged/Archives" / label / (name + ".dbc")
                            staged.parent.mkdir(parents=True, exist_ok=True)
                            staged.write_bytes(output)
                            entries.append(dict(member=member, path=str(staged), backup=str(backup), proof=proof,
                                before=sha256(current.read(member)).hexdigest() if current.has(member) else None,
                                after=sha256(output).hexdigest(), previous_effective_archive=str(origin)))
                plan["archives"].append(dict(key=label, target=str(archive), entries=entries,
                    stamp=[archive.stat().st_size, archive.stat().st_mtime_ns]))
        for relative in ("Wow.exe", "WarcraftXL.dll", "Utils/WarcraftXL/WarcraftXL.dll", "WTF/Config.wtf"):
            path = client / relative
            if path.is_file():
                plan["protected"].append(dict(path=str(path), sha256=digest(path)))
    for label, server in SERVERS.items():
        for name, rows in additions.items():
            target = server / "Data/dbc" / (name + ".dbc")
            baseline = target if target.is_file() else SERVERS["dinklepack"] / "Data/dbc" / target.name
            output, proof = semantic_merge(name, baseline.read_bytes(), rows)
            file(label + "/Data/dbc/" + target.name, target, output)
            plan["files"][-1]["proof"] = proof
        target = server / "configs/worldserver.conf"
        raw = target.read_bytes()
        assert not re.search(rb"^\s*LightforgedWarframe\.", raw, re.M), target
        raw += b"\n\n" + (REPO / CONFIG).read_bytes()
        file(label + "/configs/worldserver.conf", target, raw)
    for directory in (EDITOR / "WoW Spell Editor/DBC_335_wotlk", EDITOR / "Export",
                      EDITOR / "WoW Spell Editor/Export"):
        for name, rows in additions.items():
            target = directory / (name + ".dbc")
            if target.is_file():
                output, proof = semantic_merge(name, target.read_bytes(), rows)
                file("editor/" + str(target.relative_to(EDITOR)), target, output)
                plan["files"][-1]["proof"] = proof
    sql_check()
    save(ROOT / "Reports/Deployment_Plan.json", plan)
    print(json.dumps(dict(prepared=True, archives=len(plan["archives"]), files=len(plan["files"]))))


def publish(target, raw, label, receipts):
    if target.exists() and target.read_bytes() != raw:
        backup = ROOT / "Rollback/Published" / label
        backup.parent.mkdir(parents=True, exist_ok=True)
        assert not backup.exists() or backup.read_bytes() == target.read_bytes(), target
        if not backup.exists():
            shutil.copy2(target, backup)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".warframe-install-tmp")
    assert not temporary.exists()
    try:
        temporary.write_bytes(raw)
        assert digest(temporary) == sha256(raw).hexdigest()
        os.replace(temporary, target)
        assert digest(target) == sha256(raw).hexdigest()
    finally:
        temporary.unlink(missing_ok=True)
    receipts.append(dict(path=str(target), sha256=sha256(raw).hexdigest()))


def install():
    delivery.idle()
    build = load(ROOT / "Reports/Build.json")
    assert build["passed"] and build["binary_sha256"] == digest(BIN / "worldserver.exe")
    assert build["script_sha256"] == digest(REPO / SCRIPT)
    assert load(ROOT / "Reports/SQL_Check.json")["sql_sha256"] == digest(REPO / MIGRATION)
    assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=REPO, text=True).strip()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    plan = load(ROOT / "Reports/Deployment_Plan.json")
    assert not plan["installed"]
    for row in plan["files"]:
        target = Path(row["target"])
        assert (digest(target) if target.exists() else None) == row["before"], target
        assert digest(row["staged"]) == row["after"]
    sources = [p for p in APP.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    sources += [REPO / p for p in (SCRIPT, LOADER, MIGRATION, CONFIG)]
    published = []
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock", "server-publish", "server-publish.lock",
                     "server-dbc-write", "server-dbc-write.lock", "running-changelog", "running-changelog.lock"):
            stack.enter_context(delivery.lease(name))
        delivery.idle()
        for row in plan["archives"]:
            delivery.archive(ROOT, row)
            save(ROOT / "Reports/Install_Progress.json", plan)
        for row in plan["files"]:
            publish(Path(row["target"]), Path(row["staged"]).read_bytes(),
                    Path(row["staged"]).relative_to(ROOT / "Staged/Files"), published)
        for label, server in SERVERS.items():
            for source in sources:
                relative = source.relative_to(REPO)
                publish(server / "Source/AzerothCore" / relative, source.read_bytes(),
                        Path(label) / "Source/AzerothCore" / relative, published)
            for relative, source in ((Path("Data/data/sql/updates/db_world") / MIGRATION.name, REPO / MIGRATION),
                                     (Path("configs") / CONFIG.name, REPO / CONFIG)):
                publish(server / relative, source.read_bytes(), Path(label) / relative, published)
            for name in ("worldserver.exe", "worldserver.pdb"):
                publish(server / name, (BIN / name).read_bytes(), Path(label) / name, published)
        with connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0
            before = {}
            for table, scope in SCOPES.items():
                cursor.execute(f"SELECT * FROM `{table}` WHERE {scope}")
                before[table] = cursor.fetchall()
                assert not before[table], (table, "IDs already owned by other content")
            save(ROOT / "Rollback/Database.json", before)
            for sql in statements():
                cursor.execute(sql)
            sql_hash = sha1((REPO / MIGRATION).read_bytes()).hexdigest()
            cursor.execute("SELECT hash FROM updates WHERE name=%s", (MIGRATION.name,))
            assert cursor.fetchone() is None
            cursor.execute("INSERT INTO updates (name,hash,state,speed) VALUES (%s,%s,'RELEASED',0)",
                           (MIGRATION.name, sql_hash))
            connection.commit()
            save(ROOT / "Reports/SQL_Applied.json", dict(passed=True, templates=2, bindings=6,
                spell_overrides_added=0, permanent_spawns_added=0))
        for row in plan["protected"]:
            assert digest(row["path"]) == row["sha256"], row["path"]
        entry = (
            "\n## 2026-10-12 - Lightforged Warframe\n\n"
            "- Added a player-piloted combat vehicle with Judgment Blast, Purifying Flame and Crusader Leap.\n"
            "- Imported the original Legion model, combat effect assets, icons and sounds into unique paths.\n"
            "- Optional free flight uses native vehicle control. Duration, cooldown, zones, health and speeds "
            "are configurable. Default summon: 45 seconds, 10-minute cooldown.\n"
            "- Added native DBC definitions and two creature templates; no spell_dbc overrides.\n"
            "- Deployed three clients, three servers, source copies and applicable editor DBCs.\n"
            f"- Source commit: `{commit}`. Evidence, rollback and loose files: `{ROOT}`.\n"
            "- Build and asset validation pass. Native packet tests and rendered/listening tests "
            "are recorded separately.\n")
        publish(CHANGELOG, CHANGELOG.read_bytes() + entry.encode(), Path("changelog.md"), published)
    plan.update(installed=True, commit=commit, published_files=published,
                binary_sha256=build["binary_sha256"], rendered=False, listening=False)
    save(ROOT / "Reports/Installed.json", plan)
    package()
    print(json.dumps(dict(installed=True, clients=3, servers=3, commit=commit)))


def package():
    installed = load(ROOT / "Reports/Installed.json")
    share = ROOT / "Share"
    for path in (APP / "assets").rglob("*"):
        if path.is_file():
            target = share / "Client" / path.relative_to(APP / "assets")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    for name in (*load(APP / "additions.json"), "Talent"):
        for directory, source in (("Client/DBFilesClient", ROOT / "Staged/Archives/chromie"),
                                  ("Server/Data/dbc", SERVERS["dinklepack"] / "Data/dbc")):
            target = share / directory / (name + ".dbc")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / target.name, target)
    for relative in (Path("worldserver.exe"), Path("worldserver.pdb"),
                     Path("configs") / CONFIG.name, Path("Data/data/sql/updates/db_world") / MIGRATION.name):
        target = share / "Server" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SERVERS["dinklepack"] / relative, target)
    for path in [p for p in APP.rglob("*") if p.is_file() and "__pycache__" not in p.parts] + \
                [REPO / p for p in (SCRIPT, LOADER, MIGRATION, CONFIG)]:
        target = share / "Source" / path.relative_to(REPO)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    from revise import DK_MIGRATION, EXTRA_SOURCES, SHAMAN_MIGRATION
    for relative in EXTRA_SOURCES:
        target = share / "Source" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / relative, target)
    for migration in (DK_MIGRATION, SHAMAN_MIGRATION):
        target = share / "Server/Data/data/sql/updates/db_world" / migration.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / migration, target)
    shutil.copy2(APP / "README.txt", share / "README.txt")
    (share / "SourceCommit.txt").write_text(installed["commit"] + "\n", encoding="utf-8", newline="\n")
    manifest = [dict(path=str(path.relative_to(share)), bytes=path.stat().st_size, sha256=digest(path))
                for path in share.rglob("*") if path.is_file() and path.name != "Manifest.json"]
    save(share / "Manifest.json", dict(commit=installed["commit"], files=manifest))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "install", "package"))
    {"prepare": prepare, "install": install, "package": package}[parser.parse_args().action]()
