"""Publish the scoped bomb carrier and aspect flight changes without rewriting client archives."""
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
import argparse
import re
import subprocess
import sys

from palace_audit import REPO, common

ROOT = Path(r"G:\WoW Stuff\Tools-master\Well_Of_Eternity_Bomb_Rework_20261010")
BASE = "b2be0a018e006f78f0b73a650713476a63edd766"
BOSS = Path("src/server/scripts/Custom/WellOfEternity/boss_fta_azshara.cpp")
SQL = Path("data/sql/updates/pending_db_world/rev_20261010130000_well_palace_flight_zz_custom.sql")
SOURCES = [BOSS, BOSS.with_name("well_of_eternity_raid.h"),
           BOSS.with_name("instance_fta_well_of_eternity.cpp"), SQL] + [
    Path("apps/well-of-eternity-palace") / name for name in
    ("bomb_rework.py", "bomb_rework_verify.py", "Bomb_Rework.md")]
ASPECTS = (939028, 939029, 939030, 939031)
TABLES = {"creature_template": "entry", "creature_template_model": "CreatureID",
          "creature_template_movement": "CreatureId", "creature_template_addon": "entry"}


def statements():
    return [s.strip() for s in re.sub(r"(?m)^\s*--.*$", "", (REPO / SQL).read_text()).split(";") if s.strip()]


def snapshot(cursor):
    result = {}
    for name, key in TABLES.items():
        cursor.execute(f"SELECT * FROM `{name}` WHERE `{key}` IN (939041,939028,939029,939030,939031)")
        result[name] = sorted(cursor.fetchall(), key=repr)
    cursor.execute("SELECT * FROM spell_dbc WHERE ID IN (939123,939124,939146,920089,920090)")
    result["spell_dbc"] = sorted(cursor.fetchall(), key=repr)
    return result


def stage():
    ROOT.mkdir(parents=True, exist_ok=True)
    with common.connect() as connection, connection.cursor() as cursor:
        before = snapshot(cursor)
        assert not any(r["entry"] == 939041 for r in before["creature_template"])
        assert len(before["creature_template_model"]) == 4
        assert all(r["DisplayScale"] == 1.0 for r in before["creature_template_model"])
        assert not before["creature_template_movement"]
    common.save(ROOT / "Baseline.json", before)
    files = []
    for label, root in common.SERVERS.items():
        for relative in SOURCES:
            target = root / "Source/AzerothCore" / relative
            current = target.read_bytes() if target.exists() else None
            result = (REPO / relative).read_bytes()
            original = subprocess.run(["git", "show", BASE+":"+relative.as_posix()], cwd=REPO,
                                      capture_output=True)
            if original.returncode == 0 and current is not None:
                a = original.stdout.decode("utf-8-sig").replace("\r\n", "\n").splitlines(True)
                b = result.decode().replace("\r\n", "\n").splitlines(True)
                text = current.decode("utf-8-sig").replace("\r\n", "\n")
                if relative == BOSS:
                    text = text.replace("constexpr uint32 BombCount = 0; // Temporary isolation run: "
                                        "restore to 2 after the user's encounter test.",
                                        "constexpr uint32 BombCount = 2;")
                for group in SequenceMatcher(a=a, b=b, autojunk=False).get_grouped_opcodes(3):
                    old = "".join(a[group[0][1]:group[-1][2]])
                    new = "".join(b[group[0][3]:group[-1][4]])
                    if text.count(old) == 1:
                        text = text.replace(old, new, 1)
                    else:
                        assert text.count(new) == 1, (target, "Source mirror drift")
                result = text.replace("\n", "\r\n" if b"\r\n" in current else "\n").encode()
            candidate = ROOT / "Staged" / label / relative
            common.publisher.install_bytes(candidate, result)
            files.append(dict(path=str(candidate), target=str(target), sha256=common.sha(result),
                              before_sha256=common.sha(current) if current is not None else None))
        target = root / "Data/data/sql/updates/pending_db_world" / SQL.name
        files.append(dict(path=str(REPO / SQL), target=str(target), sha256=common.digest(REPO / SQL),
                          before_sha256=common.digest(target) if target.exists() else None))
    common.save(ROOT / "Source_Plan.json", files)
    for relative in SOURCES:
        common.copy(REPO / relative, ROOT / "Share/Source/AzerothCore" / relative)
    common.copy(REPO / SQL, ROOT / "Share/Server/Data/data/sql/updates/pending_db_world" / SQL.name)
    common.copy(REPO / SOURCES[-1], ROOT / "Share/README.md")
    print(f"Staged {len(files)} source/SQL destinations; preserved unrelated mirror changes", flush=True)


def bridge():
    sys.path.insert(0, str(REPO / "apps/questie-server-bridge"))
    module = common.module("bomb_rework_build", REPO / "apps/questie-server-bridge/deploy.py")
    module.ROOT = ROOT
    return module


def publish():
    verification = common.load(ROOT / "Verification.json")
    assert verification["passed"]
    assert all(common.digest(REPO / p) == value for p, value in verification["source_hashes"].items())
    build = bridge().ready()
    files = common.load(ROOT / "Source_Plan.json")
    with common.lease("server-publish"):
        common.publisher.closed(("worldserver",))
        for row in files:
            target = Path(row["target"])
            digest = common.digest(target) if target.exists() else None
            assert digest in (row["before_sha256"], row["sha256"]), (target, "Changed since staging")
            assert common.digest(row["path"]) == row["sha256"]
        with common.connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0
            assert snapshot(cursor) == common.load(ROOT / "Baseline.json"), "Live database drift"
            for command in statements():
                cursor.execute(command)
            connection.commit()
            common.save(ROOT / "Database_After.json", snapshot(cursor))
        installed = [common.copy(row["path"], row["target"]) for row in files]
        for root in common.SERVERS.values():
            for extension, row in build["products"].items():
                installed.append(common.copy(row["path"], root / f"worldserver.{extension}"))
        installed.append(common.copy(build["products"]["exe"]["path"], ROOT / "Share/Server/worldserver.exe"))
        combined = ROOT.parent / "Well_Of_Eternity_Palace_20261009/Share"
        for source in (ROOT / "Share").rglob("*"):
            if source.is_file():
                relative = source.relative_to(ROOT / "Share")
                if relative == Path("README.md"):
                    relative = Path("Bomb_Rework.md")
                installed.append(common.copy(source, combined / relative))
        common.save(ROOT / "Published.json", dict(files=installed, client_changes=False,
            commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip(),
            utc=datetime.now(timezone.utc).isoformat(), gameplay_verified=False))
    print("Published three server deployments, source mirrors, forward SQL and loose shares", flush=True)


def verify_installed():
    installed = common.load(ROOT / "Published.json")
    assert all(common.digest(r["path"]) == r["sha256"] for r in installed["files"])
    with common.connect() as connection, connection.cursor() as cursor:
        actual = snapshot(cursor)
    assert actual == common.load(ROOT / "Database_After.json")
    assert actual["spell_dbc"] == common.load(ROOT / "Baseline.json")["spell_dbc"]
    assert next(r for r in actual["creature_template_model"] if r["CreatureID"] == 939041)["CreatureDisplayID"] == 11686
    assert all(abs(r["DisplayScale"]-0.8) < 1e-6 for r in actual["creature_template_model"]
               if r["CreatureID"] in ASPECTS)
    assert len(actual["creature_template_movement"]) == 5
    assert all(r["Flight"] == 1 and r["Ground"] == 0 for r in actual["creature_template_movement"])
    common.save(ROOT / "Final_Verification.json", dict(passed=True, files=len(installed["files"]),
        live_sql=True, data_defined_damage_preserved=True, in_game_verified=False))
    print("Installed file hashes, carrier data, aspect scales/flight and unchanged spell overrides verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("stage", "build", "publish", "verify-installed"))
    mode = parser.parse_args().mode
    {"stage": stage, "build": lambda: bridge().build(), "publish": publish,
     "verify-installed": verify_installed}[mode]()
