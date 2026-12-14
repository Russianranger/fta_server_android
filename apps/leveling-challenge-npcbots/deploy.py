"""Build and publish the selected leveling-challenge NPCBot restrictions."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import importlib.util
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/questie-server-bridge"))
spec = importlib.util.spec_from_file_location("challenge_bridge_deploy", REPO / "apps/questie-server-bridge/deploy.py")
bridge_deploy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge_deploy)

common = bridge_deploy.common
ROOT = Path(r"G:\WoW Stuff\Tools-master\Leveling_Challenge_NPCBots_20261009")
DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Leveling_Challenge_NPCBots_20261009")
BASE = "8f540085f4b0f1e98978f3e779998ffeb766279f"
LUA = Path("src/server/scripts/Custom/leveling_oaths/lua_scripts/zone_selector_ui.lua")
SOURCES = [Path(p) for p in (
    "src/server/game/Challenges/LevelingChallengeRules.h",
    "src/server/game/Challenges/LevelingChallengeMgr.h",
    "src/server/game/Challenges/LevelingChallengeMgr.cpp",
    "src/server/game/AI/NpcBots/bot_ai.cpp",
    "src/server/game/AI/NpcBots/botcommands.cpp",
    "src/server/game/AI/NpcBots/botdatamgr.h",
    "src/server/game/AI/NpcBots/botdatamgr.cpp",
    "src/server/game/AI/NpcBots/botmgr.h",
    "src/server/game/AI/NpcBots/botmgr.cpp",
    "src/test/server/game/Challenges/LevelingChallengeRulesTest.cpp",
)] + [LUA]
bridge_deploy.ROOT = ROOT
bridge_deploy.DELIVERY = DELIVERY
bridge_deploy.BASE = BASE
bridge_deploy.CORE = SOURCES
bridge_deploy.owned = lambda: SOURCES + sorted(
    p.relative_to(REPO) for p in Path(__file__).parent.iterdir() if p.is_file())


def audit_database():
    with common.connect() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT c.guid,c.level,l.data FROM acore_characters.character_leveling_challenges l "
                       "JOIN acore_characters.characters c ON c.guid=l.guid")
        states = cursor.fetchall()
        cursor.execute("SELECT entry,owner,shared_owners FROM acore_characters.characters_npcbot "
                       "WHERE owner<>0 OR shared_owners<>''")
        bots = cursor.fetchall()
        cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
        online = cursor.fetchone()["n"]
    restricted = {}
    for row in states:
        fields = row["data"].split()
        assert fields[0] == "1", "Unknown challenge record format"
        active = int(fields[1])
        if active & 21 or (row["level"] >= 17 and active & 32):
            restricted[row["guid"]] = dict(level=row["level"], active=active)
    affected = []
    for row in bots:
        shared = {int(x) for x in (row["shared_owners"] or "").split()}
        if row["owner"] in restricted or shared.intersection(restricted):
            affected.append(row)
    result = dict(utc=datetime.now(timezone.utc).isoformat(), online=online,
                  challenge_characters=len(states), restricted_characters=restricted,
                  affected_hires=affected, database_changed=False)
    common.save(ROOT / "Database_Audit.json", result)
    print(f"Read-only DB audit: {len(restricted)} restricted characters, "
          f"{len(affected)} affected hires, {online} online", flush=True)


def stage():
    ROOT.mkdir(parents=True, exist_ok=True)
    bridge_deploy.stage_sources()
    plan = []
    for label, root in common.SERVERS.items():
        target = root / "lua_scripts/zone_selector_ui.lua"
        current = target.read_bytes()
        before = subprocess.check_output(["git", "show", f"{BASE}:{LUA.as_posix()}"], cwd=REPO)
        after = (REPO / LUA).read_bytes()
        normalize = lambda data: data.decode("utf-8-sig").replace("\r\n", "\n")
        assert normalize(current) in (normalize(before), normalize(after)), (label, "Unreviewed live Lua drift")
        candidate = DELIVERY / "Lua_Candidates" / label / target.name
        common.publisher.install_bytes(candidate, after)
        plan.append(dict(source=str(candidate), destination=str(target), before=common.sha(current),
                         sha256=common.sha(after)))
    common.save(ROOT / "Lua_Plan.json", plan)


def publish():
    receipt = bridge_deploy.ready()
    assert common.load(ROOT / "Verification/Results.json")["passed"]
    with common.lease("server-publish"):
        common.publisher.closed(("worldserver",))
        with common.connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0, "Players must log out before deployment"
        files = bridge_deploy.install_plan(common.load(ROOT / "Source_Plan.json"))
        files += bridge_deploy.install_plan(common.load(ROOT / "Lua_Plan.json"))
        for root in common.SERVERS.values():
            for suffix, product in receipt["products"].items():
                files.append(common.copy(product["path"], root / f"worldserver.{suffix}"))
        share = ROOT / "Share"
        common.copy(receipt["products"]["exe"]["path"], share / "Server/worldserver.exe")
        common.copy(REPO / LUA, share / "Server/lua_scripts/zone_selector_ui.lua")
        for relative in bridge_deploy.owned():
            common.copy(REPO / relative, share / "Source/AzerothCore" / relative)
        common.copy(Path(__file__).with_name("README.md"), share / "README.md")
        common.save(ROOT / "Published.json", dict(source_head=receipt["source_head"], files=files,
                    utc=datetime.now(timezone.utc).isoformat(), gameplay_verified=False))
    verify()


def verify():
    rows = common.load(ROOT / "Published.json")["files"]
    assert all(common.digest(row["path"]) == row["sha256"] for row in rows)
    print(f"Verified {len(rows)} deployed files across all three server roots", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("audit", "stage", "build", "publish", "verify"))
    mode = parser.parse_args().mode
    ROOT.mkdir(parents=True, exist_ok=True)
    {"audit": audit_database, "stage": stage, "build": bridge_deploy.build,
     "publish": publish, "verify": verify}[mode]()
