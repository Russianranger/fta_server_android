"""Prepare fresh additive per-target DBC merges without changing a deployment."""
from contextlib import ExitStack, contextmanager
from pathlib import Path
import json
import msvcrt
from audit import ROOT, Archive, DBC, save, sha, native

CLIENTS = {
    "chromiecraft": Path(r"G:\WoW Stuff\ChromieCraft_3.3.5a"),
    "ashes_client": Path(r"G:\From_The_Ashes_Client"),
    "ashes_updates": Path(r"G:\From_The_Ashes_Client_Updates"),
}
SERVERS = {
    "dinklepack": Path(r"F:\Desktop\Dinklepack"),
    "repack": Path(r"G:\From_The_Ashes_Repack"),
    "repack_updates": Path(r"G:\From_The_Ashes_Repack_Updates"),
}
REPO = Path(__file__).resolve().parents[2]


@contextmanager
def lease(name):
    path = Path(r"G:\Codex_AtomicDeployment") / (name+".lock")
    with path.open("a+b") as stream:
        stream.seek(0)
        if not stream.read(1):
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


class Effective:
    def __init__(self, client):
        self.client = client
        self.stack = ExitStack()
        self.archives = []

    def __enter__(self):
        for path in sorted((self.client/"Data").glob("*.mpq"), key=native.priority, reverse=True):
            self.archives.append((path, self.stack.enter_context(Archive(path))))
        return self

    def __exit__(self, *args):
        return self.stack.__exit__(*args)

    def read(self, member):
        for path, archive in self.archives:
            if archive.has(member):
                return archive.read(member), str(path)
        return None, None


def merge(label, name, raw, rows, source, target, kind):
    before = DBC(name, raw)
    original_strings = bytes(before.strings)
    added = []
    for row in rows:
        if row["ID"] in before.rows:
            assert before.rows[row["ID"]] == row, ("Owned ID collision", label, name, row["ID"])
        else:
            before.put(row)
            added.append(row["ID"])
    before.verify_preserved()
    output = before.encode()
    check = DBC(name, output)
    assert check.rows == before.rows and bytes(check.strings).startswith(original_strings)
    assert all(check.records[i] == record for i,record in before.original_records.items())
    # Content-addressed candidates reuse identical tables across targets; no full MPQ backups.
    path = ROOT / "Delivery/Candidates" / (name+"_"+sha(output)+".dbc")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == output
    else:
        path.write_bytes(output)
    return dict(label=label, table=name, kind=kind, source=source, target=str(target),
        member="DBFilesClient\\"+name+".dbc", before_sha256=sha(raw), path=str(path), sha256=sha(output),
        added_ids=added, owned_ids=[r["ID"] for r in rows], unrelated_records_exact=True,
        original_strings_exact=True, records=len(check.rows))


def main():
    rows = json.loads((ROOT/"DBCs/Owned_Rows.json").read_text())
    assets = json.loads((ROOT/"Delivery/Asset_Manifest.json").read_text())
    proof = json.loads((ROOT/"Visuals/Validation_Proof.json").read_text())
    assert proof["passed"]
    tables, protected, addons = [], [], []
    with lease("client-archive-write"), lease("server-dbc-write"):
        for label, client in CLIENTS.items():
            with Effective(client) as archive:
                for name, values in rows.items():
                    raw, source = archive.read("DBFilesClient\\"+name+".dbc")
                    assert raw and Path(source).name.lower() == "patch-i.mpq", (label, name, source)
                    tables.append(merge(label, name, raw, values, source, client/"Data/Patch-I.mpq", "client"))
                raw, source = archive.read("DBFilesClient\\CreatureDisplayInfo.dbc")
                protected.append(dict(label=label, table="CreatureDisplayInfo", source=source, sha256=sha(raw)))
                for asset in assets:
                    raw, source = archive.read(asset["member"])
                    assert raw is None or sha(raw) == asset["sha256"], ("Private asset collision", label, asset["member"])
            for folder in ("AtlasLoot", "AtlasLoot_BurningCrusade"):
                toc = client / "Interface/AddOns" / folder / (folder+".toc")
                before = toc.read_bytes()
                line = b"custom_dk_tier6.lua"
                current = before.decode("utf-8-sig").splitlines()
                after = before if line.decode() in current else before.rstrip(b"\r\n")+b"\n"+line+b"\n"
                path = ROOT/"Delivery/AddonTOCs"/label/(folder+".toc")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(after)
                source = REPO/"apps/dk-tier6/addon"/folder/line.decode()
                target = toc.parent/line.decode()
                assert not target.exists() or target.read_bytes() == source.read_bytes(), ("Addon collision", target)
                addons.append(dict(label=label, toc_target=str(toc), toc_before_sha256=sha(before),
                    toc_path=str(path), toc_sha256=sha(after), path=str(source), target=str(target),
                    sha256=sha(source.read_bytes())))
        for label, server in SERVERS.items():
            for name, values in rows.items():
                target = server/"Data/dbc"/(name+".dbc")
                tables.append(merge(label, name, target.read_bytes(), values, str(target), target, "server"))
    report = dict(prepared=True, deployed=False, tables=tables, assets=assets, addons=addons, protected=protected,
        clients={k:str(v) for k,v in CLIENTS.items()}, servers={k:str(v) for k,v in SERVERS.items()},
        row_counts={name:len(values) for name,values in rows.items()},
        refresh_required_after_other_deployments=True, build_required=True, client_runtime_tested=False)
    save("Delivery/Plan.json", report)
    print(json.dumps(dict(prepared=True, deployed=False, tables=len(tables), assets=len(assets),
        addons=len(addons), candidate_bytes=sum(Path(p).stat().st_size for p in {t["path"] for t in tables}))))


if __name__ == "__main__":
    main()
