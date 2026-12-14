"""Publish the checked quest migration; let the existing server updater apply it."""
from pathlib import Path
import hashlib
import subprocess
import sys
import verify as task


def publish():
    checks = task.common.load(task.ROOT / "Verification/Checks.json")
    assert checks["passed"] and checks["native"]["passed"]
    assert task.common.digest(task.SQL) == checks["sql_sha256"]
    assert all(task.common.digest(p) == sha for p, sha in checks["native"]["source_hashes"].items())
    before = task.common.load(task.ROOT / "Protected_Before.json")
    with task.common.lease("server-publish"):
        task.common.publisher.closed(("worldserver",))
        with task.common.connect() as conn, conn.cursor() as cur:
            assert task.snapshot(cur) == before
            cur.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cur.fetchone()["n"] == 0
        files = []
        for root in task.common.SERVERS.values():
            for dest in (root / "Source/AzerothCore" / task.SQL.relative_to(task.REPO),
                         root / "Data/data/sql/updates/pending_db_world" / task.SQL.name):
                assert not dest.exists() or task.common.digest(dest) == checks["sql_sha256"]
                files.append(task.common.copy(task.SQL, dest))
            for source in sorted(Path(__file__).parent.iterdir()):
                if source.is_file():
                    files.append(task.common.copy(source, root / "Source/AzerothCore" / source.relative_to(task.REPO)))
        files.append(task.common.copy(task.SQL, task.ROOT / "Share" / task.SQL.name))
        executable = task.common.SERVERS["dinklepack"] / "worldserver.exe"
        task.common.save(task.DELIVERY / "Published.json", dict(files=files, sql_sha256=checks["sql_sha256"],
            source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=task.REPO, text=True).strip(),
            executable=str(executable), executable_sha256=task.common.digest(executable)))
    print("SQL published to F:/G: runtime/source folders and the loose share folder")


def verify():
    before = task.common.load(task.ROOT / "Protected_Before.json")
    receipt = task.common.load(task.DELIVERY / "Published.json")
    assert task.common.digest(receipt["executable"]) == receipt["executable_sha256"]
    for row in receipt["files"]:
        assert task.common.digest(row["path"]) == row["sha256"], row["path"]
    with task.common.connect() as conn, conn.cursor() as cur:
        after = task.snapshot(cur)
        task.verify_change(before, after)
        cur.execute("SELECT name,hash,state FROM updates WHERE name=%s", (task.SQL.name,))
        update = cur.fetchone()
        assert update and update["hash"].lower() == hashlib.sha1(task.SQL.read_bytes()).hexdigest()
    task.common.save(task.DELIVERY / "Final_Verification.json", receipt | dict(passed=True, updater=update,
        changed_entries=list(task.ENTRIES), quest_data_and_outfits_preserved=True, in_game_verified=False))
    print("Live migration, all 12 prisoners, protected quest data and every published hash verified")


if __name__ == "__main__":
    {"publish": publish, "verify": verify}[sys.argv[1]]()
