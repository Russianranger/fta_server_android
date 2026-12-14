"""Prepare and publish scoped palace repairs from current data and original native art."""
from contextlib import ExitStack
from pathlib import Path
import argparse
import io
import re
import struct
import sys

from PIL import Image
from palace_audit import REPO, common
import ray_revision as delivery
from native_io import Archive

ROOT = Path(r"G:\WoW Stuff\Tools-master\Well_Of_Eternity_Palace_Stability_20261009")
SQL = Path("data/sql/updates/pending_db_world/rev_20261010100000_well_palace_stability_zz_custom.sql")
BOSS = Path("src/server/scripts/Custom/WellOfEternity/boss_fta_azshara.cpp")
MODEL_ID = 939142
HELM = r"Item\ObjectComponents\Head\helm_cloth_pvpmage_c_02_nim.m2"
PRIVATE = "Spells\\FTAWellOfEternity\\ArcaneBomb\\"
TABLES = ("Spell", "CreatureModelData", "CreatureDisplayInfo", "SpellVisualKit", "SpellVisualEffectName")
DAMAGE = {939117: 1680, 939118: 1680, 939119: 4500, 939120: 4500, 939121: 3000,
          939122: 3300, 939123: 6750, 939132: 1920}
SPLASH = {939144: (939101, "Firebomb"), 939145: (939102, "Blades of Ice")}
SOURCES = [BOSS, BOSS.with_name("well_of_eternity_raid.h"), SQL] + [
    Path("apps/well-of-eternity-palace") / p for p in
    ("palace_stability.py", "palace_stability_verify.py", "Palace_Stability.md")]
delivery.ROOT = ROOT
delivery.DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Well_Of_Eternity_Palace_Stability_20261009")
delivery.BASE = "d54312cb81a0abf7e5d96a740f4a0183fddb5abf"
delivery.SQL, delivery.SOURCES = SQL, SOURCES


def asset(member, raw, **proof):
    path = ROOT / "Loose" / member
    common.publisher.install_bytes(path, raw)
    return dict(member=member, path=str(path), sha256=common.sha(raw), **proof)


def textures(raw):
    count, start = struct.unpack_from("<II", raw, 80)
    return [dict(index=i, type=t, flags=f, filename=raw[p:p+n].rstrip(b"\0").decode())
            for i in range(count) for t, f, n, p in [struct.unpack_from("<4I", raw, start+i*16)]]


def bind(raw, bindings, empty=False):
    assert raw[:8] == b"MD20\x08\x01\0\0"
    output, allowed = bytearray(raw), set()
    rows = textures(raw)
    start = struct.unpack_from("<I", raw, 84)[0]
    for index, member in bindings.items():
        assert rows[index]["type"] == 0
        if empty:
            assert not rows[index]["filename"]
        pos = start+index*16+8
        encoded = member.encode()+b"\0"
        struct.pack_into("<II", output, pos, len(encoded), len(output))
        output.extend(encoded)
        allowed.update(range(pos, pos+8))
    assert all(a == b or i in allowed for i, (a, b) in enumerate(zip(raw, output)))
    return bytes(output), sorted(allowed)


def blp_proof(raw):
    """Decode every original mip. BLP2 alpha encoding 7 is DXT5, not BC7."""
    assert raw[:4] == b"BLP2"
    width, height = struct.unpack_from("<II", raw, 12)
    offsets, sizes = struct.unpack_from("<16I", raw, 20), struct.unpack_from("<16I", raw, 84)
    proof = []
    for level, (offset, size) in enumerate(zip(offsets, sizes)):
        if not size:
            assert not any(sizes[level:])
            break
        w, h = max(1, width >> level), max(1, height >> level)
        assert offset >= 148 and offset+size <= len(raw)
        candidate = bytearray(raw)
        struct.pack_into("<II", candidate, 12, w, h)
        struct.pack_into("<16I", candidate, 20, offset, *([0]*15))
        struct.pack_into("<16I", candidate, 84, size, *([0]*15))
        image = Image.open(io.BytesIO(candidate)).convert("RGBA")
        assert image.size == (w, h)
        proof.append(dict(level=level, width=w, height=h,
                          alpha_sha256=common.sha(image.getchannel("A").tobytes())))
    assert proof
    return proof


def prepare_assets():
    assets, proof = {}, []
    with ExitStack() as stack:
        effective = stack.enter_context(common.Effective(common.CLIENTS["chromiecraft"]))
        stock_names = {"patch.mpq", "patch-2.mpq", "patch-3.mpq", "lichking.mpq", "expansion.mpq",
                       "common-2.mpq", "common.mpq"}
        stock = [(p, a) for p, a in effective.archives if p.name.lower() in stock_names]
        locale = common.CLIENTS["chromiecraft"] / "Data/enUS/locale-enUS.MPQ"
        stock.append((locale, stack.enter_context(Archive(locale))))

        def read(member):
            for path, archive in stock:
                if archive.has(member):
                    return archive.read(member), str(path)
            raise AssertionError("Missing original Wrath dependency: " + member)

        for source, name in ((r"Spells\ArcaneBomb_Missle.m2", "Sphere.m2"),
                             (r"Spells\ArcaneExplosion_Impact_Chest.m2", "Impact.m2")):
            raw, archive = read(source)
            bindings, dependencies = {}, []
            for row in textures(raw):
                assert row["type"] == 0 and row["filename"]
                texture, texture_archive = read(row["filename"])
                member = PRIVATE + common.sha(texture)[:20] + ".blp"
                assets[member] = asset(member, texture, source=row["filename"], archive=texture_archive,
                                       alpha_mips=blp_proof(texture), original_bytes_exact=True)
                bindings[row["index"]] = member
                dependencies.append(member)
            # Native spell models contain no external geometry/recursive emitters or animation sidecars.
            count, start = struct.unpack_from("<II", raw, 296)
            assert start+count*476 <= len(raw)
            for i in range(count):
                for offset in (24, 32):
                    length, pos = struct.unpack_from("<II", raw, start+i*476+offset)
                    assert pos+length <= len(raw) and not raw[pos:pos+length].rstrip(b"\0")
            sequences, offset = struct.unpack_from("<II", raw, 28)
            for i in range(sequences):
                flags = struct.unpack_from("<I", raw, offset+i*64+12)[0]
                assert flags & 0x20, (source, "External animation requires explicit packaging")
            final, spans = bind(raw, bindings)
            member = PRIVATE+name
            assets[member] = asset(member, final, source=source, archive=archive,
                source_sha256=common.sha(raw), only_texture_filename_spans=spans,
                dependencies=dependencies, geometry_particles_animation_alpha_exact=True)
            for view in range(struct.unpack_from("<I", raw, 68)[0]):
                skin, skin_archive = read(source[:-3]+f"{view:02}.skin")
                member = PRIVATE+name[:-3]+f"{view:02}.skin"
                assets[member] = asset(member, skin, source=source[:-3]+f"{view:02}.skin",
                                       archive=skin_archive, original_bytes_exact=True)
            proof.append(dict(source=source, archive=archive, sha256=common.sha(raw), particles=count))

        reference = common.load(ROOT / "Reference/Helmet_Textures.json")
        bindings = {r["index"]: r["filename"] for r in reference if r["type"] == 0}
        raw, archive = effective.read(HELM)
        final, spans = bind(raw, bindings, empty=True)
        assets[HELM] = asset(HELM, final, before_sha256=common.sha(raw), archive=archive,
            only_texture_filename_spans=spans, bindings=bindings,
            geometry_particles_animation_alpha_exact=True)
        skin_member = HELM[:-3]+"00.skin"
        skin, archive = effective.read(skin_member)
        assets[skin_member] = asset(skin_member, skin, before_sha256=common.sha(skin), archive=archive,
                                   original_bytes_exact=True)
        for member in bindings.values():
            texture, archive = effective.read(member)
            original = (ROOT / "Reference" / member).read_bytes()
            assert texture == original, (member, "Review changed family texture")
            # Include exact dependencies for loose sharing; no global texture edits.
            assets[member] = asset(member, texture, before_sha256=common.sha(texture), archive=archive,
                                   alpha_mips=blp_proof(texture), original_bytes_exact=True)
    common.save(ROOT / "Asset_Proof.json", proof)
    return list(assets.values())


def table(name, raw, label, kind, target):
    before = common.DBC(name, raw)
    out = common.DBC(name, raw)
    owned = set()
    if name == "Spell":
        for identity, damage in DAMAGE.items():
            row = before.rows[identity]
            assert row["Effect[0]"] == 2 and row["EffectDieSides[0]"] == 1
            changes = {"EffectBasePoints[0]": damage-1}
            if identity == 939123:
                changes["SpellVisualID[0]"] = MODEL_ID
            out.put(dict(row, **changes))
        for identity, (source, title) in SPLASH.items():
            assert identity not in before.rows
            row = dict(before.rows[source], ID=identity,
                       **{"EffectBasePoints[0]": 4499, "Name_Lang[0]": title})
            assert row["Effect[0]"] == 2 and row["ImplicitTargetA[0]"] == 6
            out.put(row)
        owned = set(DAMAGE) | set(SPLASH)
    elif name == "CreatureModelData":
        assert MODEL_ID not in before.rows
        out.put(dict(before.rows[950094], ID=MODEL_ID, ModelName=PRIVATE+"Sphere.m2"))
        owned = {MODEL_ID}
    elif name == "CreatureDisplayInfo":
        assert MODEL_ID not in before.rows
        out.put(dict(before.rows[950094], ID=MODEL_ID, ModelID=MODEL_ID))
        owned = {MODEL_ID}
    elif name == "SpellVisualKit":
        assert MODEL_ID not in before.rows
        row = dict(before.rows[1005], ID=MODEL_ID, ChestEffect=MODEL_ID)
        assert before.rows[1005]["ChestEffect"] == 735
        out.put(row)
        owned = {MODEL_ID}
    elif name == "SpellVisualEffectName":
        assert MODEL_ID not in before.rows
        out.put(dict(before.rows[735], ID=MODEL_ID, Name="Palace native Arcane Bomb impact",
                     FileName=PRIVATE+"Impact.mdx"))
        owned = {MODEL_ID}
    elif name == "SpellVisual":
        assert MODEL_ID not in before.rows
        row = dict(before.rows[939103], ID=MODEL_ID, ImpactKit=MODEL_ID, TargetImpactKit=0)
        out.put(row)
        owned = {MODEL_ID}
    else:
        raise ValueError(name)
    result = out.encode()
    after = common.DBC(name, result)
    assert all(after.records[i] == record for i, record in before.records.items() if i not in owned)
    assert after.strings.startswith(before.strings)
    path = ROOT / "DBCs" / (name+"_"+common.sha(result)+".dbc")
    common.publisher.install_bytes(path, result)
    return dict(name=name, label=label, kind=kind, member="DBFilesClient\\"+name+".dbc", path=str(path),
                target=str(target), before_sha256=common.sha(raw), sha256=common.sha(result),
                owned_ids=sorted(owned), rows={i: after.rows[i] for i in owned})


def prepare():
    ROOT.mkdir(parents=True, exist_ok=True)
    tables, protected = [], []
    assets = prepare_assets()
    with common.connect() as connection, connection.cursor() as cursor:
        database = {}
        for name, where in {"creature_template": "entry IN (939021,939022,939023,939027,939036)",
                            "creature_template_model": "CreatureID IN (939021,939022,939023,939027,939036)",
                            "creature_model_info": "DisplayID IN (950094,939142)",
                            "spell_dbc": "ID IN ("+",".join(map(str, DAMAGE))+",939144,939145)"}.items():
            cursor.execute(f"SELECT * FROM {name} WHERE {where}")
            database[name] = cursor.fetchall()
        assert {r["ID"] for r in database["spell_dbc"]} == set(DAMAGE), "Override provenance changed"
        common.save(ROOT / "Data_Baseline.json", database)
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as effective:
            for name in TABLES+("SpellVisual",):
                raw, source = effective.read("DBFilesClient\\"+name+".dbc")
                assert Path(source).name.lower() == "patch-i.mpq"
                tables.append(table(name, raw, label, "client", root / "Data/Patch-I.mpq"))
            raw, source = effective.read(HELM)
            if raw is None:
                assert label == "ashes_updates", "Missing helmet in complete client"
            else:
                assert common.sha(raw) == next(a["before_sha256"] for a in assets if a["member"] == HELM)
                protected.append(dict(label=label, member=HELM[:-3]+"00.skin",
                                      sha256=common.sha(effective.read(HELM[:-3]+"00.skin")[0])))
    for label, root in common.SERVERS.items():
        for name in TABLES+("SpellVisual",):
            path = root / "Data/dbc" / (name+".dbc")
            tables.append(table(name, path.read_bytes(), label, "server", path))
    common.save(ROOT / "Plan.json", dict(tables=tables, assets=assets, protected=protected,
                sql=str(REPO / SQL), sql_sha256=common.digest(REPO / SQL)))
    print(f"Prepared {len(tables)} native DBC destinations and {len(assets)} scoped assets", flush=True)


def stage():
    delivery.stage()
    for row in common.load(ROOT / "Plan.json")["assets"]:
        common.copy(row["path"], ROOT / "Share/Client" / row["member"])
    common.copy(REPO / SOURCES[-1], ROOT / "Findings.md")
    common.copy(REPO / SOURCES[-1], ROOT / "Share/README.md")


def publish():
    import subprocess
    plan = common.load(ROOT / "Plan.json")
    checks = common.load(ROOT / "Verification.json")
    assert checks["passed"]
    assert all(common.digest(REPO / p) == digest for p, digest in checks["source_hashes"].items())
    sys.path.insert(0, str(REPO / "apps/questie-server-bridge"))
    bridge = common.module("palace_stability_build", REPO / "apps/questie-server-bridge/deploy.py")
    bridge.ROOT = ROOT
    receipt = bridge.ready()
    files = common.load(ROOT / "Source_Plan.json") + [r for r in plan["tables"] if r["kind"] == "server"]
    with common.lease("server-publish"), common.lease("server-dbc-write"), common.lease("client-archive-write"):
        common.publisher.closed(("WoW", "WarcraftXLHost", "worldserver"))
        with common.connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0
        for row in files:
            target = Path(row["target"])
            current = common.digest(target) if target.exists() else None
            assert current in (row["before_sha256"], row["sha256"]), (target, "Rebase changed destination")
        # Check every destination before changing the first archive.
        for label, root in common.CLIENTS.items():
            dbc = [r for r in plan["tables"] if r["kind"] == "client" and r["label"] == label]
            with common.Effective(root) as effective:
                for row in dbc+plan["assets"]:
                    current = effective.read(row["member"])[0]
                    if current is None:
                        assert "before_sha256" not in row or label == "ashes_updates"
                    else:
                        assert common.sha(current) in (row.get("before_sha256"), row["sha256"])
        common.publisher.ROOT = delivery.DELIVERY
        common.publisher.save = lambda name, value: common.save(delivery.DELIVERY / name, value)
        archives = []
        for label, root in common.CLIENTS.items():
            dbc = [r for r in plan["tables"] if r["kind"] == "client" and r["label"] == label]
            art = plan["assets"]
            with common.Effective(root) as effective:
                for row in dbc+[r for r in art if "before_sha256" in r]:
                    current = effective.read(row["member"])[0]
                    if current is None:
                        assert label == "ashes_updates" and row in art
                    else:
                        assert common.sha(current) in (row["before_sha256"], row["sha256"])
            archives.append(common.publisher.publish_archive(label+"_dbc", root / "Data/Patch-I.mpq", dbc))
            archives.append(common.publisher.publish_archive(label+"_art", root / "Data/patch-ZB.mpq", art))
        installed = [common.copy(r["path"], r["target"]) for r in files]
        for root in common.SERVERS.values():
            for suffix, product in receipt["products"].items():
                installed.append(common.copy(product["path"], root / ("worldserver."+suffix)))
        common.copy(receipt["products"]["exe"]["path"], ROOT / "Share/Server/worldserver.exe")
        combined = ROOT.parent / "Well_Of_Eternity_Palace_20261009/Share"
        for source in (ROOT / "Share").rglob("*"):
            if source.is_file():
                relative = source.relative_to(ROOT / "Share")
                if relative == Path("README.md"):
                    relative = Path("Palace_Stability.md")
                installed.append(common.copy(source, combined / relative))
        caches = []
        for label, root in common.CLIENTS.items():
            cache = root / "Cache/WDB/enUS/creaturecache.wdb"
            if cache.is_file():
                cache.resolve().relative_to(root.resolve())
                caches.append(dict(label=label, path=str(cache), bytes=cache.stat().st_size))
                cache.unlink()
        common.save(ROOT / "Published.json", dict(files=installed, archives=archives,
            cleared_regenerable_creature_caches=caches,
            source_head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip(),
            gameplay_verified=False))
    print("Published six client archives, three server deployments, source mirrors and loose share", flush=True)


def verify_installed():
    plan = common.load(ROOT / "Plan.json")
    receipt = common.load(ROOT / "Published.json")
    assert all(common.digest(row["path"]) == row["sha256"] for row in receipt["files"])
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as effective:
            rows = [r for r in plan["tables"] if r["kind"] == "client" and r["label"] == label]
            for row in rows+plan["assets"]:
                assert common.sha(effective.read(row["member"])[0]) == row["sha256"]
            for row in plan["protected"]:
                if row["label"] == label:
                    assert common.sha(effective.read(row["member"])[0]) == row["sha256"]
    with common.connect() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT entry,HealthModifier,DamageModifier,type_flags FROM creature_template "
                       "WHERE entry IN (939021,939022,939023,939027,939036)")
        stats = cursor.fetchall()
        for row in stats:
            if row["entry"] in (939021, 939022, 939023):
                assert abs(row["HealthModifier"]-87.108) < 1e-5 and row["DamageModifier"] == 6
            else:
                assert row["type_flags"] & 0x40100000 == 0x40100000
        cursor.execute("SELECT CreatureDisplayID FROM creature_template_model WHERE CreatureID=939036 AND Idx=0")
        assert cursor.fetchone()["CreatureDisplayID"] == MODEL_ID
        cursor.execute("SELECT * FROM spell_dbc WHERE ID IN ("+",".join(map(str, DAMAGE))+",939144,939145)")
        overrides = cursor.fetchall()
        assert {r["ID"] for r in overrides} == set(DAMAGE)
        for row in overrides:
            assert row["EffectBasePoints_1"]+1 == DAMAGE[row["ID"]]
            if row["ID"] == 939123:
                assert row["SpellVisualID_1"] == MODEL_ID
        cursor.execute("SELECT ID FROM spell_dbc WHERE ID IN (820089,920089,920090,939125,939126,939127,939141)")
        assert not cursor.fetchall()
    common.save(ROOT / "Final_Verification.json", dict(passed=True, files=len(receipt["files"]),
        archives=6, live_stats=stats, no_new_spell_overrides=True, original_helm_skin_preserved=True,
        in_game_verified=False))
    print("Verified every installed file, effective archive member and live SQL change", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "stage", "build", "publish", "verify-installed"))
    mode = parser.parse_args().mode
    {"prepare": prepare, "stage": stage, "build": delivery.build, "publish": publish,
     "verify-installed": verify_installed}[mode]()
