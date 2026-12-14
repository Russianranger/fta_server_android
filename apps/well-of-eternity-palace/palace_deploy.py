"""Publish the reviewed palace files, preserving other source changes and MPQ members."""
from pathlib import Path
from difflib import SequenceMatcher
import argparse
import subprocess
from palace_audit import REPO, ROOT, common
from palace_prepare import RELATIVE, TABLES, CHANGES
from palace_verify import sql_statements

DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Well_Of_Eternity_Palace_20261009")
BOSS = Path("src/server/scripts/Custom/WellOfEternity/boss_fta_azshara.cpp")
DRESS = Path("modules/mod-dress-npc/src/DressNPCMgr.cpp")


def owned():
    return [BOSS, DRESS, RELATIVE, BOSS.with_name("AzsharaRayGeometry.h")] + [
        p.relative_to(REPO) for p in Path(__file__).parent.iterdir() if p.is_file()]


def baseline(relative):
    if relative == BOSS:
        return subprocess.check_output(["git", "show", "58ba4ec0f9:" + relative.as_posix()], cwd=REPO).decode()
    if relative == DRESS:
        text = (REPO / relative).read_text()
        begin = text.index("            // Explicit player-model entries")
        end = text.index("        }", begin)
        return text[:begin] + ("            creatureTemplate->Models.clear();\n"
            "            creatureTemplate->Models.emplace_back(outfit.ModelDisplayId, 1.0f, 1.0f);\n") + text[end:]
    return None


def stage():
    plan = common.load(ROOT / "Plan.json")
    plan["sql_sha256"] = common.digest(REPO / RELATIVE)
    common.save(ROOT / "Plan.json", plan)
    files = []
    for label, root in common.SERVERS.items():
        for relative in owned():
            target = root / "Source/AzerothCore" / relative
            current = target.read_bytes() if target.exists() else None
            result = (REPO / relative).read_bytes()
            old = baseline(relative)
            if old and current is not None:
                old = old.replace("\r\n", "\n").splitlines(True)
                new = (REPO / relative).read_text().splitlines(True)
                text = current.decode("utf-8-sig").replace("\r\n", "\n")
                for group in SequenceMatcher(a=old, b=new, autojunk=False).get_grouped_opcodes(3):
                    before = "".join(old[group[0][1]:group[-1][2]])
                    after = "".join(new[group[0][3]:group[-1][4]])
                    if text.count(before) == 1:
                        text = text.replace(before, after, 1)
                    else:
                        assert text.count(after) == 1, (target, "Unreviewed source drift")
                result = text.replace("\n", "\r\n" if b"\r\n" in current else "\n").encode()
                if current.startswith(b"\xef\xbb\xbf"):
                    result = b"\xef\xbb\xbf" + result
            candidate = DELIVERY / "Sources" / label / relative
            common.publisher.install_bytes(candidate, result)
            files.append(dict(path=str(candidate), target=str(target), sha256=common.sha(result),
                              before_sha256=common.sha(current) if current is not None else None))
        target = root / "Data/data/sql/updates/pending_db_world" / RELATIVE.name
        files.append(dict(path=str(REPO / RELATIVE), target=str(target), sha256=common.digest(REPO / RELATIVE),
                          before_sha256=common.digest(target) if target.exists() else None))
    common.save(ROOT / "Source_Plan.json", files)
    share = ROOT / "Share"
    for relative in owned():
        common.copy(REPO / relative, share / "Source/AzerothCore" / relative)
    common.copy(REPO / RELATIVE, share / "Server/Data/data/sql/updates/pending_db_world" / RELATIVE.name)
    for row in plan["tables"]:
        if row["label"] == "chromiecraft" and row["kind"] == "client":
            common.copy(row["path"], share / "Client" / row["member"].replace("\\", "/"))
        if row["label"] == "dinklepack" and row["kind"] == "server":
            common.copy(row["path"], share / "Server/Data/dbc" / (row["name"] + ".dbc"))
    for row in plan["assets"]:
        common.copy(row["path"], share / "Client" / row["member"].replace("\\", "/"))
    common.copy(Path(__file__).with_name("README.md"), ROOT / "Findings.md")
    common.publisher.install_bytes(share / "README.txt", (
        "Well of Eternity palace repair\n\n"
        "Source/AzerothCore contains the required source changes; rebuild worldserver.\n"
        "Server contains native DBCs and an idempotent world SQL migration.\n"
        "Client contains loose MPQ members: import them with their full relative paths into Patch-I.mpq.\n"
        "Close WoW and worldserver first. These DBCs match this custom deployment; merge owned records\n"
        "when the recipient has divergent DBCs. Apply the SQL and matching server/client changes together.\n"
        "The shared worldserver build (including Questie) is in the Questie_Server_Bridge_20261009 share folder.\n"
        "See Source/AzerothCore/apps/well-of-eternity-palace/README.md for mechanics and testing.\n"
    ).encode())
    print(f"Staged {len(files)} source/SQL destinations and the loose sharing folder", flush=True)


def publish():
    plan = common.load(ROOT / "Plan.json")
    assert common.load(ROOT / "Verification/Results.json")["passed"]
    assert common.digest(REPO / RELATIVE) == plan["sql_sha256"]
    sources = common.load(ROOT / "Source_Plan.json")
    with common.lease("server-publish"), common.lease("server-dbc-write"), common.lease("client-archive-write"):
        common.publisher.closed(("WoW", "WarcraftXLHost", "worldserver"))
        with common.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cur.fetchone()["n"] == 0
        for row in sources + [r for r in plan["tables"] if r["kind"] == "server"]:
            path = Path(row["target"])
            current = common.digest(path) if path.exists() else None
            assert current in (row["before_sha256"], row["sha256"]), (path, "Rebase changed destination")
        for label, root in common.CLIENTS.items():
            with common.Effective(root) as effective:
                for row in [r for r in plan["tables"] if r["label"] == label and r["kind"] == "client"]:
                    assert common.sha(effective.read(row["member"])[0]) in (row["before_sha256"], row["sha256"])
        common.publisher.ROOT = DELIVERY
        common.publisher.save = lambda name, value: common.save(DELIVERY / name, value)
        archives = []
        for label, root in common.CLIENTS.items():
            rows = [r for r in plan["tables"] if r["label"] == label and r["kind"] == "client"]
            archives.append(common.publisher.publish_archive(label, root / "Data/Patch-I.mpq", rows + plan["assets"]))
        files = [common.copy(r["path"], r["target"]) for r in sources +
                 [r for r in plan["tables"] if r["kind"] == "server"]]
        # Worldserver's normal pending updater applies this forward migration once on startup.
        common.save(ROOT / "Published.json", dict(files=files, archives=archives,
            source_head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip(),
            gameplay_verified=False))
    print("Published palace DBCs, native beam, source and pending SQL to all maintained folders", flush=True)


def verify():
    plan = common.load(ROOT / "Plan.json")
    receipt = common.load(ROOT / "Published.json")
    assert all(common.digest(r["path"]) == r["sha256"] for r in receipt["files"])
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as effective:
            for row in [r for r in plan["tables"] if r["label"] == label and r["kind"] == "client"] + plan["assets"]:
                assert common.sha(effective.read(row["member"])[0]) == row["sha256"]
    with common.connect() as conn, conn.cursor() as cur:
        ids = ",".join(str(r["entry"]) for r in plan["outfits"])
        cur.execute(f"SELECT * FROM mod_dress_npc_outfit WHERE entry IN ({ids}) ORDER BY entry")
        assert cur.fetchall() == sorted(plan["outfits"], key=lambda r:r["entry"])
        cur.execute("SELECT * FROM spell_dbc WHERE ID IN (939125,939127) ORDER BY ID")
        spells = cur.fetchall()
        assert spells[0]["EffectAura_1"] == 4 and spells[0]["EffectTriggerSpell_1"] == 0
        assert spells[1]["ImplicitTargetA_2"] == 6 and spells[1]["EffectBasePoints_2"] == 2199
        cur.execute("SELECT * FROM creature_template_model WHERE CreatureID IN (" + ids + ")")
        for row in cur.fetchall():
            expected = plan["scales"][str(row["CreatureID"])]
            assert row["CreatureDisplayID"] == expected["display"]
            assert abs(row["DisplayScale"] - expected["scale"]) < 1e-5
    common.save(ROOT / "Final_Verification.json", dict(passed=True, files=len(receipt["files"]),
        archives=3, outfits=7, gameplay_verified=False))
    print("Verified effective client assets, every published file and live database rows", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("stage", "publish", "verify"))
    {"stage":stage, "publish":publish, "verify":verify}[parser.parse_args().mode]()
