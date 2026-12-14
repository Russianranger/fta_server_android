"""Merge and publish the two mounts using the existing guarded archive delivery helpers."""
import argparse
from contextlib import ExitStack
from hashlib import sha1, sha256
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

APP = Path(__file__).resolve().parent
REPO = APP.parents[1]
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Undead_Paladin_Mount_20261011")
sys.path.insert(0, str(REPO / "apps/world-discoveries"))
spec = importlib.util.spec_from_file_location("mount_archive_delivery", REPO / "apps/world-discoveries/deploy.py")
delivery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(delivery)
from common import Archive, CLIENTS, DBC, SERVERS, digest, load, save, semantic_merge
sys.path.insert(0, str(REPO / "apps/player-effect-bounds"))
from prepare import Effective
sys.path.insert(0, str(REPO / "apps/dk-tier6"))
from verify_database import connect

SCRIPT = Path("src/server/scripts/Custom/paladin_traversal.cpp")
MIGRATION = Path("data/sql/updates/pending_db_world/rev_20261011235900_undead_paladin_mount_zz_custom.sql")
BIN = Path(r"C:\AzerothCore\Burning_Legacy_Bins\bin\Release")
EDITOR = Path(r"G:\WoW Stuff\WoW Spell Editor\WoW-Spell-Editor")
SPELLS = (13819, 23214, 34769, 34767)
CHANGELOG = Path(r"G:\Codex_Workspace\Changelogs\From_The_Ashes_Running_Changelog.md")


def statements():
    return [text.strip() for text in (REPO / MIGRATION).read_text(encoding="utf-8").split(";")
            if text.strip()]


def sql_check():
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute("CREATE TEMPORARY TABLE `_mount_binding` LIKE `spell_script_names`")
        cursor.execute("INSERT INTO `_mount_binding` SELECT * FROM `spell_script_names`")
        cursor.execute("SELECT * FROM `_mount_binding` ORDER BY spell_id,ScriptName")
        before = cursor.fetchall()
        for _ in range(2):
            for sql in statements():
                cursor.execute(sql.replace("`spell_script_names`", "`_mount_binding`"))
            cursor.execute("SELECT * FROM `_mount_binding` ORDER BY spell_id,ScriptName")
            after = cursor.fetchall()
            expected = sorted(before + [dict(spell_id=spell, ScriptName="spell_pal_forsaken_mount")
                                       for spell in SPELLS], key=lambda row: (row["spell_id"], row["ScriptName"]))
            assert after == expected
        connection.rollback()
    save(ROOT / "Reports/SQL_Check.json", dict(passed=True, idempotent=True, unrelated_bindings_preserved=True,
                                             sql_sha256=digest(REPO / MIGRATION)))


def prepare():
    previous = ROOT / "Reports/Deployment_Plan.json"
    if previous.exists():
        prior = load(previous)
        assert not prior["installed"]
        for row in prior["archives"]:
            archive = Path(row["target"])
            assert [archive.stat().st_size, archive.stat().st_mtime_ns] == row["stamp"]
        for row in prior["files"]:
            target = Path(row["target"])
            assert (digest(target) if target.exists() else None) == row["before"]
    additions = load(APP / "additions.json")
    assert load(ROOT / "Assets.json")["passed"]
    plan = dict(archives=[], files=[], protected=[], installed=False)

    def file(label, target, raw):
        staged = ROOT / "Staged/Files" / label
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        backup = ROOT / "Rollback/Files" / label
        previous = None
        if target.exists():
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
            previous = digest(backup)
        plan["files"].append(dict(target=str(target), staged=str(staged), backup=str(backup),
                                  before=previous, after=digest(staged)))

    for label, client in CLIENTS.items():
        with Effective(client) as effective:
            for name in ("Spell", "CreatureSoundData", "SoundEntries", "FootstepTerrainLookup"):
                raw, source = effective.read("DBFilesClient\\" + name + ".dbc")
                plan["protected"].append(dict(client=label, member="DBFilesClient\\" + name + ".dbc",
                                              sha256=sha256(raw).hexdigest(), source=str(source)))
            for archive_name in ("patch-ZB.mpq", "Patch-I.mpq"):
                archive = client / "Data" / archive_name
                entries = []
                if archive_name == "patch-ZB.mpq":
                    for source in sorted((APP / "assets").rglob("*")):
                        if source.is_file():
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
                        raw, current = effective.read(member)
                        assert current == archive
                        output, proof = semantic_merge(name, raw, rows)
                        backup = ROOT / "Rollback/ArchiveMembers" / label / (name + ".dbc")
                        backup.parent.mkdir(parents=True, exist_ok=True)
                        backup.write_bytes(raw)
                        staged = ROOT / "Staged/Archives" / label / (name + ".dbc")
                        staged.parent.mkdir(parents=True, exist_ok=True)
                        staged.write_bytes(output)
                        entries.append(dict(member=member, path=str(staged), backup=str(backup), proof=proof,
                                            before=sha256(raw).hexdigest(), after=sha256(output).hexdigest()))
                plan["archives"].append(dict(key=label, target=str(archive), entries=entries,
                    stamp=[archive.stat().st_size, archive.stat().st_mtime_ns]))
    for label, server in SERVERS.items():
        for name, rows in additions.items():
            target = server / "Data/dbc" / (name + ".dbc")
            output, proof = semantic_merge(name, target.read_bytes(), rows)
            file(label + "/Data/dbc/" + name + ".dbc", target, output)
    for directory in (EDITOR / "WoW Spell Editor/DBC_335_wotlk", EDITOR / "WoW Spell Editor/Export"):
        for name, rows in additions.items():
            target = directory / (name + ".dbc")
            if target.is_file():
                output, proof = semantic_merge(name, target.read_bytes(), rows)
                file("editor/" + directory.name + "/" + target.name, target, output)
    original = (ROOT / "Before/paladin_traversal.cpp").read_bytes()
    for server in SERVERS.values():
        target = server / "Source/AzerothCore" / SCRIPT
        assert not target.exists() or target.read_bytes() in (original, (REPO / SCRIPT).read_bytes()), target
    sql_check()
    save(ROOT / "Reports/Deployment_Plan.json", plan)
    print(json.dumps(dict(archives=len(plan["archives"]), dbc_files=len(plan["files"]), prepared=True)))


def install_file(target, raw, label, receipts):
    if target.exists() and target.read_bytes() != raw:
        backup = ROOT / "Rollback/Published" / label
        backup.parent.mkdir(parents=True, exist_ok=True)
        if backup.exists():
            assert backup.read_bytes() == target.read_bytes()
        else:
            shutil.copy2(target, backup)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".mount-install-tmp")
    assert not temporary.exists()
    try:
        temporary.write_bytes(raw)
        assert temporary.read_bytes() == raw
        os.replace(temporary, target)
        assert target.read_bytes() == raw
    finally:
        if temporary.exists():
            temporary.unlink()
    receipts.append(dict(path=str(target), sha256=sha256(raw).hexdigest()))


def install():
    delivery.idle()
    assert load(ROOT / "Reports/Build.json")["passed"]
    assert load(ROOT / "Reports/SQL_Check.json")["sql_sha256"] == digest(REPO / MIGRATION)
    assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=REPO, text=True).strip()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    plan = load(ROOT / "Reports/Deployment_Plan.json")
    assert not plan["installed"]
    for row in plan["files"]:
        target = Path(row["target"])
        assert (digest(target) if target.exists() else None) == row["before"]
        assert digest(row["staged"]) == row["after"]
    published = []
    source_files = [path for path in APP.rglob("*") if path.is_file() and "__pycache__" not in path.parts]
    source_files += [REPO / SCRIPT, REPO / MIGRATION]
    share = ROOT / "Share"
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock", "server-publish", "server-publish.lock",
                     "server-dbc-write", "server-dbc-write.lock", "running-changelog", "running-changelog.lock"):
            stack.enter_context(delivery.lease(name))
        delivery.idle()
        for row in plan["archives"]:
            delivery.archive(ROOT, row)
            save(ROOT / "Reports/Install_Progress.json", plan)
        for row in plan["files"]:
            install_file(Path(row["target"]), Path(row["staged"]).read_bytes(),
                         Path(row["staged"]).relative_to(ROOT / "Staged/Files"), published)
        build = load(ROOT / "Reports/Build.json")
        assert digest(BIN / "worldserver.exe") == build["binary_sha256"]
        assert digest(REPO / SCRIPT) == build["script_sha256"]
        for label, server in SERVERS.items():
            for source in source_files:
                relative = source.relative_to(REPO)
                install_file(server / "Source/AzerothCore" / relative, source.read_bytes(),
                             Path(label) / "Source/AzerothCore" / relative, published)
            runtime = server / "Data/data/sql/updates/db_world" / MIGRATION.name
            install_file(runtime, (REPO / MIGRATION).read_bytes(), Path(label) / runtime.relative_to(server), published)
            for name in ("worldserver.exe", "worldserver.pdb"):
                install_file(server / name, (BIN / name).read_bytes(), Path(label) / name, published)
        with connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0
            cursor.execute("SELECT * FROM spell_script_names WHERE spell_id IN (13819,23214,34769,34767)")
            before = cursor.fetchall()
            save(ROOT / "Rollback/Bindings.json", before)
            for sql in statements():
                cursor.execute(sql)
            cursor.execute("SELECT * FROM spell_script_names WHERE spell_id IN (13819,23214,34769,34767)")
            after = cursor.fetchall()
            assert len(after) == len(before) + 4
            assert all(row in after for row in before)
            cursor.execute("SELECT hash FROM updates WHERE name=%s", (MIGRATION.name,))
            existing = cursor.fetchone()
            sql_hash = sha1((REPO / MIGRATION).read_bytes()).hexdigest()
            assert existing is None or existing["hash"] == sql_hash
            if existing is None:
                cursor.execute("INSERT INTO updates (name,hash,state,speed) VALUES (%s,%s,'RELEASED',0)",
                               (MIGRATION.name, sql_hash))
            connection.commit()
            save(ROOT / "Reports/SQL_Applied.json", dict(bindings=after, no_spell_overrides=True))
        for source in (APP / "assets").rglob("*"):
            if source.is_file():
                target = share / "Client" / source.relative_to(APP / "assets")
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
        for name in load(APP / "additions.json"):
            target = share / "Client/DBFilesClient" / (name + ".dbc")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / "Staged/Archives/chromie" / target.name, target)
        for path in source_files:
            target = share / "Source" / path.relative_to(REPO)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
        for label, server in SERVERS.items():
            if label != "dinklepack":
                continue
            for relative in (Path("worldserver.exe"), Path("worldserver.pdb"),
                             Path("Data/dbc/CreatureModelData.dbc"), Path("Data/dbc/CreatureDisplayInfo.dbc"),
                             Path("Data/data/sql/updates/db_world") / MIGRATION.name):
                target = share / "Server" / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(server / relative, target)
        shutil.copy2(APP / "README.txt", share / "README.txt")
        (share / "SourceCommit.txt").write_text(commit + "\n", encoding="utf-8", newline="\n")
        for row in plan["protected"]:
            with Effective(CLIENTS[row["client"]]) as effective:
                raw, archive = effective.read(row["member"])
                assert str(archive) == row["source"] and sha256(raw).hexdigest() == row["sha256"]
        entry = (
            "\n## 2026-10-12 - Undead paladin mounts\n\n"
            "- Undead paladins now use a Forsaken Warhorse and armored Charger "
            "through their existing mount spells.\n"
            "- Divine Steed uses the matching Charger. Deathcharger hoofstep and rearing sounds are retained.\n"
            "- Repainted both body atlases at 1024x1024; native UVs, alpha and glow masks are preserved.\n"
            "- Added two native models and displays; preserved riding requirements, "
            "speeds and other races' mounts.\n"
            "- Deployed all three clients, server DBCs/binaries, runtime SQL, "
            "source copies and applicable editor DBCs.\n"
            f"- Source commit: `{commit}`. Rollback and loose package: `{ROOT}`.\n"
            "- Asset checks and build pass. Native gameplay and rendered/listening "
            "validation are recorded separately.\n"
        )
        prior = CHANGELOG.read_bytes()
        (ROOT / "Rollback/Running_Changelog.md").write_bytes(prior)
        install_file(CHANGELOG, prior + entry.encode("utf-8"), Path("changelog.md"), published)
    plan.update(installed=True, commit=commit, published_files=published, share=str(share),
                binary_sha256=build["binary_sha256"], rendered_client_verified=False)
    save(ROOT / "Reports/Installed.json", plan)
    manifest = [dict(path=str(path.relative_to(share)), bytes=path.stat().st_size, sha256=digest(path))
                for path in share.rglob("*") if path.is_file()]
    save(share / "Manifest.json", dict(commit=commit, files=manifest))
    print(json.dumps(dict(installed=True, clients=3, servers=3, share=str(share))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "install"))
    action = parser.parse_args().action
    prepare() if action == "prepare" else install()
