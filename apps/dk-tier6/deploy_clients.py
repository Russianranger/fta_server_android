"""Publish the private Tier 6 members; verify every unrelated MPQ block in place."""
from datetime import datetime, timezone
from pathlib import Path
import ctypes as c
import gzip
import hashlib
import json
import os
import subprocess

from prepare_delivery import CLIENTS, ROOT, Effective, lease, save, sha
from native_io import Archive, LIB
import mpq_blocks


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def closed(names):
    where = " OR ".join("Name='"+name+".exe'" for name in names)
    command = '@(Get-CimInstance Win32_Process -Filter "'+where+'" | '
    command += 'Select-Object Name,ProcessId,ExecutablePath) | ConvertTo-Json -Compress'
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
        capture_output=True, text=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    assert not json.loads(result.stdout or "[]"), "Close the active "+", ".join(names)+" process first"


def exclusive_probe(path):
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [c.c_wchar_p, c.c_uint32, c.c_uint32, c.c_void_p,
                                  c.c_uint32, c.c_uint32, c.c_void_p]
    kernel.CreateFileW.restype = c.c_void_p
    kernel.CloseHandle.argtypes = [c.c_void_p]
    handle = kernel.CreateFileW(str(path), 0xC0010000, 0, None, 3, 0x80, None)
    if handle == c.c_void_p(-1).value:
        raise OSError(c.get_last_error(), "Archive open elsewhere: "+str(path))
    kernel.CloseHandle(handle)


class Writer(Archive):
    def __init__(self, path):
        expected = {str((client/"Data"/name).resolve()).casefold() for client in CLIENTS.values()
                    for name in ("Patch-I.mpq", "patch-ZB.mpq")}
        assert str(Path(path).resolve()).casefold() in expected
        self.handle = c.c_void_p()
        if not LIB.SFileOpenArchive(str(path), 0, 0, c.byref(self.handle)):
            raise OSError(c.get_last_error(), str(path))

    def add(self, member, path):
        previous = LIB.SFileSetLocale(0)
        try:
            super().add(member, path)
        finally:
            LIB.SFileSetLocale(previous)


def fingerprints(path, state, excluded):
    result = {}
    blocks = sorted((r for r in state["blocks"] if r["index"] not in excluded
                     and r["flags"] & 0x80000000), key=lambda r: r["offset"])
    with Path(path).open("rb") as stream:
        for row in blocks:
            stream.seek(row["offset"])
            remaining = row["compressed"]
            value = hashlib.sha256()
            while remaining:
                data = stream.read(min(remaining, 8*1024*1024))
                assert data, ("Short block", path, row["index"])
                remaining -= len(data)
                value.update(data)
            result[row["index"]] = value.hexdigest()
    return result


def publish_archive(label, path, assets):
    closed(("WoW", "WarcraftXLHost"))
    exclusive_probe(path)
    before = mpq_blocks.block_state(path)
    stamp = (path.stat().st_size, path.stat().st_mtime_ns)
    excluded, changed, preimages = set(), [], []
    with Archive(path) as archive:
        for row in assets:
            assert digest(row["path"]) == row["sha256"]
            raw = archive.read(row["member"]) if archive.has(row["member"]) else None
            previous = sha(raw) if raw is not None else None
            assert previous in (None, row.get("before_sha256"), row["sha256"]), row["member"]
            if previous != row["sha256"]:
                changed.append(row)
            preimages.append(dict(member=row["member"], before_sha256=previous))
        for member in [r["member"] for r in changed]+["(listfile)", "(attributes)", "(signature)"]:
            identity = mpq_blocks.member_index(archive, member)
            if identity:
                excluded.add(identity["index"])
    old = fingerprints(path, before, excluded)
    assert stamp == (path.stat().st_size, path.stat().st_mtime_ns)
    save("Delivery/Clients/"+label+"_pending.json", dict(archive=str(path), assets=assets,
        preimages=preimages, writing=len(changed), verified=False))
    if changed:
        closed(("WoW", "WarcraftXLHost"))
        exclusive_probe(path)
        with Writer(path) as archive:
            for row in changed:
                archive.add(row["member"], Path(row["path"]))
    after = mpq_blocks.block_state(path)
    original_hashes = {tuple(h[:4]):h[4] for h in before["hashes"] if h[4] < 0xFFFFFFFE and h[4] not in excluded}
    current_hashes = {tuple(h[:4]):h[4] for h in after["hashes"] if h[4] < 0xFFFFFFFE}
    assert all(current_hashes.get(k) == v for k,v in original_hashes.items()), "Unrelated MPQ mappings changed"
    assert all(after["blocks"][i] == before["blocks"][i] for i in old), "Unrelated block metadata changed"
    assert old == fingerprints(path, after, set(range(after["block_count"]))-set(old)), "Unrelated bytes changed"
    with Archive(path) as archive:
        for row in assets:
            assert sha(archive.read(row["member"])) == row["sha256"], row["member"]
    evidence = ROOT/"Delivery/Clients"/(label+"_blocks.json.gz")
    with gzip.open(evidence, "wt", encoding="utf-8") as stream:
        json.dump(dict(before=before, after=after, untouched_sha256=old, excluded=sorted(excluded)), stream)
    receipt = dict(archive=str(path), installed=True, verified_members=len(assets), written_members=len(changed),
        unrelated_blocks_exact=len(old), unrelated_hash_mappings_exact=len(original_hashes), evidence=str(evidence),
        assets=assets, full_archive_backups_created=0, utc=datetime.now(timezone.utc).isoformat())
    save("Delivery/Clients/"+label+".json", receipt)
    print(label+": verified "+str(len(assets))+" members and "+str(len(old))+" unchanged blocks", flush=True)
    return receipt


def install_bytes(target, data):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and target.read_bytes() == data:
        return
    temporary = target.with_name(target.name+".dk6-install-tmp")
    assert not temporary.exists(), temporary
    temporary.write_bytes(data)
    assert temporary.read_bytes() == data
    os.replace(temporary, target)
    assert target.read_bytes() == data


def main():
    assert __debug__
    plan = json.loads((ROOT/"Delivery/Plan.json").read_text())
    results = []
    with lease("client-archive-write"):
        closed(("WoW", "WarcraftXLHost"))
        for label, client in CLIENTS.items():
            tables = [r for r in plan["tables"] if r["kind"] == "client" and r["label"] == label]
            protected = next(r for r in plan["protected"] if r["label"] == label)
            with Effective(client) as effective:
                for row in tables:
                    raw, source = effective.read(row["member"])
                    assert source == row["source"] and sha(raw) in (row["before_sha256"], row["sha256"]), \
                        "Rebase DBC plan"
                for row in plan["assets"]:
                    raw, source = effective.read(row["member"])
                    assert raw is None or sha(raw) == row["sha256"], ("Private asset collision", row["member"])
            results.append(publish_archive(label+"_assets", client/"Data/patch-ZB.mpq", plan["assets"]))
            results.append(publish_archive(label+"_dbc", client/"Data/Patch-I.mpq", tables))
            for row in [r for r in plan["addons"] if r["label"] == label]:
                toc = Path(row["toc_target"])
                assert digest(toc) in (row["toc_before_sha256"], row["toc_sha256"]), "Rebase addon TOC"
                assert digest(row["path"]) == row["sha256"]
                install_bytes(row["target"], Path(row["path"]).read_bytes())
                install_bytes(toc, Path(row["toc_path"]).read_bytes())
            with Effective(client) as effective:
                for row in plan["assets"]+tables:
                    raw, source = effective.read(row["member"])
                    assert sha(raw) == row["sha256"], ("Effective override", row["member"])
                raw, source = effective.read(r"DBFilesClient\CreatureDisplayInfo.dbc")
                assert sha(raw) == protected["sha256"] and source == protected["source"]
        save("Delivery/Client_Deployment.json", dict(installed=True, archives=results, addons=plan["addons"],
            protected_creature_display_info=plan["protected"], client_runtime_tested=False))


if __name__ == "__main__":
    main()
