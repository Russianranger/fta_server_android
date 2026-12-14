"""Publish the requested fixed NPCBot pet size adjustments using the existing build workflow."""
import argparse
from datetime import datetime, timezone
import importlib.util
from pathlib import Path
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
ROOT = Path(r"G:\WoW Stuff\Tools-master\NPCBot_Hunter_Pet_Size_20261011")
BASE = "0bc096f49d8054984d0c10a959ce5493d2f80c07"
CPP = Path("src/server/game/AI/NpcBots/bot_hunter_ai.cpp")
sys.path.insert(0, str(REPO / "apps/questie-server-bridge"))
_spec = importlib.util.spec_from_file_location("hunter_size_build", REPO / "apps/questie-server-bridge/deploy.py")
bridge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bridge)
common = bridge.common
SERVERS, connect = common.SERVERS, common.connect
save, install = common.save, common.publisher.install_bytes
bridge.ROOT, bridge.DELIVERY, bridge.BASE, bridge.CORE = ROOT, ROOT / "Delivery", BASE, [CPP]


def owned():
    return [CPP] + [p.relative_to(REPO) for p in sorted(HERE.iterdir()) if p.is_file()]


bridge.owned = owned


def prepare():
    assert not (ROOT / "Plan.json").exists(), "Keep the original deployment evidence"
    bridge.stage_sources()
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT entry,family,type_flags FROM creature_template "
                       "WHERE entry BETWEEN 70501 AND 70538 ORDER BY entry")
        pets = cursor.fetchall()
    plan = dict(utc=datetime.now(timezone.utc).isoformat(), source_base=BASE,
                database_unchanged=pets, runtime=[])
    for label, root in SERVERS.items():
        for suffix in ("exe", "pdb"):
            path = root / f"worldserver.{suffix}"
            old = common.digest(path)
            backup = ROOT / "Before/Blobs" / f"{old}.{suffix}"
            if not backup.exists():
                common.copy(path, backup)
            plan["runtime"].append(dict(path=str(path), sha256=old, backup=str(backup)))
    save(ROOT / "Plan.json", plan)
    print("Staged source merges and recorded all three server baselines", flush=True)


def publish():
    receipt = bridge.ready()
    source_plan = common.load(ROOT / "Source_Plan.json")
    plan = common.load(ROOT / "Plan.json")
    with common.lease("server-publish"), common.lease("server-publish.lock"):
        common.publisher.closed(("worldserver",))
        with connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0, "Players must log out before deployment"
        for row in plan["runtime"]:
            assert common.digest(row["path"]) == row["sha256"], row["path"]
        backups = []
        for number, row in enumerate(source_plan):
            path = Path(row["destination"])
            if path.exists():
                backup = ROOT / "Before/Sources" / str(number) / path.name
                common.copy(path, backup)
                backups.append(dict(path=str(path), backup=str(backup)))
            else:
                backups.append(dict(path=str(path), backup=None))
        save(ROOT / "Before/Source_Backups.json", backups)
        files = bridge.install_plan(source_plan)
        for root in SERVERS.values():
            for suffix, product in receipt["products"].items():
                files.append(common.copy(product["path"], root / f"worldserver.{suffix}"))
        share = ROOT / "Share"
        files.append(common.copy(receipt["products"]["exe"]["path"], share / "Server/worldserver.exe"))
        for relative in owned():
            files.append(common.copy(REPO / relative, share / "Source/AzerothCore" / relative))
        files.append(common.copy(HERE / "README.md", share / "README.md"))
        save(ROOT / "Published.json", dict(source_head=receipt["source_head"], files=files,
             utc=datetime.now(timezone.utc).isoformat(), gameplay_verified=False))
    verify()


def verify():
    receipt = bridge.ready()
    rows = common.load(ROOT / "Published.json")["files"]
    assert all(common.digest(row["path"]) == row["sha256"] for row in rows)
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT entry,family,type_flags FROM creature_template "
                       "WHERE entry BETWEEN 70501 AND 70538 ORDER BY entry")
        assert cursor.fetchall() == common.load(ROOT / "Plan.json")["database_unchanged"]
    save(ROOT / "Verified.json", dict(passed=True, files=len(rows), server_roots=len(SERVERS),
         source_head=receipt["source_head"], database_unchanged=True, gameplay_verified=False,
         utc=datetime.now(timezone.utc).isoformat()))
    print(f"Verified {len(rows)} files; all three server folders match; database unchanged", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "build", "publish", "verify"))
    mode = parser.parse_args().mode
    ROOT.mkdir(parents=True, exist_ok=True)
    {"prepare": prepare, "build": bridge.build, "publish": publish, "verify": verify}[mode]()
