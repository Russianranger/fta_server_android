"""Merge only the four audited model members and verify all unrelated compressed MPQ blocks."""
import argparse
from contextlib import contextmanager, ExitStack
import ctypes as c
from datetime import datetime, timezone
import gzip
import hashlib
import json
import msvcrt
from pathlib import Path
import subprocess
import sys

from prepare import CLIENTS, Effective, TOOLS, save
from repair import repair, sha

sys.path.insert(0, str(TOOLS))
from native_io import Archive, LIB
import mpq_blocks


@contextmanager
def lease(name):
    path = Path(r"G:\Codex_AtomicDeployment") / name
    with path.open("a+b") as stream:
        if path.stat().st_size == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def closed():
    command = "@(Get-CimInstance Win32_Process -Filter "
    command += "\"Name='Wow.exe' OR Name='WarcraftXLHost.exe'\" | "
    command += "Select-Object Name,ProcessId,ExecutablePath) | ConvertTo-Json -Compress"
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                            capture_output=True, text=True, check=True,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if json.loads(result.stdout.strip() or "[]"):
        raise RuntimeError("Close WoW and WarcraftXLHost before changing client archives")


def exclusive_probe(path):
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [c.c_wchar_p, c.c_uint32, c.c_uint32, c.c_void_p,
                                  c.c_uint32, c.c_uint32, c.c_void_p]
    kernel.CreateFileW.restype = c.c_void_p
    kernel.CloseHandle.argtypes = [c.c_void_p]
    handle = kernel.CreateFileW(str(path), 0xC0010000, 0, None, 3, 0x80, None)
    if handle == c.c_void_p(-1).value:
        raise OSError(c.get_last_error(), "Archive is open elsewhere: " + str(path))
    kernel.CloseHandle(handle)


class Writer(Archive):
    def __init__(self, path):
        allowed = {(client / "Data/patch-ZB.mpq").resolve() for client in CLIENTS.values()}
        if path.resolve() not in allowed:
            raise ValueError("Archive is outside the audited client destinations")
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
    blocks = sorted((row for row in state["blocks"] if row["index"] not in excluded
                     and row["flags"] & 0x80000000), key=lambda row: row["offset"])
    with path.open("rb") as stream:
        for row in blocks:
            stream.seek(row["offset"])
            remaining = row["compressed"]
            value = hashlib.sha256()
            while remaining:
                data = stream.read(min(remaining, 8 * 1024 * 1024))
                if not data:
                    raise OSError("Short MPQ block read")
                remaining -= len(data)
                value.update(data)
            result[row["index"]] = value.hexdigest()
    return result


def check_effective(row, entries, after=False):
    client = Path(row["client"])
    with Effective(client) as effective:
        for entry in entries:
            member = entry["member"].replace("/", "\\")
            raw, source = effective.read(member)
            accepted = {entry["after_sha256"]} if after else {entry["before_sha256"], entry["after_sha256"]}
            if source != Path(row["archive"]) or sha(raw) not in accepted:
                raise ValueError("Unexpected effective model: " + member)
        for protected in row["protected"]:
            raw, source = effective.read(protected["member"])
            if sha(raw) != protected["sha256"] or source != Path(protected["source"]):
                raise ValueError("Protected DBC changed; rebase the deployment plan")


def publish(root, row, entries):
    path = Path(row["archive"])
    if path.resolve() != (CLIENTS[row["label"]] / "Data/patch-ZB.mpq").resolve():
        raise ValueError("Plan destination mismatch")
    closed()
    exclusive_probe(path)
    check_effective(row, entries)
    before = mpq_blocks.block_state(path)
    stamp = (path.stat().st_size, path.stat().st_mtime_ns)
    excluded, changed = set(), []
    with Archive(path) as archive:
        for entry in entries:
            member = entry["member"].replace("/", "\\")
            original = (root / "Original" / entry["member"]).read_bytes()
            output = (root / "Share" / entry["member"]).read_bytes()
            if sha(original) not in (entry["before_sha256"], entry["after_sha256"]):
                raise ValueError("Rollback model differs from the audited revisions")
            if repair(original, entry) != output:
                raise ValueError("Prepared assets or rollback models changed")
            current = archive.read(member)
            if sha(current) not in (entry["before_sha256"], entry["after_sha256"]):
                raise ValueError("Archive model changed; rebase before publishing")
            if current != output:
                changed.append(entry)
        for member in [entry["member"].replace("/", "\\") for entry in changed] + [
                "(listfile)", "(attributes)", "(signature)"]:
            identity = mpq_blocks.member_index(archive, member)
            if identity:
                excluded.add(identity["index"])
    print(row["label"] + ": verifying original archive blocks", flush=True)
    old = fingerprints(path, before, excluded)
    save(root / "Delivery" / (row["label"] + "_pending.json"),
         dict(archive=str(path), changed=changed, rollback=str(root / "Original"), verified=False))
    closed()
    exclusive_probe(path)
    if stamp != (path.stat().st_size, path.stat().st_mtime_ns):
        raise ValueError("Archive changed during verification")
    if changed:
        with Writer(path) as archive:
            for entry in changed:
                archive.add(entry["member"].replace("/", "\\"), root / "Share" / entry["member"])
    after = mpq_blocks.block_state(path)
    old_hashes = {tuple(h[:4]): h[4] for h in before["hashes"] if h[4] < 0xFFFFFFFE and h[4] not in excluded}
    new_hashes = {tuple(h[:4]): h[4] for h in after["hashes"] if h[4] < 0xFFFFFFFE}
    old_members = {tuple(h[:4]) for h in before["hashes"] if h[4] < 0xFFFFFFFE}
    if old_members != set(new_hashes):
        raise ValueError("MPQ member or locale set changed")
    if not all(new_hashes.get(key) == value for key, value in old_hashes.items()):
        raise ValueError("Unrelated MPQ member mapping changed")
    if not all(after["blocks"][index] == before["blocks"][index] for index in old):
        raise ValueError("Unrelated MPQ block metadata changed")
    print(row["label"] + ": verifying preserved archive bytes", flush=True)
    if old != fingerprints(path, after, set(range(after["block_count"])) - set(old)):
        raise ValueError("Unrelated compressed MPQ bytes changed")
    check_effective(row, entries, after=True)
    evidence = root / "Delivery" / (row["label"] + "_blocks.json.gz")
    with gzip.open(evidence, "wt", encoding="utf-8") as stream:
        json.dump(dict(before=before, after=after, untouched_sha256=old, excluded=sorted(excluded)), stream)
    receipt = dict(archive=str(path), installed=True, written_members=len(changed), verified_members=len(entries),
                   unrelated_blocks_exact=len(old), unrelated_hash_mappings_exact=len(old_hashes),
                   evidence=str(evidence), rollback=str(root / "Original"), client_runtime_tested=False,
                   utc=datetime.now(timezone.utc).isoformat())
    save(root / "Delivery" / (row["label"] + ".json"), receipt)
    print(row["label"] + ": installed; " + str(len(old)) + " unrelated blocks preserved", flush=True)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Prepared external evidence and delivery directory")
    args = parser.parse_args()
    plan = json.loads((args.root / "plan.json").read_text(encoding="utf-8"))
    manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
    if plan["models"] != manifest["models"] or {r["label"] for r in plan["clients"]} != set(CLIENTS):
        raise ValueError("Plan differs from the committed model manifest")
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock"):
            stack.enter_context(lease(name))
        receipts = [publish(args.root, row, plan["models"]) for row in plan["clients"]]
    save(args.root / "Delivery/deployment.json", dict(clients=receipts, client_runtime_tested=False))


if __name__ == "__main__":
    main()
