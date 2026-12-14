"""Publish the reviewed native disenchant-requirement correction while worldserver is offline."""
import hashlib
from pathlib import Path

from support import MIGRATION, REPO, ROOT, connect, digest, lease, load, publisher, query, save


def main():
    publisher.closed(("worldserver",))
    assert not query("SELECT guid FROM acore_characters.characters WHERE online<>0")
    correction = load(ROOT / "Reports/Disenchant_Parity_Plan.json")
    assert not correction["applied"]
    source = REPO / "data/sql/updates/pending_db_world" / MIGRATION
    assert digest(source) == correction["new_sql_sha256"]
    original = ROOT / "Preparation_Revisions/Before_Disenchant_Parity.sql"
    old_hash = hashlib.sha1(original.read_bytes()).hexdigest()
    new_hash = hashlib.sha1(source.read_bytes()).hexdigest()
    plan = load(ROOT / "Reports/Installed.json")
    files = [r for r in plan["files"] if Path(r["target"]).name == MIGRATION]
    assert len(files) == 5
    with lease("server-publish"):
        for row in files:
            assert digest(row["target"]) == row["sha256"], row["target"]
        with connect() as db, db.cursor() as cursor:
            cursor.execute("SELECT hash FROM updates WHERE name=%s FOR UPDATE", (MIGRATION,))
            assert cursor.fetchone()["hash"].casefold() == old_hash
            before = []
            for change in correction["changes"]:
                cursor.execute("SELECT * FROM item_template WHERE entry=%s FOR UPDATE", (change["entry"],))
                item = cursor.fetchone()
                assert item["RequiredDisenchantSkill"] == change["before"]
                before.append(item)
                cursor.execute("UPDATE item_template SET RequiredDisenchantSkill=%s WHERE entry=%s",
                               (change["after"], change["entry"]))
            cursor.execute("UPDATE updates SET hash=%s WHERE name=%s", (new_hash, MIGRATION))
            save(ROOT / "Rollback/Disenchant_Parity_Before.json", before)
            db.commit()
        for row in files:
            for target in (row["path"], row["target"]):
                publisher.install_bytes(target, source.read_bytes())
            row["sha256"] = digest(source)
        correction.update(applied=True, migration_sha1=new_hash, live_rows=len(correction["changes"]))
        save(ROOT / "Reports/Disenchant_Parity_Applied.json", correction)
        save(ROOT / "Reports/Disenchant_Parity_Plan.json", correction)
        save(ROOT / "Reports/Installed.json", plan)
        save(ROOT / "Reports/Deployment_Plan.json", plan)
    print("Synchronized eight native disenchant requirements and all runtime/source SQL copies.")


if __name__ == "__main__":
    main()
