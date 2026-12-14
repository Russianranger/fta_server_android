"""Publish owned source/data and the shared verified binary while worldserver is closed."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import math
import os
import re
import shutil

from prepare_delivery import REPO, ROOT, SERVERS, lease, save
from deploy_clients import closed, digest, install_bytes
from verify_database import connect, snapshot, TOKENS, MIGRATION, SELECTORS


def copy_file(source, target):
    source, target = Path(source), Path(target)
    expected = digest(source)
    before = digest(target) if target.exists() else None
    if before != expected:
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name+".dk6-install-tmp")
        assert not temporary.exists(), temporary
        shutil.copyfile(source, temporary)
        assert digest(temporary) == expected
        os.replace(temporary, target)
    assert digest(target) == expected
    return dict(target=str(target), sha256=expected, before_sha256=before)


def owned_sources():
    paths = [p.relative_to(REPO) for p in (REPO/"apps/dk-tier6").rglob("*")
             if p.is_file() and "__pycache__" not in p.parts]
    paths += [Path("src/server/scripts/Custom/Custom_Spell_Scripts/dk_tier6_sets.cpp"),
              MIGRATION.relative_to(REPO)]
    return sorted(paths)


def source_mirrors():
    records = []
    loader = Path("src/server/scripts/Custom/custom_script_loader.cpp")
    for label, server in SERVERS.items():
        for relative in owned_sources():
            records.append(copy_file(REPO/relative, server/"Source/AzerothCore"/relative))
        target = server/"Source/AzerothCore"/loader
        before = target.read_bytes()
        after = before
        for old, new in ((b"void AddSC_dk_tier5_sets();", b"void AddSC_dk_tier6_sets();"),
                         (b"    AddSC_dk_tier5_sets();", b"    AddSC_dk_tier6_sets();")):
            assert after.count(old) == 1
            if new not in after:
                newline = b"\r\n" if b"\r\n" in after else b"\n"
                after = after.replace(old, old+newline+new)
            assert after.count(new) == 1
        install_bytes(target, after)
        records.append(dict(target=str(target), sha256=digest(target), existing_registrations_preserved=True))
        records.append(copy_file(MIGRATION, server/"Data/data/sql/updates/pending_db_world"/MIGRATION.name))
    for relative in owned_sources()+[loader]:
        copy_file(REPO/relative, ROOT/"Source"/relative)
    copy_file(REPO/"apps/dk-tier6/README.md", ROOT/"Findings.md")
    save("Delivery/Source_Mirrors.json", dict(files=records, utc=datetime.now(timezone.utc).isoformat()))
    return records


def apply_database():
    payload = json.loads((ROOT/"Database/Payload.json").read_text())
    overflow = {int(r["item"]) for r in json.loads((ROOT/"Database/Vendor_Plan.json").read_text())["overflow"]}
    proof = json.loads((ROOT/"Database/Validation_Proof.json").read_text())
    assert proof["passed"] and proof["migration_sha256"] == digest(MIGRATION)
    sql = MIGRATION.read_text(encoding="utf-8")
    statements = [s.strip() for s in re.sub(r"(?m)^\s*--.*$", "", sql).split(";") if s.strip()]
    assert statements[-1] == "COMMIT"
    # Also preserve all other stock of the two existing native vendors.
    SELECTORS["npc_vendor"] = "item BETWEEN 931400 AND 931423 OR entry IN (23381,25976,37527,931490)"
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT GET_LOCK('codex_dk_tier6_activation', 0) AS acquired")
        assert cursor.fetchone()["acquired"] == 1
        before = snapshot(cursor, True)
        preimage = ROOT/"Delivery/Database_Before.json"
        if not preimage.exists():
            save("Delivery/Database_Before.json", before)
        try:
            for statement in statements[:-1]:
                cursor.execute(statement)
            after = snapshot(cursor, True)
            for table, expected in payload.items():
                for row in expected:
                    assert any(all(str(actual[k]) == str(v) or isinstance(actual[k], (int, float))
                        and isinstance(v, (int, float, str))
                        and math.isclose(float(actual[k]), float(v), rel_tol=1e-6, abs_tol=1e-6)
                        for k,v in row.items()) for actual in after[table]), (table, row)
            for table, rows in before.items():
                for row in rows:
                    if table == "item_template" and row["entry"] in TOKENS:
                        assert dict(row, AllowableClass=row["AllowableClass"] | 32) in after[table]
                    elif table == "npc_vendor" and row["entry"] == 37527 and row["item"] in overflow:
                        assert row not in after[table] and dict(row, entry=931490) in after[table]
                    else:
                        assert row in after[table], ("Unrelated database row changed", table, row)
            counts = {entry:sum(r["entry"] == entry for r in after["npc_vendor"]) for entry in (37527,931490)}
            assert counts == {37527:150, 931490:38}
            outfit = next(r for r in after["mod_dress_npc_outfit"] if r["entry"] == 931490)
            assert (outfit["race"], outfit["gender"], outfit["head"]) == (26,1,0)
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        assert snapshot(cursor, True) == after
        save("Delivery/Database_After.json", after)
        receipt = dict(applied=True, migration=str(MIGRATION), sha256=digest(MIGRATION),
            payload_counts={k:len(v) for k,v in payload.items()}, vendor_stock=counts,
            existing_token_classes_preserved=True, unrelated_selected_rows_exact=True,
            utc=datetime.now(timezone.utc).isoformat())
        save("Delivery/Database_Activation.json", receipt)
        print(json.dumps(receipt), flush=True)


def data():
    plan = json.loads((ROOT/"Delivery/Plan.json").read_text())
    with lease("server-publish"), lease("server-dbc-write"):
        closed(("worldserver",))
        tables = [r for r in plan["tables"] if r["kind"] == "server"]
        for row in tables:
            assert digest(row["target"]) in (row["before_sha256"], row["sha256"]), "Rebase server DBC plan"
            assert digest(row["path"]) == row["sha256"]
        protected = {str(server/"Data/dbc/CreatureDisplayInfo.dbc"):digest(server/"Data/dbc/CreatureDisplayInfo.dbc")
                     for server in SERVERS.values()}
        records = [copy_file(row["path"], row["target"]) for row in tables]
        source_mirrors()
        apply_database()
        assert all(digest(path) == expected for path,expected in protected.items())
        save("Delivery/Server_Data.json", dict(installed=True, files=records,
            protected_creature_display_info=protected, database_verified=True, runtime_tested=False))
        print("Verified 15 server DBCs, owned source/SQL mirrors and live database", flush=True)


def binary():
    build = json.loads((ROOT/"Delivery/Build/Receipt.json").read_text())
    assert build["passed"] and build["source_unchanged"] and build["dk_tier6_compiled"]
    with lease("Burning_Legacy_Bins-build"), lease("server-publish"):
        closed(("worldserver",))
        for row in json.loads(Path(build["inputs"]).read_text())["files"]:
            assert digest(row["path"]) == row["sha256"], ("Compiled source drift", row["path"])
        for row in build["products"].values():
            assert digest(row["path"]) == row["sha256"]
        records = [copy_file(row["path"], server/("worldserver."+suffix))
                   for server in SERVERS.values() for suffix,row in build["products"].items()]
        save("Delivery/Server_Binary.json", dict(installed=True, files=records,
            build_receipt=str(ROOT/"Delivery/Build/Receipt.json"), utc=datetime.now(timezone.utc).isoformat()))
        print("Verified shared EXE/PDB across all three servers", flush=True)


if __name__ == "__main__":
    assert __debug__
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("data", "binary", "sources"))
    mode = parser.parse_args().mode
    if mode == "data":
        data()
    elif mode == "binary":
        binary()
    else:
        with lease("server-publish"):
            source_mirrors()
