"""Build and narrowly publish NPCBot pet size configuration to maintained server folders."""
import argparse
from datetime import datetime, timezone
import importlib.util
from pathlib import Path
import re
import sys

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
ROOT = Path(r"G:\WoW Stuff\Tools-master\NPCBot_Pet_Size_Config_20261011")
BASE = "2aec43b59b28744aab167e0d048af1a3f95f7eba"
_spec = importlib.util.spec_from_file_location(
    "previous_pet_delivery", REPO / "apps/npcbot-hunter-pet-size/maintain.py")
previous = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(previous)
bridge, common = previous.bridge, previous.common
SERVERS, connect = common.SERVERS, common.connect
save, install = common.save, common.publisher.install_bytes
CORE = [Path("src/server/game/AI/NpcBots") / name for name in (
    "botconfig.cpp", "botconfig.h", "bpet_ai.cpp", "bpet_ai.h", "bot_hunter_ai.cpp", "bot_warlock_ai.cpp",
    "bpet_sea_witch.cpp")]
CORE += [Path("src/server/game/Entities/Creature/Creature.cpp"),
         Path("src/server/apps/worldserver/worldserver.conf.dist")]
bridge.ROOT, bridge.DELIVERY, bridge.BASE, bridge.CORE = ROOT, ROOT / "Delivery", BASE, CORE


def owned():
    return CORE + [p.relative_to(REPO) for p in sorted(HERE.iterdir()) if p.is_file()]


bridge.owned = owned


def defaults():
    text = (REPO / "src/server/apps/worldserver/worldserver.conf.dist").read_text(encoding="utf-8-sig")
    start = text.index("#\n#    NpcBot.Pet.Scale.*")
    end = text.index("#\n#    NpcBot.AltBots.Enable", start)
    return text[start:end]


def pet_models(cursor):
    cursor.execute("SELECT ct.entry,ct.family,ct.type_flags,ct.flags_extra,ctm.CreatureDisplayID,"
                   "CAST(ctm.DisplayScale AS DOUBLE) AS scale,ctm.Probability "
                   "FROM creature_template ct JOIN creature_template_model ctm ON ctm.CreatureID=ct.entry "
                   "WHERE ct.entry BETWEEN 70501 AND 70595 ORDER BY ct.entry,ctm.Idx")
    return cursor.fetchall()


def prepare():
    assert not (ROOT / "Plan.json").exists(), "Keep the original deployment evidence"
    bridge.stage_sources()
    block = defaults()
    configs = []
    for label, root in SERVERS.items():
        for name in ("worldserver.conf", "worldserver.conf.dist"):
            path = root / "configs" / name
            raw = path.read_bytes()
            text = raw.decode("utf-8-sig").replace("\r\n", "\n")
            assert not re.search(r"^NpcBot\.Pet\.Scale\.", text, re.M), str(path)
            marker = "NpcBot.Enable = 1\n\n"
            assert text.count(marker) == 1, str(path)
            result = text.replace(marker, marker + block, 1)
            candidate = ROOT / "Delivery/Configs" / label / name
            data = result.replace("\n", "\r\n" if b"\r\n" in raw else "\n").encode("utf-8")
            if raw.startswith(b"\xef\xbb\xbf"):
                data = b"\xef\xbb\xbf" + data
            install(candidate, data)
            configs.append(dict(source=str(candidate), destination=str(path), before=common.digest(path),
                                sha256=common.digest(candidate)))
    with connect() as connection, connection.cursor() as cursor:
        pets = pet_models(cursor)
    plan = dict(utc=datetime.now(timezone.utc).isoformat(), source_base=BASE,
                database_unchanged=pets, runtime=[], configs=configs)
    for root in SERVERS.values():
        for suffix in ("exe", "pdb"):
            path = root / f"worldserver.{suffix}"
            old = common.digest(path)
            backup = ROOT / "Before/Blobs" / f"{old}.{suffix}"
            if not backup.exists():
                common.copy(path, backup)
            plan["runtime"].append(dict(path=str(path), sha256=old, backup=str(backup)))
    save(ROOT / "Plan.json", plan)
    print("Prepared source/config merges and backed up the three server binaries", flush=True)


def publish():
    receipt = bridge.ready()
    plan = common.load(ROOT / "Plan.json")
    source_plan = common.load(ROOT / "Source_Plan.json") + plan["configs"]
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
            backup = ROOT / "Before/Sources_Configs" / str(number) / path.name if path.exists() else None
            if backup:
                common.copy(path, backup)
            backups.append(dict(path=str(path), backup=str(backup) if backup else None))
        save(ROOT / "Before/Source_Config_Backups.json", backups)
        files = bridge.install_plan(source_plan)
        for root in SERVERS.values():
            for suffix, product in receipt["products"].items():
                files.append(common.copy(product["path"], root / f"worldserver.{suffix}"))
        share = ROOT / "Share"
        files.append(common.copy(receipt["products"]["exe"]["path"], share / "Server/worldserver.exe"))
        for relative in owned():
            files.append(common.copy(REPO / relative, share / "Source/AzerothCore" / relative))
        files.append(common.copy(HERE / "README.md", share / "README.md"))
        fragment = share / "Server/configs/NPCBot_Pet_Sizes.conf.fragment"
        install(fragment, defaults().encode("utf-8"))
        files.append(dict(path=str(fragment), sha256=common.digest(fragment)))
        save(ROOT / "Published.json", dict(source_head=receipt["source_head"], files=files,
             utc=datetime.now(timezone.utc).isoformat(), gameplay_verified=False))
    verify()


def verify():
    receipt = bridge.ready()
    rows = common.load(ROOT / "Published.json")["files"]
    assert all(common.digest(row["path"]) == row["sha256"] for row in rows)
    with connect() as connection, connection.cursor() as cursor:
        assert pet_models(cursor) == common.load(ROOT / "Plan.json")["database_unchanged"]
    save(ROOT / "Verified.json", dict(passed=True, files=len(rows), server_roots=len(SERVERS),
         source_head=receipt["source_head"], database_unchanged=True, gameplay_verified=False,
         utc=datetime.now(timezone.utc).isoformat()))
    print(f"Verified {len(rows)} published files across three server roots; database unchanged", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "build", "publish", "verify"))
    mode = parser.parse_args().mode
    ROOT.mkdir(parents=True, exist_ok=True)
    {"prepare": prepare, "build": bridge.build, "publish": publish, "verify": verify}[mode]()
