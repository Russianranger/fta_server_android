"""Capture current client models, prepare narrow repairs, and verify the actual model data."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import sys

from repair import repair, sha


CLIENTS = {
    "chromiecraft": Path(r"G:\WoW Stuff\ChromieCraft_3.3.5a"),
    "ashes_client": Path(r"G:\From_The_Ashes_Client"),
    "ashes_updates": Path(r"G:\From_The_Ashes_Client_Updates"),
}
TOOLS = Path(r"G:\WoW Stuff\Tools-master\SpellVisualAuthoring")
sys.path.insert(0, str(TOOLS))
from native_io import Archive, DBC


def priority(path):
    stem = path.stem.lower()
    return (2, stem[6:]) if stem.startswith("patch-") else (1, "") if stem == "patch" else (0, stem)


class Effective:
    def __init__(self, client):
        self.stack = ExitStack()
        paths = sorted((client / "Data").glob("*.mpq"), key=priority, reverse=True)
        try:
            self.archives = [(path, self.stack.enter_context(Archive(path))) for path in paths]
        except BaseException:
            self.stack.close()
            raise

    def read(self, member):
        for path, archive in self.archives:
            if archive.has(member):
                return archive.read(member), path
        raise FileNotFoundError(member)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.stack.close()


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="New external evidence and loose-delivery directory")
    args = parser.parse_args()
    if args.root.exists():
        parser.error("Evidence directory must be new")
    manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
    originals = {}
    with Effective(CLIENTS["chromiecraft"]) as effective:
        for entry in manifest["models"]:
            member = entry["member"]
            data, source = effective.read(member.replace("/", "\\"))
            if source.name.lower() != "patch-zb.mpq":
                raise ValueError(f"Unexpected effective archive: {source}")
            # Use fixed audited outputs: recapturing repaired files must never shrink them again.
            output = repair(data, entry)
            if repair(output, entry) != output:
                raise ValueError("Idempotence mismatch")
            damaged = data[:0x130] + bytes([data[0x130] ^ 1]) + data[0x131:]
            try:
                repair(damaged, entry)
            except ValueError:
                pass
            else:
                raise ValueError("Unexpected-input rejection failed")
            if output[:0xA0] != data[:0xA0] or output[0xBC:] != data[0xBC:]:
                raise ValueError("Data outside the render bounds changed")
            originals[member] = data
    clients = []
    for label, client in CLIENTS.items():
        protected = []
        with Effective(client) as effective:
            tables = {}
            for name in ("ChrRaces", "CreatureDisplayInfo", "CreatureModelData"):
                member = "DBFilesClient\\" + name + ".dbc"
                raw, source = effective.read(member)
                protected.append(dict(member=member, source=str(source), sha256=sha(raw)))
                tables[name] = DBC(name, raw).rows
            for entry in manifest["models"]:
                member = entry["member"]
                data, source = effective.read(member.replace("/", "\\"))
                if data != originals[member] or source.name.lower() != "patch-zb.mpq":
                    raise ValueError(f"Different baseline in {label}: {member}")
                if (client / member).exists():
                    raise ValueError(f"Loose override needs a separate audit: {client / member}")
            for race_id in (4, 6):
                race = tables["ChrRaces"][race_id]
                for key in ("MaleDisplayId", "FemaleDisplayId"):
                    display = tables["CreatureDisplayInfo"][race[key]]
                    model = tables["CreatureModelData"][display["ModelID"]]
                    path = model["ModelName"].replace("\\", "/").lower().replace(".mdx", ".m2")
                    if path not in {entry["member"].lower() for entry in manifest["models"]}:
                        raise ValueError(f"Unexpected race mapping: {label}/{race_id}/{key}")
        clients.append(dict(label=label, client=str(client), archive=str(client / "Data/patch-ZB.mpq"),
                            protected=protected))
    for entry in manifest["models"]:
        for directory, raw in (("Original", originals[entry["member"]]),
                               ("Share", repair(originals[entry["member"]], entry))):
            target = args.root / directory / entry["member"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            if target.read_bytes() != raw:
                raise OSError("Prepared asset readback mismatch")
    save(args.root / "manifest.json", manifest)
    save(args.root / "plan.json", dict(clients=clients, models=manifest["models"],
                                       verified_geometry=True, verified_idempotence=True,
                                       verified_rejection=True, client_runtime_tested=False))
    print(json.dumps(manifest, indent=2), flush=True)


if __name__ == "__main__":
    main()
