"""Merge only owned texture fields and publish under the established shared deployment locks."""
from contextlib import ExitStack
import importlib.util
import json
from pathlib import Path
import shutil
import sys

import common
from common import ROOT, EVIDENCE, REPO, data, save, sha


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Reuse the established MPQ writer, including unnamed compressed-block preservation checks.
world = REPO / "apps/world-discoveries"
sys.path.insert(0, str(world))
world_common = load_module("outfit_world_common", world / "common.py")
sys.modules["common"] = world_common
try:
    writer = load_module("outfit_world_deploy", world / "deploy.py")
finally:
    sys.modules["common"] = common

MIGRATION = "2026_10_14_05_starter_outfit_textures_zz_custom.sql"
SOURCE_SQL = REPO / "data/sql/updates/pending_db_world" / MIGRATION
MEMBER = "DBFilesClient\\ItemDisplayInfo.dbc"


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def changes():
    return {e["id"]: {k: (e["before"][k], v) for k, v in e["after"].items()
                      if v != e["before"][k]} for e in load(ROOT / "Display_Edits.json")}


def merge(raw):
    dbc = data.DBC("ItemDisplayInfo", raw)
    edits = changes()
    for identity, fields in edits.items():
        row = dict(dbc.rows[identity])
        for key, (before, after) in fields.items():
            assert key.startswith("Texture[") and after.startswith("FTA_ST26_")
            assert row[key] in (before, after), (identity, key, row[key])
            row[key] = after
        dbc.put(row)
    result = dbc.encode()
    verified = data.DBC("ItemDisplayInfo", result)
    original = data.DBC("ItemDisplayInfo", raw)
    assert set(verified.rows) == set(original.rows)
    for identity, row in original.rows.items():
        if identity not in edits:
            assert verified.records[identity] == original.records[identity]
        for key, value in row.items():
            expected = edits.get(identity, {}).get(key, (None, value))[1]
            assert verified.rows[identity][key] == expected
    return result


def sql():
    edits = changes()
    before = load(EVIDENCE / "existing-overrides.json")
    lines = ["-- Update only pre-existing starter wardrobe display overrides.",
             "-- Native client/server DBCs supply all 37 displays; do not create duplicate override rows.",
             "-- Item identities, starter selection, stats, geosets and unrelated textures remain unchanged."]
    for row in before:
        identity = int(row["ID"])
        fields = edits[identity]
        for key, (old, new) in fields.items():
            column = "Texture_" + str(int(key[8:-1]) + 1)
            assert row[column] == old, (identity, column)
            lines.append(f"UPDATE `itemdisplayinfo_dbc` SET `{column}` = '{new}' WHERE `ID` = {identity};")
    SOURCE_SQL.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    save(Path(__file__).parent / "display_changes.json", edits)
    save(Path(__file__).parent / "asset_manifest.json",
         [{k: a[k] for k in ("member", "sha256")} for a in load(ROOT / "Asset_Manifest.json")])


def prepare():
    assert not (EVIDENCE / "Reports/Deployment_Plan.json").exists()
    sql()
    plan = dict(archives=[], files=[], protected=[], installed=False)
    assets = load(ROOT / "Asset_Manifest.json")
    assert len(assets) == len({a["member"].lower() for a in assets}) == 122

    def file(label, target, output):
        staged = EVIDENCE / "Staged" / label
        backup = EVIDENCE / "Rollback/Files" / label
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(output)
        before = None
        if target.exists():
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
            before = sha(backup.read_bytes())
        plan["files"].append(dict(target=str(target), staged=str(staged), backup=str(backup),
                                  before=before, after=sha(output)))

    for key, client in world_common.CLIENTS.items():
        for name in ("patch-ZB.mpq", "Patch-I.mpq"):
            path = client / "Data" / name
            entries = []
            with data.Archive(path) as archive:
                if name == "patch-ZB.mpq":
                    assert not archive.has(MEMBER), "A later DBC would shadow Patch-I"
                    for asset in assets:
                        assert not archive.has(asset["member"]), (path, asset["member"])
                        assert sha(Path(asset["path"]).read_bytes()) == asset["sha256"]
                        entries.append(dict(member=asset["member"], path=asset["path"],
                                            before=None, after=asset["sha256"]))
                else:
                    raw = archive.read(MEMBER)
                    output = merge(raw)
                    staged = EVIDENCE / "Staged" / key / "ItemDisplayInfo.dbc"
                    backup = EVIDENCE / "Rollback/ArchiveMembers" / key / "ItemDisplayInfo.dbc"
                    for target, content in ((staged, output), (backup, raw)):
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(content)
                    entries.append(dict(member=MEMBER, path=str(staged), backup=str(backup),
                                        before=sha(raw), after=sha(output)))
                    for member in ("DBFilesClient\\Item.dbc", "DBFilesClient\\CharStartOutfit.dbc"):
                        plan["protected"].append(dict(archive=str(path), member=member,
                                                     sha256=sha(archive.read(member))))
            plan["archives"].append(dict(key=key, target=str(path), entries=entries,
                stamp=[path.stat().st_size, path.stat().st_mtime_ns]))
    for key, server in world_common.SERVERS.items():
        target = server / "Data/dbc/ItemDisplayInfo.dbc"
        file(key + "/ItemDisplayInfo.dbc", target, merge(target.read_bytes()))
        target = server / "Data/data/sql/updates/db_world" / MIGRATION
        file(key + "/" + MIGRATION, target, SOURCE_SQL.read_bytes())
        for relative in ("Data/dbc/Item.dbc", "Data/dbc/CharStartOutfit.dbc", "worldserver.exe",
                         "configs/worldserver.conf"):
            path = server / relative
            plan["protected"].append(dict(path=str(path), sha256=sha(path.read_bytes())))
    save(EVIDENCE / "Reports/Deployment_Plan.json", plan)
    print("Prepared 122 private textures and 37 display edits for three clients and three servers.", flush=True)


def verify(plan):
    for row in plan["protected"]:
        if "archive" in row:
            with data.Archive(row["archive"]) as archive:
                actual = sha(archive.read(row["member"]))
        else:
            actual = sha(Path(row["path"]).read_bytes())
        assert actual == row["sha256"], row
    for row in plan["files"]:
        assert sha(Path(row["target"]).read_bytes()) == row["after"], row["target"]
    for row in plan["archives"]:
        with data.Archive(row["target"]) as archive:
            for entry in row["entries"]:
                assert sha(archive.read(entry["member"])) == entry["after"], entry["member"]


def install():
    plan = load(EVIDENCE / "Reports/Deployment_Plan.json")
    assert not plan["installed"]
    assert load(EVIDENCE / "Reports/Validation.json")["passed"]
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock", "server-dbc-write",
                     "server-dbc-write.lock", "server-publish", "server-publish.lock"):
            stack.enter_context(writer.lease(name))
        writer.idle()
        for row in plan["files"]:
            path = Path(row["target"])
            assert (sha(path.read_bytes()) if path.exists() else None) == row["before"], path
            assert sha(Path(row["staged"]).read_bytes()) == row["after"]
        # All artifacts are ready and unlocked before making any live changes.
        for row in plan["archives"]:
            path = Path(row["target"])
            writer.exclusive(path)
            assert [path.stat().st_size, path.stat().st_mtime_ns] == row["stamp"], path
            for entry in row["entries"]:
                assert sha(Path(entry["path"]).read_bytes()) == entry["after"]
        previous = load(EVIDENCE / "existing-overrides.json")
        current = data.query("SELECT * FROM itemdisplayinfo_dbc WHERE ID IN ("
                             + ",".join(str(r["ID"]) for r in previous) + ")")
        assert current == previous, "Existing display overrides changed after staging"
        for row in plan["archives"]:
            writer.archive(EVIDENCE, row)
            save(EVIDENCE / "Reports/Install_Progress.json", plan)
        writer.idle()
        for row in plan["files"]:
            path = Path(row["target"])
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(row["staged"], path)
            row["installed"] = True
        verify(plan)
        plan["installed"] = True
        save(EVIDENCE / "Reports/Installed.json", plan)
    print("Installed and hash-verified all six archive updates and three server copies.", flush=True)


if __name__ == "__main__":
    {"prepare": prepare, "install": install,
     "verify": lambda: verify(load(EVIDENCE / "Reports/Installed.json"))}[sys.argv[1]]()
