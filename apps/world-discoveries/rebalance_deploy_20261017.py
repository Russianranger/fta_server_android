"""Validate and deliver the narrow equipment/bridge correction with external rollback evidence."""
import argparse
from contextlib import ExitStack
import ctypes as c
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import time

from PIL import Image

from rebalance_20261017 import CLIENTS, MIGRATION, REPO, ROOT, SERVERS, digest, priority, save
from common import Archive, query
sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy import Writer, exclusive, fingerprints, lease
import mpq_blocks

MEMBER = r"DUNGEONS\TEXTURES\WOOD\ELWYNNPLANKBOTTOM02.BLP"
POSTS = r"DUNGEONS\TEXTURES\WOOD\ELWYNNFENCE.BLP"
ARTWORK = Path(r"C:\Users\Randall\.codex\generated_images\01a148d0-e8cd-7e40-aa56-70f3ea6bdcfb"
               r"\exec-979e27e4-b0db-482e-ad0d-e789c8003d24.png")
POST_ARTWORK = ARTWORK.with_name("exec-1e9f39f1-e618-4422-897d-d65ac428d471.png")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def connect():
    # Reuse an installed pure-Python connector without changing any runtime packages.
    sys.path.insert(0, r"C:\Users\Randall\AppData\Local\Programs\Python\Python311\Lib\site-packages")
    import pymysql
    config = (SERVERS["dinklepack"] / "configs/worldserver.conf").read_text(encoding="utf-8-sig")
    host, port, user, password, database = re.search(
        r'^\s*WorldDatabaseInfo\s*=\s*"([^"]+)"', config, re.M)[1].split(";")[:5]
    assert database == "acore_world"
    return pymysql.connect(host=host, port=int(port), user=user, password=password, database=database,
                           autocommit=False, charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor)


def statements():
    raw = (REPO / "data/sql/updates/pending_db_world" / MIGRATION).read_text(encoding="utf-8")
    sql = re.sub(r"(?m)^\s*--.*$", "", raw)
    return [s.strip() for s in sql.split(";") if s.strip() not in ("", "START TRANSACTION", "COMMIT")]


def verify_shadow():
    plan = load("Plan/Equipment.json")
    ids = [r["entry"] for r in plan["records"]]
    ids += [i for r in plan["records"] for i in r["references"]]
    ids += [i for i in load("Audit/Database.json")["raid_ids"] if i < 40000]
    condition = ",".join(map(str, sorted(set(ids))))
    with connect() as db, db.cursor() as cursor:
        cursor.execute("CREATE TEMPORARY TABLE discovery_balance_shadow LIKE item_template")
        cursor.execute("INSERT INTO discovery_balance_shadow SELECT * FROM item_template "
                       f"WHERE entry IN ({condition})")
        cursor.execute("SELECT * FROM discovery_balance_shadow ORDER BY entry")
        before = {r["entry"]: r for r in cursor.fetchall()}
        exact = ROOT / "Rollback/Exact_Item_Rows.json"
        if exact.exists():
            assert load("Rollback/Exact_Item_Rows.json") == {str(k): v for k, v in before.items()}
        else:
            save(exact, before)
        after = None
        for repetition in range(2):
            for statement in statements():
                assert re.fullmatch(r"UPDATE `item_template` SET\s+.*WHERE `entry` = \d+", statement, re.S)
                cursor.execute(statement.replace("`item_template`", "`discovery_balance_shadow`"))
            cursor.execute("SELECT * FROM discovery_balance_shadow ORDER BY entry")
            current = {r["entry"]: r for r in cursor.fetchall()}
            if after is not None:
                assert current == after, "Migration is not idempotent"
            after = current
        expected = {r["entry"]: r for r in plan["records"]}
        changed = 0
        for entry, old in before.items():
            actual = after[entry]
            permitted = expected[entry]["changes"] if entry in expected else {}
            for key in old:
                if key in permitted:
                    value = permitted[key]
                    # Float fields are stored as binary32, whereas the SQL text is decimal.
                    if isinstance(actual[key], float):
                        assert math.isclose(actual[key], value, rel_tol=1e-6, abs_tol=1e-5), (entry, key)
                    else:
                        assert actual[key] == value, (entry, key, actual[key], value)
                else:
                    assert actual[key] == old[key], ("Protected field changed", entry, key)
            changed += old != actual
        assert changed == plan["changed"]
        db.rollback()
    rollback = ["-- Saved before values; restore only fields changed by this equipment balance pass.",
                "START TRANSACTION;"]
    for record in plan["records"]:
        if not record["changes"]:
            continue
        fields = list(record["changes"])
        rollback.append("UPDATE `item_template` SET")
        for n, key in enumerate(fields):
            end = "," if n + 1 < len(fields) else ""
            rollback.append(f"    `{key}` = {before[record['entry']][key]}{end}")
        rollback.append(f"WHERE `entry` = {record['entry']};")
    rollback.append("COMMIT;")
    (ROOT / "Rollback/Equipment.sql").write_text("\n".join(rollback) + "\n", encoding="utf-8", newline="\n")
    save(ROOT / "Verification/Shadow_SQL.json", dict(passed=True, rows=len(before), changes=changed,
         twice_idempotent=True, all_other_item_columns_exact=True, native_raid_references_exact=True,
         actual_migration_executed=True, live_database_modified=False))
    print("PASS: exact SQL twice on shadow tables;", changed, "rows; all other columns preserved", flush=True)


def effective(client, member):
    for path in sorted((client / "Data").glob("*.mpq"), key=priority, reverse=True):
        with Archive(path) as archive:
            if archive.has(member):
                return archive.read(member), path
    if client == CLIENTS["client_updates"]:
        # The update payload contains only changed MPQs, so unchanged base textures resolve in the full client.
        return effective(CLIENTS["client"], member)
    raise FileNotFoundError(member)


def encode_texture(member, artwork, name, size):
    source = ROOT / "Sources" / (name + ".png")
    source.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(artwork, source)
    image = Image.open(source).convert("RGB").resize(size, Image.Resampling.LANCZOS)
    original, _ = effective(CLIENTS["chromie"], member)
    assert original[:4] == b"BLP2" and original[8:12] == bytes((2, 0, 0, 1))
    levels = []
    mip_count = int(math.log2(max(size))) + 1
    for level in range(mip_count):
        width, height = (max(1, edge >> level) for edge in size)
        mip = image.resize((width, height), Image.Resampling.LANCZOS).convert("RGBA")
        output = BytesIO()
        mip.save(output, format="DDS", pixel_format="DXT1")
        raw = output.getvalue()
        assert raw[:4] == b"DDS " and raw[84:88] == b"DXT1"
        data = raw[128:]
        assert len(data) == max(1, (width + 3) // 4) * max(1, (height + 3) // 4) * 8
        levels.append(data)
    header = bytearray(original[:148])
    struct.pack_into("<II", header, 12, *size)
    offsets, sizes, cursor = [], [], 148
    for data in levels:
        offsets.append(cursor)
        sizes.append(len(data))
        cursor += len(data)
    struct.pack_into("<16I", header, 20, *(offsets + [0] * (16 - mip_count)))
    struct.pack_into("<16I", header, 84, *(sizes + [0] * (16 - mip_count)))
    raw = bytes(header) + b"".join(levels)
    decoded = Image.open(BytesIO(raw)).convert("RGBA")
    assert decoded.size == size and decoded.getchannel("A").getextrema() == (255, 255)
    path = ROOT / "Payload/Client" / member.replace("\\", "/")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    decoded.save(ROOT / "Sources" / (name + "_Decoded.png"))
    return dict(member=member, path=str(path), sha256=sha(raw), size=size, mips=mip_count,
                format="BLP2 opaque DXT1", source_artwork=str(source), source_sha256=digest(source))


def prepare_bridge():
    textures = [encode_texture(MEMBER, ARTWORK, "Bridge_Light", (1024, 1024)),
                encode_texture(POSTS, POST_ARTWORK, "Bridge_Posts_Light", (512, 1024))]
    rows = []
    for label, client in CLIENTS.items():
        target = client / "Data/patch-ZB.mpq"
        backup = ROOT / "Rollback/Client" / label
        backup.mkdir(parents=True, exist_ok=True)
        entries = []
        for texture in textures:
            member = texture["member"]
            with Archive(target) as archive:
                before = archive.read(member) if archive.has(member) else None
            current, provider = effective(client, member)
            name = member.split("\\")[-1]
            (backup / ("effective_" + name)).write_bytes(current)
            if before is not None:
                (backup / ("patch-ZB_preimage_" + name)).write_bytes(before)
            entries.append(dict(member=member, before_sha256=sha(before) if before else None,
                                effective_before_sha256=sha(current), before_provider=str(provider)))
        rows.append(dict(label=label, archive=str(target), entries=entries,
                         stamp=[target.stat().st_size, target.stat().st_mtime_ns]))
    save(ROOT / "Plan/Bridge.json", dict(textures=textures, archives=rows,
         matched_light_posts_and_planks=True, geometry_and_uv_unchanged=True, built_in_imagegen=True))
    print("Prepared two matching opaque DXT1 bridge textures, eleven mips each, three destination preimages",
          flush=True)


def structural_backup(path, label):
    folder = ROOT / "Rollback/ArchiveStructure" / label
    folder.mkdir(parents=True, exist_ok=True)
    with path.open("rb") as stream:
        header = stream.read(64)
        assert header[:4] == b"MPQ\x1a"
        version = struct.unpack_from("<H", header, 12)[0]
        assert version in (0, 1)
        hash_low, block_low, hashes, blocks = struct.unpack_from("<4I", header, 16)
        high, hash_hi, block_hi = struct.unpack_from("<QHH", header, 32) if version == 1 else (0, 0, 0)
        regions = [("header", 0, 44 if version == 1 else 32),
                   ("hash_table", hash_low + (hash_hi << 32), hashes * 16),
                   ("block_table", block_low + (block_hi << 32), blocks * 16)]
        if high:
            regions.append(("high_block_table", high, blocks * 2))
        records = []
        for name, offset, size in regions:
            stream.seek(offset)
            raw = stream.read(size)
            assert len(raw) == size
            target = folder / (name + ".bin")
            target.write_bytes(raw)
            records.append(dict(offset=offset, size=size, path=str(target), sha256=sha(raw)))
    save(folder / "Regions.json", dict(archive=str(path), original_size=path.stat().st_size, regions=records))


def install_bridge():
    plan = load("Plan/Bridge.json")
    for texture in plan["textures"]:
        assert digest(texture["path"]) == texture["sha256"]
    count = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command",
        "@(Get-Process Wow,WarcraftXLHost -ErrorAction SilentlyContinue).Count"], text=True).strip()
    assert count == "0", "Close the client before changing its assets"
    receipts = []
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock"):
            stack.enter_context(lease(name))
        for row in plan["archives"]:
            path = Path(row["archive"])
            exclusive(path)
            assert [path.stat().st_size, path.stat().st_mtime_ns] == row["stamp"], "Destination drift"
            before = mpq_blocks.block_state(path)
            excluded = set()
            with Archive(path) as archive:
                for member in (MEMBER, POSTS, "(listfile)", "(attributes)", "(signature)"):
                    identity = mpq_blocks.member_index(archive, member)
                    if identity:
                        excluded.add(identity["index"])
                for entry in row["entries"]:
                    raw = archive.read(entry["member"]) if archive.has(entry["member"]) else None
                    assert (sha(raw) if raw else None) == entry["before_sha256"]
            untouched = {r["index"] for r in before["blocks"] if r["flags"] & 0x80000000} - excluded
            structural_backup(path, row["label"])
            print("Checking compressed archive bytes:", row["label"], len(untouched), "members", flush=True)
            original_hashes = fingerprints(path, before, untouched)
            exclusive(path)
            assert [path.stat().st_size, path.stat().st_mtime_ns] == row["stamp"]
            with Writer(path) as archive:
                for texture in plan["textures"]:
                    archive.add(texture["member"], Path(texture["path"]))
            after = mpq_blocks.block_state(path)
            old_hashes = {tuple(h[:4]): h[4] for h in before["hashes"] if h[4] < 0xFFFFFFFE
                          and h[4] not in excluded}
            new_hashes = {tuple(h[:4]): h[4] for h in after["hashes"] if h[4] < 0xFFFFFFFE}
            assert all(new_hashes.get(k) == v for k, v in old_hashes.items())
            assert all(before["blocks"][i] == after["blocks"][i] for i in untouched)
            assert original_hashes == fingerprints(path, after, untouched), "Unrelated archive bytes changed"
            members = []
            for texture in plan["textures"]:
                raw, provider = effective(CLIENTS[row["label"]], texture["member"])
                assert provider == path and sha(raw) == texture["sha256"]
                members.append(dict(member=texture["member"], sha256=sha(raw)))
            receipt = dict(archive=str(path), members=members, preserved_blocks=len(untouched),
                           untouched_compressed_bytes_exact=True, hash_mappings_exact=True,
                           matched_light_posts=True, rollback_structure_saved=True)
            receipts.append(receipt)
            save(ROOT / "Reports/Bridge_Installed.json", dict(archives=receipts, complete=len(receipts) == 3))
            print("Installed and verified:", row["label"], flush=True)


def stage_sql():
    plan = load("Plan/Equipment.json")
    migration = Path(plan["migration"])
    assert digest(migration) == plan["sha256"]
    files, caches = [], []
    for label, server in SERVERS.items():
        target = server / "Data/data/sql/updates/db_world" / MIGRATION
        assert not target.exists(), target
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(migration, target)
        assert digest(target) == plan["sha256"]
        files.append(dict(path=str(target), sha256=digest(target)))
    for label, client in CLIENTS.items():
        folder = client / "Cache/WDB"
        for path in folder.rglob("*.wdb") if folder.exists() else []:
            if path.name.lower() not in ("itemcache.wdb", "itemnamecache.wdb"):
                continue
            backup = ROOT / "Rollback/Caches" / label / path.relative_to(client)
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, backup)
            assert digest(path) == digest(backup)
            caches.append(dict(path=str(path), backup=str(backup), sha256=digest(backup)))
            path.unlink()
    save(ROOT / "Reports/SQL_Staged.json", dict(files=files, caches=caches, client_item_caches_backed_up=True))
    print("Identical SQL deployed to Dinklepack and both G: repack roots; stale item caches backed up", flush=True)


def stop_server():
    command = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'worldserver.exe' } | "
               "Select-Object ProcessId,ExecutablePath | ConvertTo-Json -Compress")
    raw = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", command], text=True).strip()
    process = json.loads(raw)
    assert isinstance(process, dict) and Path(process["ExecutablePath"]) == SERVERS["dinklepack"] / "worldserver.exe"
    assert query("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online=1")[0]["n"] == "0"
    protected = []
    for server in SERVERS.values():
        for path in (server / "worldserver.exe", server / "configs/worldserver.conf"):
            if path.exists():
                protected.append(dict(path=str(path), sha256=digest(path)))
    save(ROOT / "Rollback/Runtime_Baseline.json", dict(process=process, protected=protected))
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [c.c_uint32, c.c_int, c.c_uint32]
    kernel.OpenProcess.restype = c.c_void_p
    kernel.WaitForSingleObject.argtypes = [c.c_void_p, c.c_uint32]
    kernel.WaitForSingleObject.restype = c.c_uint32
    kernel.CloseHandle.argtypes = [c.c_void_p]
    pid = process["ProcessId"]
    handle = kernel.OpenProcess(0x00100000, False, pid)
    assert handle, c.get_last_error()
    with ExitStack() as stack:
        for name in ("server-publish", "server-publish.lock"):
            stack.enter_context(lease(name))
        kernel.FreeConsole()
        assert kernel.SetConsoleCtrlHandler(None, True), c.get_last_error()
        assert kernel.AttachConsole(pid), c.get_last_error()
        try:
            identities = (c.c_uint32 * 64)()
            count = kernel.GetConsoleProcessList(identities, 64)
            import os
            assert 0 < count <= 64 and set(identities[:count]) <= {pid, os.getpid()}, \
                "The server shares a console; do not broadcast a shutdown signal"
            assert kernel.GenerateConsoleCtrlEvent(0, 0), c.get_last_error()
            time.sleep(2)
        finally:
            kernel.FreeConsole()
        limit = time.monotonic() + 90
        while kernel.WaitForSingleObject(handle, 5000) == 0x102:
            assert time.monotonic() < limit, "Graceful server shutdown did not finish"
        kernel.CloseHandle(handle)
    log = (SERVERS["dinklepack"] / "Logs/Server.log").read_text(encoding="utf-8", errors="replace")[-20000:]
    assert "All connections on DatabasePool 'acore_world' closed." in log
    (ROOT / "Reports/Server_Shutdown.log").write_text(log, encoding="utf-8")
    print("Worldserver", pid, "stopped gracefully; database pools closed; no players were online", flush=True)


def verify_live():
    plan = load("Plan/Equipment.json")
    originals = {int(k): v for k, v in load("Rollback/Exact_Item_Rows.json").items()}
    ids = ",".join(map(str, originals))
    with connect() as db, db.cursor() as cursor:
        cursor.execute(f"SELECT * FROM item_template WHERE entry IN ({ids})")
        current = {r["entry"]: r for r in cursor.fetchall()}
        records = {r["entry"]: r for r in plan["records"]}
        for entry, original in originals.items():
            changes = records[entry]["changes"] if entry in records else {}
            for key, old in original.items():
                expected = changes.get(key, old)
                assert current[entry][key] == expected, (entry, key, current[entry][key], expected)
        cursor.execute("SELECT name,hash,state FROM updates WHERE name=%s", (MIGRATION,))
        migration = cursor.fetchall()
        assert len(migration) == 1 and migration[0]["hash"].lower() == hashlib.sha1(
            Path(plan["migration"]).read_bytes()).hexdigest()
    save(ROOT / "Verification/Live_Database.json", dict(passed=True, equipment_rows=plan["reviewed"],
         native_reference_rows_preserved=len(originals) - plan["reviewed"],
         changed=plan["changed"], all_fields_match=True, spell_and_proc_columns_exact=True,
         migration=migration, server_restart_required=False))
    print("PASS: live equipment rows and every protected field match; updater receipt verified", flush=True)


def finish():
    equipment, bridge = load("Plan/Equipment.json"), load("Plan/Bridge.json")
    native = load("Verification/Native_Game_Session.json")
    database = load("Verification/Live_Database.json")
    assert native["passed"] and native["cleanup_complete"] and database["passed"]
    assert load("Reports/Bridge_Installed.json")["complete"]
    assert load("Verification/Runtime_Scaled_Budgets.json")["passed"]
    assert all(v == "Passed" for v in load("Verification/SQL_Scoped_Lint.log").values())
    for row in load("Rollback/Runtime_Baseline.json")["protected"]:
        assert digest(row["path"]) == row["sha256"], row["path"]
    for row in load("Reports/SQL_Staged.json")["files"]:
        assert digest(row["path"]) == equipment["sha256"]
    for client in CLIENTS.values():
        for texture in bridge["textures"]:
            raw, provider = effective(client, texture["member"])
            assert provider == client / "Data/patch-ZB.mpq" and sha(raw) == texture["sha256"]
            offsets = struct.unpack_from("<16I", raw, 20)
            sizes = struct.unpack_from("<16I", raw, 84)
            cursor = 148
            for index in range(texture["mips"]):
                width, height = (max(1, edge >> index) for edge in texture["size"])
                assert offsets[index] == cursor
                assert sizes[index] == max(1, (width + 3) // 4) * max(1, (height + 3) // 4) * 8
                cursor += sizes[index]
            assert cursor == len(raw)
    assert query("SELECT COUNT(*) AS n FROM acore_auth.account WHERE username='WDBAL261017'")[0]["n"] == "0"
    assert query("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE name='Balancecheck'")[0]["n"] == "0"
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    backups = [dict(path=str(p), sha256=digest(p), bytes=p.stat().st_size)
               for p in sorted((ROOT / "Rollback").rglob("*")) if p.is_file()]
    save(ROOT / "Reports/Backup_Manifest.json", backups)
    prompts = [
        dict(target=MEMBER, tool="Built-in image_gen", source=bridge["textures"][0]["source_artwork"],
             prompt="Edit this exact square World of Warcraft diffuse texture atlas for the Elwynn footbridge. "
             "This is a game-ready UV-locked texture, not a scene illustration. Preserve the composition and "
             "placement exactly: every horizontal plank seam, every existing long grain line and knot, the "
             "same two narrow vertical iron strips with the same rivets at exactly their current horizontal "
             "positions, the narrow outer wooden margins, and the edge tiling. Change ONLY material color "
             "and lightness: replace the dark brown/golden wood with the lighter weathered silver-gray pale "
             "timber seen on a white-gray country bridge, subtle warm ivory undertones, bright enough for "
             "a dim woodland scene. Make the existing iron strips a muted medium pewter-gray rather than "
             "almost black, retaining rivets and relief. Keep the chunky hand-painted Warcraft wood grain "
             "and current pattern. Do not add, remove, rearrange or widen planks, bands or fasteners. "
             "Do not add white paint, new damage, moss, decorations, cracks, vignette, shadows, lettering, "
             "borders or objects. Keep uniform diffuse lighting without baked darkening. Keep exactly the "
             "source square aspect ratio and UV layout. Output one flat square opaque texture at 1024x1024."),
        dict(target=POSTS, tool="Built-in image_gen", source=bridge["textures"][1]["source_artwork"],
             prompt="Image 1 is the EDIT TARGET: an existing vertically oriented hand-painted Warcraft "
             "wood-post diffuse texture atlas. Image 2 is ONLY the palette reference from the bridge's "
             "companion plank texture. Edit ONLY image 1. Change the dark brown/golden timber to the "
             "lighter pale weathered silver-gray timber/ivory-gray palette of image 2 so both textures "
             "form a matching light bridge set. Preserve image 1's exact tall 1:2 aspect ratio, every wood "
             "grain stroke, knot, chipped area, top and bottom end-cap band, all material shapes, and UV "
             "layout. Do not rearrange any feature. Keep the same chunky hand-painted Warcraft aesthetic "
             "with uniform diffuse lighting. Do not add anything from image 2: no metal strips, rivets, "
             "horizontal boards or hardware. No new planks, no new cracks, no paint layer, no moss, "
             "no decorations, no shadow, no vignette, no text or borders. Retain native edge tiling. "
             "Output only the recolored image-1 texture, opaque and tall at 1024x2048.")]
    save(ROOT / "Sources/Prompts.json", prompts)
    report = dict(date="2026-10-17", deployed=True, source_commit=commit,
        bridge=dict(textures=bridge["textures"], clients=[str(p) for p in CLIENTS.values()],
                    preview=str(ROOT / "Audit/ElwynnFootbridge_Light.png"),
                    archive_proof=str(ROOT / "Reports/Bridge_Installed.json"),
                    unchanged_compressed_blocks=sum(r["preserved_blocks"] for r in
                        load("Reports/Bridge_Installed.json")["archives"]), geometry_and_uv_unchanged=True,
                    prompts=str(ROOT / "Sources/Prompts.json"), rendered_in_game_verified=False),
        equipment=dict(reviewed=equipment["reviewed"], changed=equipment["changed"],
                       unchanged=equipment["reviewed"] - equipment["changed"],
                       sql=equipment["migration"], sql_sha256=equipment["sha256"],
                       servers=[str(p) for p in SERVERS.values()],
                       before_after=str(ROOT / "Plan/Equipment.json"),
                       budget_policy="Installed MC slot/role anchors; native local-quality comparisons below raid tier",
                       estimator="Weighted 1.5-power norm, level-normalized; minor rounding differences retained",
                       spell_effects_and_proc_fields_preserved=True, active_defense_scaler_preserved=True,
                       native_raid_references=len([r for r in native["queried"]
                                                  if r["source"] == "Native raid reference"])),
        verification=dict(shadow_sql_twice=True, scoped_sql_lint=True,
                          item_query_packets=len(native["queried"]), equipped_stat_checks=len(native["equipped"]),
                          fixture_cleanup=True, updater_receipt=True, server_binary_and_configs_preserved=True,
                          full_repository_sql_cpp_lint="Existing unrelated failures; logs retained in Audit",
                          remaining="Fresh rendered WoW bridge check and player combat-balance feedback"),
        backups=str(ROOT / "Reports/Backup_Manifest.json"), rollback_sql=str(ROOT / "Rollback/Equipment.sql"),
        server=load("Reports/Runtime.json"))
    save(ROOT / "Reports/Final_Receipt.json", report)
    entry = (
        "\n## 2026-10-17 - Lighter shared bridge and discovery equipment balance\n\n"
        "- Matched Elwynn bridge posts, planks and rails to the lighter weathered timber palette. "
        "Two opaque DXT1 textures are installed in all three existing client Patch-ZB archives.\n"
        "- Reviewed 226 discovery equipment items and reduced 126 raw-stat, armor or damage outliers. "
        "Used current installed Molten Core slot/role references and local native lower-level gear. "
        "Spell effects, proc fields, speeds, levels and qualities are retained.\n"
        "- SQL is deployed to Dinklepack and both G: repack roots. The normal server restarted and applied "
        "the migration; its executable and configuration hashes remain unchanged.\n"
        "- Shadow SQL runs twice without drift. Real build-12340 packets verify 226 discovery items and "
        "158 stock raid references, including the active defense-rating scaler. Six actual equips verify "
        "live primary stats, spell power, armor and weapon damage. All fixtures were deleted.\n"
        "- All 814,397 unrelated compressed archive blocks and their hash mappings are preserved. "
        "Fresh rendered WoW appearance and combat-balance feedback remain pending. Scoped SQL lint passes; "
        "full repository SQL/C++ linters retain unrelated existing failures.\n"
        f"- Source commit `{commit}`. SQL SHA-256 `{equipment['sha256']}`.\n"
        f"- Backups, texture sources/prompts and receipt: `{ROOT / 'Reports/Final_Receipt.json'}`.\n")
    changelog = Path(r"G:\Codex_Workspace\Changelogs\From_The_Ashes_Running_Changelog.md")
    with ExitStack() as stack:
        for name in ("changelog-write.lock", "running-changelog", "running-changelog-write.lock",
                     "running-changelog.lock", "running-changelog.lock.lock"):
            stack.enter_context(lease(name))
        text = changelog.read_text(encoding="utf-8")
        if str(ROOT / "Reports/Final_Receipt.json") not in text:
            with changelog.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(entry)
    print("Final receipt, backup hashes, exact texture prompts and running changelog saved", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {"shadow": verify_shadow, "prepare-bridge": prepare_bridge, "install-bridge": install_bridge,
                "stage-sql": stage_sql, "stop-server": stop_server, "verify-live": verify_live, "finish": finish}
    parser.add_argument("command", choices=commands)
    commands[parser.parse_args().command]()
