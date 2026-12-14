"""Repair the attached Glacial Ray visual without changing spell 820089 or its shared art."""
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
import argparse
import json
import re
import struct
import subprocess
import sys
from palace_audit import REPO, common

ROOT = Path(r"G:\WoW Stuff\Tools-master\Well_Of_Eternity_Glacial_Ray_20261009")
DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Well_Of_Eternity_Glacial_Ray_20261009")
BASE = "3f4681a1c5"
VISUAL = 939141
MAGI = (939021, 939022, 939023)
SQL = Path("data/sql/updates/pending_db_world/rev_20261010070000_well_magi_dress_flags_zz_custom.sql")
BOSS = Path("src/server/scripts/Custom/WellOfEternity/boss_fta_azshara.cpp")
SOURCES = [BOSS, BOSS.with_name("well_of_eternity_raid.h"), BOSS.with_name("AzsharaRayGeometry.h"),
           SQL, Path("apps/well-of-eternity-palace/ray_revision.py"),
           Path("apps/well-of-eternity-palace/palace_verify.py"),
           Path("apps/well-of-eternity-palace/Ray_Revision.md")]
TABLES = ("Spell", "SpellVisual")


def head():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()


def prepare_table(name, raw, label, kind, target):
    table = common.DBC(name, raw)
    owned = {VISUAL}
    if name == "Spell":
        row = dict(table.rows[820089], ID=VISUAL, DurationIndex=35,
                   Attributes=table.rows[820089]["Attributes"] & ~0x04000000,
                   **{"EffectAura[0]": 4, "EffectAuraPeriod[0]": 0, "EffectTriggerSpell[0]": 0,
                      "SpellVisualID[0]": VISUAL})
        assert VISUAL not in table.rows or table.rows[VISUAL] == row
        if VISUAL not in table.rows:
            table.put(row)
    elif name == "SpellVisual":
        # Keep the reference's channel kit, model attachment, scale, textures, sound, and animation.
        # Only its unrelated precast/state/instant-area effects are omitted on the five hidden carriers.
        row = dict(table.rows[950003], ID=VISUAL, PrecastKit=0, StateKit=0, InstantAreaKit=0)
        assert row["ChannelKit"] == 950008
        assert VISUAL not in table.rows or table.rows[VISUAL] == row
        if VISUAL not in table.rows:
            table.put(row)
    else:
        raise ValueError(name)
    result = table.encode()
    before, after = common.DBC(name, raw), common.DBC(name, result)
    assert all(after.rows[i] == row for i, row in before.rows.items() if i not in owned)
    assert all(after.records[i] == row for i, row in before.records.items() if i not in owned)
    assert after.strings.startswith(before.strings)
    path = ROOT / "DBCs" / (name + "_" + common.sha(result) + ".dbc")
    common.publisher.install_bytes(path, result)
    return dict(label=label, kind=kind, name=name, member="DBFilesClient\\" + name + ".dbc",
                path=str(path), target=str(target), before_sha256=common.sha(raw), sha256=common.sha(result),
                unrelated_records_preserved=True, rows={i: after.rows[i] for i in owned})


def prepare():
    plan, dependencies, protected = [], [], []
    with common.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM mod_dress_npc_outfit WHERE entry IN (939021,939022,939023)")
        outfits = cur.fetchall()
        assert len(outfits) == 3 and all(o["race"] == 4 and o["gender"] == 0 for o in outfits)
        cur.execute("SELECT * FROM creature_template_model WHERE CreatureID IN (939021,939022,939023)")
        models = cur.fetchall()
        assert len(models) == 3 and all(m["CreatureDisplayID"] == 55 for m in models)
        cur.execute("SELECT ID FROM spell_dbc WHERE ID=939141")
        assert not cur.fetchall(), "Private visual is DBC-defined; no duplicate SQL override"
        cur.execute("SELECT entry,unit_flags2 FROM creature_template WHERE entry IN (939021,939022,939023)")
        flags = cur.fetchall()
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as effective:
            raw, source = effective.read("DBFilesClient\\CreatureDisplayInfo.dbc")
            protected.append(dict(label=label, kind="client", path=str(source), sha256=common.sha(raw)))
            for name in TABLES:
                raw, source = effective.read("DBFilesClient\\" + name + ".dbc")
                assert Path(source).name.lower() == "patch-i.mpq"
                plan.append(prepare_table(name, raw, label, "client", root / "Data/Patch-I.mpq"))
            if label != "chromiecraft":
                continue
            def table(name):
                return common.DBC(name, effective.read("DBFilesClient\\" + name + ".dbc")[0])
            kit = table("SpellVisualKit")
            attaches, effects = table("SpellVisualKitModelAttach"), table("SpellVisualEffectName")
            attachments = [r for r in attaches.rows.values() if r["ParentSpellVisualKitID"] == 950008]
            assert len(attachments) == 1 and attachments[0]["AttachmentID"] == 19
            effect = effects.rows[attachments[0]["SpellVisualEffectNameID"]]
            assert effect["ID"] == 950016 and effect["Scale"] == 3.0
            member = effect["FileName"]
            model, source = effective.read(member)
            assert model[:8] == b"MD20\x08\x01\0\0"
            members = [member, member[:-3] + "00.skin"]
            count, offset = struct.unpack_from("<II", model, 80)
            for index in range(count):
                kind, _, size, start = struct.unpack_from("<4I", model, offset + index * 16)
                if kind == 0 and size:
                    members.append(model[start:start + size].decode().strip("\0"))
            for member in sorted(set(members), key=str.lower):
                raw, source = effective.read(member)
                assert raw, (member, "Missing reference visual dependency")
                dependencies.append(dict(member=member, source=str(source), sha256=common.sha(raw)))
            common.save(ROOT / "Reference_Visual.json", dict(spell=820089, visual=950003,
                        kit=kit.rows[950008], attachments=attachments, effect=effect, dependencies=dependencies))
    for label, root in common.SERVERS.items():
        path = root / "Data/dbc/CreatureDisplayInfo.dbc"
        protected.append(dict(label=label, kind="server", path=str(path), sha256=common.digest(path)))
        for name in TABLES:
            path = root / "Data/dbc" / (name + ".dbc")
            plan.append(prepare_table(name, path.read_bytes(), label, "server", path))
    common.save(ROOT / "Plan.json", dict(tables=plan, outfits=outfits, models=models, flags=flags, protected=protected,
                sql=str(REPO / SQL), sql_sha256=common.digest(REPO / SQL)))
    print(f"Prepared {len(plan)} DBC destinations; 820089 and its original visual assets are unchanged", flush=True)


def stage():
    files = []
    for label, root in common.SERVERS.items():
        for relative in SOURCES:
            target = root / "Source/AzerothCore" / relative
            current = target.read_bytes() if target.exists() else None
            result = (REPO / relative).read_bytes()
            old = subprocess.run(["git", "show", BASE + ":" + relative.as_posix()], cwd=REPO,
                                 capture_output=True)
            if old.returncode == 0 and current is not None:
                a = old.stdout.decode("utf-8-sig").replace("\r\n", "\n").splitlines(True)
                b = result.decode().replace("\r\n", "\n").splitlines(True)
                text = current.decode("utf-8-sig").replace("\r\n", "\n")
                for group in SequenceMatcher(a=a, b=b, autojunk=False).get_grouped_opcodes(3):
                    before = "".join(a[group[0][1]:group[-1][2]])
                    after = "".join(b[group[0][3]:group[-1][4]])
                    if text.count(before) == 1:
                        text = text.replace(before, after, 1)
                    else:
                        assert text.count(after) == 1, (target, "Source mirror drift")
                result = text.replace("\n", "\r\n" if b"\r\n" in current else "\n").encode()
            candidate = DELIVERY / "Sources" / label / relative
            common.publisher.install_bytes(candidate, result)
            files.append(dict(path=str(candidate), target=str(target), sha256=common.sha(result),
                              before_sha256=common.sha(current) if current is not None else None))
        target = root / "Data/data/sql/updates/pending_db_world" / SQL.name
        files.append(dict(path=str(REPO / SQL), target=str(target), sha256=common.digest(REPO / SQL),
                          before_sha256=common.digest(target) if target.exists() else None))
    common.save(ROOT / "Source_Plan.json", files)
    share = ROOT / "Share"
    for relative in SOURCES:
        common.copy(REPO / relative, share / "Source/AzerothCore" / relative)
    common.copy(REPO / SQL, share / "Server/Data/data/sql/updates/pending_db_world" / SQL.name)
    for row in common.load(ROOT / "Plan.json")["tables"]:
        if row["label"] == "chromiecraft" and row["kind"] == "client":
            common.copy(row["path"], share / "Client" / row["member"].replace("\\", "/"))
        elif row["label"] == "dinklepack" and row["kind"] == "server":
            common.copy(row["path"], share / "Server/Data/dbc" / (row["name"] + ".dbc"))
    common.copy(REPO / SOURCES[-1], share / "README.md")
    print(f"Staged {len(files)} source/SQL destinations and loose share files", flush=True)


def verify():
    import palace_verify
    palace_verify.ROOT = ROOT
    palace_verify.lint(sql_paths=[REPO / SQL], cpp_paths=[REPO / p for p in SOURCES if p.suffix in (".cpp", ".h")])
    palace_verify.native()
    statements = [s.strip() for s in re.sub(r"(?m)^\s*--.*$", "", (REPO / SQL).read_text()).split(";") if s.strip()]
    with common.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT entry,unit_flags2 FROM creature_template ORDER BY entry")
        before = cur.fetchall()
        cur.execute("CREATE TEMPORARY TABLE `_ray_creature_template` LIKE `creature_template`")
        cur.execute("INSERT INTO `_ray_creature_template` SELECT * FROM `creature_template`")
        cur.execute("SHOW COLUMNS FROM creature_template")
        columns = [r["Field"] for r in cur.fetchall() if r["Field"] != "unit_flags2"]
        comparisons = " OR ".join(f"NOT (a.`{c}` <=> b.`{c}`)" for c in columns)
        for _ in range(2):
            for statement in statements:
                cur.execute(statement.replace("`creature_template`", "`_ray_creature_template`"))
            cur.execute("SELECT a.entry FROM `_ray_creature_template` a JOIN creature_template b USING(entry) WHERE "
                        + comparisons + " OR a.unit_flags2 != IF(a.entry IN (939021,939022,939023),"
                        "b.unit_flags2 | 16,b.unit_flags2)")
            assert not cur.fetchall(), "Migration changed an unrelated value"
            cur.execute("SELECT entry,unit_flags2 FROM _ray_creature_template ORDER BY entry")
            assert cur.fetchall() == [dict(r, unit_flags2=r["unit_flags2"] | 16) if r["entry"] in MAGI
                                     else r for r in before]
        cur.execute("SELECT entry,unit_flags2 FROM creature_template ORDER BY entry")
        assert cur.fetchall() == before, "Fixture mutated the real table"
    tables = common.load(ROOT / "Plan.json")["tables"]
    for row in tables:
        assert common.digest(row["path"]) == row["sha256"] and row["unrelated_records_preserved"]
    def preserved(raw, row):
        after = Path(row["path"]).read_bytes()
        def split(data):
            _, count, _, size, _ = struct.unpack_from("<4s4I", data)
            end = 20 + count * size
            return {struct.unpack_from("<I", data, i)[0]: data[i:i + size]
                    for i in range(20, end, size)}, data[end:]
        original_rows, original_strings = split(raw)
        final_rows, final_strings = split(after)
        assert final_strings.startswith(original_strings)
        assert all(final_rows.get(i) == record for i, record in original_rows.items() if i != VISUAL)
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as effective:
            for row in tables:
                if row["kind"] == "client" and row["label"] == label:
                    preserved(effective.read(row["member"])[0], row)
    for row in tables:
        if row["kind"] == "server":
            preserved(Path(row["target"]).read_bytes(), row)
    common.save(ROOT / "Verification.json", dict(passed=True, native_geometry_and_ticks=True,
        outfit_visibility_gates=True, sql_idempotent_runs=2, unrelated_sql_fields_preserved=True,
        unrelated_dbc_records_byte_exact=True,
        live_tables_unchanged=True, source_hashes={str(p): common.digest(REPO / p) for p in SOURCES},
        in_game_verified=False))
    print("Passed native ray/outfit checks, migration idempotence and unrelated-field preservation", flush=True)


def build():
    sys.path.insert(0, str(REPO / "apps/questie-server-bridge"))
    bridge = common.module("ray_build_bridge", REPO / "apps/questie-server-bridge/deploy.py")
    bridge.ROOT = ROOT
    bridge.build()


def publish():
    plan = common.load(ROOT / "Plan.json")
    checks = common.load(ROOT / "Verification.json")
    assert checks["passed"]
    assert all(common.digest(REPO / p) == digest for p, digest in checks["source_hashes"].items())
    sys.path.insert(0, str(REPO / "apps/questie-server-bridge"))
    bridge = common.module("ray_publish_bridge", REPO / "apps/questie-server-bridge/deploy.py")
    bridge.ROOT = ROOT
    receipt = bridge.ready()
    files = common.load(ROOT / "Source_Plan.json") + [r for r in plan["tables"] if r["kind"] == "server"]
    assert common.digest(REPO / SQL) == plan["sql_sha256"]
    with common.lease("server-publish"), common.lease("server-dbc-write"), common.lease("client-archive-write"):
        common.publisher.closed(("WoW", "WarcraftXLHost", "worldserver"))
        with common.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cur.fetchone()["n"] == 0
        for row in files:
            target = Path(row["target"])
            current = common.digest(target) if target.exists() else None
            assert current in (row["before_sha256"], row["sha256"]), (target, "Changed since preparation")
            assert common.digest(row["path"]) == row["sha256"]
        common.publisher.ROOT = DELIVERY
        common.publisher.save = lambda name, value: common.save(DELIVERY / name, value)
        archives = []
        for label, root in common.CLIENTS.items():
            rows = [r for r in plan["tables"] if r["kind"] == "client" and r["label"] == label]
            archive = root / "Data/Patch-I.mpq"
            with common.Effective(root) as effective:
                for row in rows:
                    assert common.sha(effective.read(row["member"])[0]) in (row["before_sha256"], row["sha256"])
            archives.append(common.publisher.publish_archive(label, archive, rows))
            with common.Effective(root) as effective:
                protected = next(r for r in plan["protected"] if r["kind"] == "client" and r["label"] == label)
                assert common.sha(effective.read("DBFilesClient\\CreatureDisplayInfo.dbc")[0]) == protected["sha256"]
        published = [common.copy(row["path"], row["target"]) for row in files]
        for root in common.SERVERS.values():
            for suffix, product in receipt["products"].items():
                published.append(common.copy(product["path"], root / f"worldserver.{suffix}"))
        common.copy(receipt["products"]["exe"]["path"], ROOT / "Share/Server/worldserver.exe")
        for row in plan["protected"]:
            if row["kind"] == "server":
                assert common.digest(row["path"]) == row["sha256"]
        combined = ROOT.parent / "Well_Of_Eternity_Palace_20261009/Share"
        for source in (ROOT / "Share").rglob("*"):
            if source.is_file():
                relative = source.relative_to(ROOT / "Share")
                if relative == Path("README.md"):
                    relative = Path("Ray_Findings.md")
                published.append(common.copy(source, combined / relative))
        common.save(ROOT / "Published.json", dict(source_head=head(), files=published, archives=archives,
                    protected_creature_displays=plan["protected"],
                    utc=datetime.now(timezone.utc).isoformat(), gameplay_verified=False))
    print("Published client archives, server DBCs/binaries, source mirrors, and forward SQL", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "verify", "stage", "build", "publish"))
    globals()[parser.parse_args().mode]()
