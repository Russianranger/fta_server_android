"""Publish Shaman creation Mail with small-file evidence, never full MPQ copies."""
import ctypes as c
import hashlib
import json
import msvcrt
from pathlib import Path
import re
import shutil
import subprocess
import sys

from patch_shaman_mail import patch

REPO = Path(__file__).resolve().parents[2]
OUT = Path(r"G:\WoW Stuff\Tools-master\Shaman_Mail_At_Creation_20261009")
SOURCE = Path(r"F:\Desktop\Dinklepack\Source\WarcraftXL")
LUA = Path("scripts/wxl-control-panel/addon/WarcraftXLControl/ArmorTooltip.lua")
SQL = Path("data/sql/updates/pending_db_world/rev_20261009040000_shaman_mail_at_creation_zz_custom.sql")
CLIENTS = [Path(r"G:\WoW Stuff\ChromieCraft_3.3.5a"), Path(r"G:\From_The_Ashes_Client"),
           Path(r"G:\From_The_Ashes_Client_Updates")]
SERVERS = [Path(r"F:\Desktop\Dinklepack"), Path(r"G:\From_The_Ashes_Repack"),
           Path(r"G:\From_The_Ashes_Repack_Updates")]
MEMBER = r"DBFilesClient\SkillRaceClassInfo.dbc"
sys.path[:0] = [r"G:\WoW Stuff\Tools-master\SpellVisualAuthoring",
               str(REPO / "modules/mod-goblin-glider/tools"),
               r"D:\Codex_Workspace\DeploymentArtifacts\Beginner_Glider_20261009\Dependencies"]
from native_io import Archive, LIB
from mpq_blocks import block_state, member_index
from audit_client_dbc import client_archive_order
import pymysql


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(name, data):
    (OUT / name).write_text(json.dumps(data, indent=2, default=str) + "\n", encoding="utf-8")


def idle_check():
    command = ("Get-CimInstance Win32_Process | Where-Object Name -in "
               "@('Wow.exe','WarcraftXLHost.exe') | "
               "Select-Object Name,ExecutablePath | ConvertTo-Json")
    result = subprocess.run(["powershell.exe", "-NoProfile", "-Command", command],
                            capture_output=True, text=True, check=True,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if result.stdout.strip():
        raise RuntimeError("Client must be closed before archive publication")


def hash_ranges(path, ranges):
    result = []
    with path.open("rb") as stream:
        for start, end in ranges:
            stream.seek(start)
            remaining = end - start
            digest = hashlib.sha256()
            while remaining:
                data = stream.read(min(8 * 1024 * 1024, remaining))
                assert data, "Short archive read"
                digest.update(data)
                remaining -= len(data)
            result.append((start, end, digest.hexdigest()))
    return result


def update_archive(path, raw, candidate, label):
    before = block_state(path)
    with Archive(path) as archive:
        assert archive.read(MEMBER) == raw, "Archive changed since preflight"
        excluded = {member_index(archive, MEMBER)["index"]}
        excluded.update(member_index(archive, member)["index"] for member in ("(listfile)", "(attributes)")
                        if archive.has(member))
        names = set(archive.read("(listfile)").decode("utf-8").lower().splitlines())
    blocks = [b for b in before["blocks"] if b["index"] not in excluded and b["flags"] & 0x80000000]
    ranges = []
    for block in sorted(blocks, key=lambda b: b["offset"]):
        start, end = block["offset"], block["offset"] + block["compressed"]
        if start == end:
            continue
        if ranges and ranges[-1][1] == start:
            ranges[-1][1] = end
        else:
            ranges.append([start, end])
    print(f"{label}: fingerprinting {len(blocks)} unrelated archive blocks", flush=True)
    fingerprints = hash_ranges(path, ranges)
    with path.open("rb") as stream:
        header = stream.read(44)
    handle = c.c_void_p()
    assert LIB.SFileOpenArchive(str(path), 0, 0, c.byref(handle))
    locale = LIB.SFileSetLocale(0)
    try:
        assert LIB.SFileAddFileEx(handle, str(candidate), MEMBER.encode("ascii"), 0x80000200, 2, 2)
    finally:
        LIB.SFileSetLocale(locale)
        assert LIB.SFileCloseArchive(handle)
    with path.open("rb") as stream:
        assert stream.read(44)[12:16] == header[12:16], "Archive format changed"
    after = block_state(path)
    assert before["hash_count"] == after["hash_count"]
    for block in blocks:
        assert block == after["blocks"][block["index"]], "Unrelated block metadata changed"
    for index, entry in enumerate(before["hashes"]):
        if entry[4] < 0xFFFFFFFE and entry[4] not in excluded:
            assert entry == after["hashes"][index], "Unrelated hash reference changed"
    assert fingerprints == hash_ranges(path, ranges), "Unrelated compressed payload changed"
    with Archive(path) as archive:
        assert archive.read(MEMBER) == candidate.read_bytes()
        assert names <= set(archive.read("(listfile)").decode("utf-8").lower().splitlines())
    receipt = dict(path=str(path), member=MEMBER, sha256=sha(candidate.read_bytes()),
                   unrelated_blocks_preserved=len(blocks), unrelated_stored_bytes_preserved=sum(e-s for s, e in ranges),
                   unrelated_hash_references_preserved=True, full_mpq_backups_created=False)
    save(label + "-archive.json", dict(receipt=receipt, range_fingerprints=fingerprints))
    print(f"{label}: DBC readback and unrelated payload preservation passed", flush=True)
    return receipt


def database_update():
    cfg = (SERVERS[0] / "configs/worldserver.conf").read_text(encoding="utf-8-sig")
    value = re.search(r'^WorldDatabaseInfo\s*=\s*"([^"]+)"', cfg, re.M)[1]
    host, port, user, password, database = value.split(";")
    connection = pymysql.connect(host=host, port=int(port), user=user, password=password,
                                 database=database, autocommit=False, cursorclass=pymysql.cursors.DictCursor)
    with connection, connection.cursor() as cursor:
        cursor.execute("SELECT * FROM playercreateinfo_spell_custom ORDER BY racemask,classmask,Spell")
        before = cursor.fetchall()
        cursor.execute("SELECT race FROM playercreateinfo WHERE class=7 ORDER BY race")
        races = [r["race"] for r in cursor.fetchall()]
        save("database-before.json", dict(rows=before, supported_shaman_races=races))
        sql = (REPO / SQL).read_text(encoding="utf-8")
        sql = "\n".join(line for line in sql.splitlines() if not line.startswith("--"))
        for _ in range(2):  # Validate idempotency against the actual schema, inside one transaction.
            for statement in sql.split(";"):
                if statement.strip():
                    cursor.execute(statement)
        cursor.execute("SELECT * FROM playercreateinfo_spell_custom ORDER BY racemask,classmask,Spell")
        after = cursor.fetchall()
        affected = lambda r: r["Spell"] == 8737 and r["classmask"] == 64
        assert [r for r in before if not affected(r)] == [r for r in after if not affected(r)]
        grants = [r for r in after if affected(r)]
        assert len(grants) == 1 and grants[0]["racemask"] == 0
        assert len(races) == 18
        connection.commit()
        save("database-after.json", dict(grants=grants, supported_shaman_races=races,
                                          unrelated_creation_spells_preserved=True, idempotency_passed=True))


def main(prepare_only=False):
    OUT.mkdir(parents=True, exist_ok=True)
    tasks = []
    for index, client in enumerate(CLIENTS):
        first = None
        for archive_path in client_archive_order(client):
            with Archive(archive_path) as archive:
                if archive.has(MEMBER):
                    first = archive_path
                    raw = archive.read(MEMBER)
                    break
        assert first == client / "Data/Patch-I.mpq", f"Unexpected winning archive: {first}"
        candidate = OUT / f"client-{index}-SkillRaceClassInfo.dbc"
        candidate.write_bytes(patch(raw))
        (OUT / f"client-{index}-original-SkillRaceClassInfo.dbc").write_bytes(raw)
        tasks.append((first, raw, candidate, f"client-{index}"))
    loose = []
    for server in SERVERS:
        path = server / "Data/dbc/SkillRaceClassInfo.dbc"
        raw = path.read_bytes()
        loose.append((path, raw, patch(raw)))
    lua = (SOURCE / LUA).read_text(encoding="utf-8")
    added = ('    -- Custom starting spells can grant Mail before the usual level-40 upgrade.\n'
             '    if (class == "HUNTER" or class == "SHAMAN") and IsSpellKnown(8737) then return tier end\n')
    original_lua = lua.replace(added, "")
    assert original_lua != lua
    for client in CLIENTS:
        path = client / "Interface/AddOns/WarcraftXLControl/ArmorTooltip.lua"
        assert path.read_text(encoding="utf-8") in (original_lua, lua), f"Addon baseline diverged: {path}"
    if prepare_only:
        save("prepared.json", dict(archives=[dict(path=str(t[0]), original_sha256=sha(t[1]),
                                                  candidate_sha256=sha(t[2].read_bytes())) for t in tasks],
                                   client_and_server_writes=False))
        print("All three client DBCs, server DBCs and addon baselines prepared; no live writes.")
        return
    with Path(r"G:\Codex_AtomicDeployment\client-archive-write.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            idle_check()
            archives = [update_archive(*task) for task in tasks]
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
    delivered = []
    for path, raw, candidate in loose:
        assert path.read_bytes() == raw
        path.write_bytes(candidate)
        assert path.read_bytes() == candidate
        delivered.append(dict(path=str(path), sha256=sha(candidate)))
    for client in CLIENTS:
        path = client / "Interface/AddOns/WarcraftXLControl/ArmorTooltip.lua"
        path.write_text(lua, encoding="utf-8", newline="\n")
        assert path.read_bytes() == lua.encode("utf-8")
        delivered.append(dict(path=str(path), sha256=sha(path.read_bytes())))
    for server in SERVERS:
        path = server / "Data" / SQL
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / SQL, path)
        assert path.read_bytes() == (REPO / SQL).read_bytes()
        delivered.append(dict(path=str(path), sha256=sha(path.read_bytes())))
    database_update()
    save("deployment.json", dict(archives=archives, files=delivered,
                                  gameplay_verified=False, server_restart_required_for_metadata=True))
    print("All three client archives, server DBCs, addons and SQL verified. Database grant applied.", flush=True)


if __name__ == "__main__":
    main("--prepare-only" in sys.argv)
