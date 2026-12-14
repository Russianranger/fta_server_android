"""Archive rollback data off G: and merge the dungeon into the active isolated native client."""
import argparse
from contextlib import ExitStack
import hashlib
import os
from pathlib import Path
import shutil

from common import Archive, ROOT, save
from publish import ARCHIVES, digest, exclusive, lease, load, stage_archives
from registration import encode, parse

NATIVE = Path(r"G:\WoW Stuff\Tools-master\Waystone_Source_20261015\NativeVulkan\Client")


def relocate(report_name):
    report_path = ROOT / "Reports" / report_name
    report = load(report_path)
    rows = report["archives"] if isinstance(report, dict) else report
    for row in rows:
        source = Path(row["backup"])
        if ROOT.resolve() in source.resolve().parents:
            continue
        assert (ARCHIVES / "Rollback").resolve() in source.resolve().parents
        target = ROOT / "Rollback/Archives" / row["profile"] / source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(target.suffix + ".copy")
        if not target.exists():
            print("Archiving rollback preimage to D:", row["profile"], source.name, flush=True)
            shutil.copy2(source, temporary)
            assert digest(temporary) == digest(source)
            os.replace(temporary, target)
        else:
            assert digest(target) == digest(source)
        assert source.stat().st_nlink == 1, "Publish must detach the original live archive first"
        row["backup"] = str(target)
        row["backup_sha256"] = digest(target)
        save(report_path, report)
        source.unlink()
    print("Rollback archives preserved externally; G: staging space recovered", flush=True)


def native():
    canonical = load(ROOT / "Reports/Registration_Rows.json")
    rows = []
    with Archive(NATIVE / "Data/Patch-I.mpq") as archive:
        for name, additions in canonical.items():
            raw = archive.read(f"DBFilesClient\\{name}.dbc")
            dbc = parse(name, raw)
            for row in additions:
                assert row["ID"] not in dbc.rows, (name, row["ID"])
                if name == "AreaTable":
                    assert not any(r["AreaBit"] == row["AreaBit"] for r in dbc.rows.values())
                dbc.put(row)
            dbc.verify_preserved()
            target = ROOT / "Payload/DBC/client/native" / (name + ".dbc")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(encode(name, dbc))
            rows.append(dict(kind="client", profile="native", table=name, path=str(target),
                             before=hashlib.sha256(raw).hexdigest(), after=digest(target)))
    save(ROOT / "Reports/Native_Client_DBC_Plan.json", rows)
    stage_archives({"native": NATIVE}, "NativeArchive", rows)
    plan = load(ROOT / "Reports/NativeArchive_Plan.json")
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock"):
            stack.enter_context(lease(name))
        for row in plan:
            target = Path(row["target"])
            assert [target.stat().st_size, target.stat().st_mtime_ns] == row["stamp"]
            exclusive(target)
            assert digest(row["candidate"]) == row["candidate_sha256"]
        for row in plan:
            os.replace(row["candidate"], row["target"])
            assert digest(row["target"]) == row["candidate_sha256"]
    save(ROOT / "Reports/Native_Client_Installed.json", dict(installed=True, archives=plan,
         profile=str(NATIVE), executable_and_shaders_modified=False))
    relocate("Native_Client_Installed.json")
    print("Isolated native client's dungeon data is published and verified", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("archive", "native"))
    args = parser.parse_args()
    relocate("Installed.json") if args.action == "archive" else native()
